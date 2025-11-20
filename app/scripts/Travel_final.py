import argparse
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple, cast

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments for mobility data processing.

    Returns:
        argparse.Namespace: Parsed command-line arguments.
    """
    p = argparse.ArgumentParser(
        description="Process mobility CSV, segment movement/stop bouts, make map, and run DBSCAN."
    )
    p.add_argument(
        "input_csv",
        help="Path to the input CSV (e.g., data/.../00004_location_sample_deid.csv)",
    )
    p.add_argument(
        "--outdir",
        default=None,
        help="Directory for outputs (default: alongside input_csv).",
    )
    p.add_argument(
        "--eps-km",
        type=float,
        default=0.3,
        help="DBSCAN neighborhood radius in kilometers (default: 0.3).",
    )
    p.add_argument(
        "--min-samples",
        type=int,
        default=8,
        help="DBSCAN min_samples (default: 8).",
    )
    p.add_argument(
        "--round",
        dest="round_places",
        type=int,
        default=2,
        help="Decimal places for distinct-place rounding (default: 2).",
    )
    p.add_argument(
        "--time-window",
        type=str,
        default="D",
        choices=["15min", "H", "D"],
        help="Time window for travel aggregation: 15min (15 minutes), H (hourly), or D (daily).",
    )
    return p.parse_args()


WALK_MAX_MPS = 1.8
BIKE_MAX_MPS = 6.5
MOVE_ON_SPEED = 0.6
MOVE_OFF_SPEED = 0.3
MIN_MOVING_DURATION_S = 10.0
MIN_STOP_DURATION_S = 10.0


def prepare_travel_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Compute cumulative travel statistics required for downstream analyses."""
    processed = df.copy()
    processed["speed"] = cast(
        pd.Series, pd.to_numeric(processed["speed"], errors="coerce")
    ).fillna(0.0)

    timestamp_series = cast(
        pd.Series, pd.to_numeric(processed["timestamp"], errors="coerce")
    )
    processed["timestamp"] = (
        timestamp_series.astype("Int64")
        if timestamp_series.notna().any()
        else timestamp_series
    )

    processed["timestamp"] = processed["timestamp"].astype("Int64")
    processed = processed.sort_values("timestamp").reset_index(drop=True)
    processed["t"] = pd.to_datetime(processed["timestamp"], unit="ms", utc=True)

    ts_prev = processed["timestamp"].shift(1)
    dt_ms = (processed["timestamp"] - ts_prev).fillna(0)
    dt_sec = dt_ms.astype("float64") / 1000.0

    speed_curr = processed["speed"].astype(float)
    speed_prev = speed_curr.shift(1).fillna(speed_curr)

    avg_speed = 0.5 * (speed_prev + speed_curr)
    distance_m = avg_speed * dt_sec

    processed["seconds_from_prev"] = dt_sec.fillna(0.0)
    processed["dist_from_prev_m"] = distance_m.fillna(0.0)
    processed["cum_dist_m"] = processed["dist_from_prev_m"].cumsum()
    processed["is_moving"] = _infer_movement_states(speed_curr)
    return processed


def _infer_movement_states(speeds: pd.Series) -> List[bool]:
    """Return a boolean list describing movement/not based on hysteresis thresholds."""
    is_moving = []
    current_state_moving = False
    for v in speeds.fillna(0.0):
        if current_state_moving:
            if v <= MOVE_OFF_SPEED:
                current_state_moving = False
        else:
            if v >= MOVE_ON_SPEED:
                current_state_moving = True
        is_moving.append(current_state_moving)
    return is_moving


def infer_mode(mean_speed_mps: float) -> str:
    if (mean_speed_mps is None) or (mean_speed_mps < 0):
        return "unknown"
    if mean_speed_mps < WALK_MAX_MPS:
        return "walk"
    elif mean_speed_mps < BIKE_MAX_MPS:
        return "bike"
    return "vehicle"


def segment_movement_and_stop_bouts(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Produce movement and stop segments based on hysteresis and durations."""
    movement_bouts = []
    stop_bouts = []

    if df.empty:
        return pd.DataFrame(movement_bouts), pd.DataFrame(stop_bouts)

    segment_start_idx = 0
    segment_state = bool(df.loc[0, "is_moving"])
    seg_total_distance = 0.0
    seg_total_time = 0.0
    seg_n_points = 1
    first_speed = df.loc[0, "speed"] if pd.notna(df.loc[0, "speed"]) else 0.0
    seg_speeds = [first_speed]
    seg_max_speed = first_speed

    for i in range(1, len(df)):
        same_state = df.loc[i, "is_moving"] == segment_state
        dt = df.loc[i, "seconds_from_prev"]
        d = df.loc[i, "dist_from_prev_m"]
        v = df.loc[i, "speed"]

        dt = 0.0 if pd.isna(dt) else dt
        d = 0.0 if pd.isna(d) else d
        v = 0.0 if pd.isna(v) else v

        seg_total_time += dt
        seg_total_distance += d
        seg_n_points += 1
        seg_speeds.append(v)
        if v > seg_max_speed:
            seg_max_speed = v

        if not same_state:
            rec = _finalize_segment(
                df,
                segment_start_idx,
                i,
                seg_total_distance,
                seg_total_time,
                seg_n_points,
                seg_max_speed,
                seg_speeds,
            )

            if segment_state:
                if rec["duration_s"] >= MIN_MOVING_DURATION_S:
                    rec["mode"] = infer_mode(rec["mean_speed_mps"])
                    movement_bouts.append(rec)
            else:
                if rec["duration_s"] >= MIN_STOP_DURATION_S:
                    rec["mode"] = "stop"
                    stop_bouts.append(rec)

            segment_start_idx = i
            segment_state = bool(df.loc[i, "is_moving"])
            seg_total_distance = 0.0
            seg_total_time = 0.0
            seg_n_points = 1
            seg_speeds = [df.loc[i, "speed"] if pd.notna(df.loc[i, "speed"]) else 0.0]
            seg_max_speed = seg_speeds[0]

    rec = _finalize_segment(
        df,
        segment_start_idx,
        len(df) - 1,
        seg_total_distance,
        seg_total_time,
        seg_n_points,
        seg_max_speed,
        seg_speeds,
    )
    if segment_state:
        if rec["duration_s"] >= MIN_MOVING_DURATION_S:
            rec["mode"] = infer_mode(rec["mean_speed_mps"])
            movement_bouts.append(rec)
    else:
        if rec["duration_s"] >= MIN_STOP_DURATION_S:
            rec["mode"] = "stop"
            stop_bouts.append(rec)

    return pd.DataFrame(movement_bouts), pd.DataFrame(stop_bouts)


def _finalize_segment(
    df: pd.DataFrame,
    start_i: int,
    end_i: int,
    seg_total_distance: float,
    seg_total_time: float,
    seg_n_points: int,
    seg_max_speed: float,
    seg_speeds: List[float],
) -> Dict[str, object]:
    date1 = df.loc[start_i, "t"]
    date2 = df.loc[end_i, "t"]
    duration_s = (
        (date2 - date1).total_seconds()
        if pd.notna(date1) and pd.notna(date2)
        else seg_total_time
    )
    if duration_s is None or pd.isna(duration_s) or duration_s < 0:
        duration_s = seg_total_time

    mean_speed = seg_total_distance / duration_s if duration_s > 0 else 0.0
    start_lat = df.loc[start_i, "latitude_deid"] if "latitude_deid" in df.columns else None
    start_lon = df.loc[start_i, "longitude_deid"] if "longitude_deid" in df.columns else None
    end_lat = df.loc[end_i, "latitude_deid"] if "latitude_deid" in df.columns else None
    end_lon = df.loc[end_i, "longitude_deid"] if "longitude_deid" in df.columns else None

    return {
        "date1": date1,
        "date2": date2,
        "duration_s": float(duration_s),
        "n_points": int(seg_n_points),
        "total_distance_m": float(seg_total_distance),
        "mean_speed_mps": float(mean_speed),
        "speed_std_dev": float(np.std(seg_speeds)),
        "max_speed_mps": float(seg_max_speed),
        "start_lat": start_lat,
        "start_lon": start_lon,
        "end_lat": end_lat,
        "end_lon": end_lon,
        "start_index": int(start_i),
        "end_index": int(end_i),
    }


def aggregate_travel_by_window(df: pd.DataFrame, time_window: str) -> pd.DataFrame:
    df = df.copy()
    df["window_start"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True).dt.floor(
        time_window
    )
    travel_by_window = (
        df.groupby("window_start")
        .agg(
            {
                "dist_from_prev_m": "sum",
                "seconds_from_prev": "sum",
                "speed": ["mean", "max", "min"],
                "latitude_deid": "count",
            }
        )
        .reset_index()
    )
    travel_by_window.columns = [
        "window_start",
        "total_distance_m",
        "total_time_s",
        "avg_speed_mps",
        "max_speed_mps",
        "min_speed_mps",
        "point_count",
    ]
    travel_by_window["window_avg_speed_mps"] = travel_by_window["total_distance_m"] / travel_by_window[
        "total_time_s"
    ].replace(0, float("nan"))
    return travel_by_window.sort_values("window_start")


def build_track_map(df: pd.DataFrame) -> Optional["folium.Map"]:
    if not {"latitude_deid", "longitude_deid"}.issubset(df.columns):
        return None
    geo_df = df.dropna(subset=["latitude_deid", "longitude_deid"]).copy()
    if geo_df.empty:
        return None

    lats = geo_df["latitude_deid"].astype(float).tolist()
    lons = geo_df["longitude_deid"].astype(float).tolist()
    coords = list(zip(lats, lons))

    try:
        import folium
    except ImportError:  # pragma: no cover - optional dependency
        raise SystemExit("folium is not installed. Install with: pip install folium")

    center_lat = float(np.median(lats))
    center_lon = float(np.median(lons))
    travel_map = folium.Map(location=[center_lat, center_lon], zoom_start=14, control_scale=True)
    folium.PolyLine(locations=coords, weight=4, opacity=0.8).add_to(travel_map)

    min_lat, max_lat = min(lats), max(lats)
    min_lon, max_lon = min(lons), max(lons)
    lat_pad = max(1e-4, (max_lat - min_lat) * 0.05)
    lon_pad = max(1e-4, (max_lon - min_lon) * 0.05)
    travel_map.fit_bounds(
        [[min_lat - lat_pad, min_lon - lon_pad], [max_lat + lat_pad, max_lon + lon_pad]]
    )
    return travel_map


def compute_distinct_places(df: pd.DataFrame, round_places: int) -> pd.DataFrame:
    if not {"latitude_deid", "longitude_deid"}.issubset(df.columns):
        return pd.DataFrame(columns=["latitude_deid", "longitude_deid", "frequency"])

    locs = cast(
        pd.DataFrame, df[["latitude_deid", "longitude_deid"]].round(round_places)
    )
    counts = locs.groupby(["latitude_deid", "longitude_deid"]).size().to_frame("frequency").reset_index()
    sorted_counts = counts.sort_values(
        ["frequency", "latitude_deid", "longitude_deid"], ascending=[False, True, True]
    )
    return cast(pd.DataFrame, sorted_counts.reset_index(drop=True))


def run_dbscan(df: pd.DataFrame, eps_km: float, min_samples: int) -> Tuple[pd.DataFrame, pd.DataFrame]:
    coord_cols = ["latitude_deid", "longitude_deid"]
    if not set(coord_cols).issubset(df.columns):
        df_copy = df.copy()
        df_copy["cluster"] = -1
        empty_centers = pd.DataFrame(columns=["cluster", "center_lat", "center_long"])
        return df_copy, empty_centers

    df_copy = cast(pd.DataFrame, df.copy())
    valid_idx = df_copy.dropna(subset=coord_cols).index
    coords_deg = df_copy.loc[valid_idx, coord_cols].to_numpy()
    if coords_deg.size == 0:
        df_copy["cluster"] = -1
        empty_centers = pd.DataFrame(columns=["cluster", "center_lat", "center_long"])
        return df_copy, empty_centers

    coords_rad = np.radians(coords_deg)
    earth_radius_km = 6371.0088
    db = DBSCAN(
        eps=eps_km / earth_radius_km,
        min_samples=min_samples,
        metric="haversine",
        algorithm="ball_tree",
    )
    labels = db.fit_predict(coords_rad)

    df_copy["cluster"] = -1
    df_copy.loc[valid_idx, "cluster"] = labels

    clustered_df = cast(pd.DataFrame, df_copy[df_copy["cluster"] >= 0])
    if clustered_df.empty:
        centers = pd.DataFrame(columns=["cluster", "center_lat", "center_long"])
    else:
        centers = (
            clustered_df.groupby("cluster")[["latitude_deid", "longitude_deid"]]
            .mean()
            .rename(columns={"latitude_deid": "center_lat", "longitude_deid": "center_long"})
            .reset_index()
        )

    return df_copy, centers


def main(
    df: pd.DataFrame,
    *,
    time_window: str = "D",
    eps_km: float = 0.3,
    min_samples: int = 8,
    round_places: int = 2,
    build_map: bool = True,
) -> Dict[str, object]:
    """Return engineered travel features for downstream use."""
    travel_info = prepare_travel_dataframe(df)
    movement_df, stop_df = segment_movement_and_stop_bouts(travel_info)
    travel_by_window = aggregate_travel_by_window(travel_info, time_window)
    distinct_places = compute_distinct_places(travel_info, round_places)
    travel_map = build_track_map(travel_info) if build_map else None
    clusters_df, centers_df = run_dbscan(travel_info, eps_km, min_samples)

    return {
        "travel_info": travel_info,
        "movement_segments": movement_df,
        "stop_segments": stop_df,
        "travel_by_window": travel_by_window,
        "distinct_places": distinct_places,
        "map": travel_map,
        "clusters": clusters_df,
        "cluster_centers": centers_df,
    }


def cli() -> None:
    """CLI wrapper that mirrors the previous CSV-producing workflow."""
    args = parse_args()
    input_csv = args.input_csv
    outdir = args.outdir or os.path.dirname(input_csv) or "."
    Path(outdir).mkdir(parents=True, exist_ok=True)
    prefix = os.path.join(outdir, Path(input_csv).stem)

    df = pd.read_csv(input_csv)
    features = main(
        df,
        time_window=args.time_window,
        eps_km=args.eps_km,
        min_samples=args.min_samples,
        round_places=args.round_places,
        build_map=True,
    )

    features["travel_info"].to_csv(f"{prefix}_Travel_Info.csv", index=False)
    features["movement_segments"].to_csv(f"{prefix}_movement_segments.csv", index=False)
    features["stop_segments"].to_csv(f"{prefix}_stop_segments.csv", index=False)

    window_name = {"15min": "15-minute", "H": "hourly", "D": "daily"}[args.time_window]
    features["travel_by_window"].to_csv(f"{prefix}_travel_{window_name}.csv", index=False)
    print(f"Saved {window_name} travel analysis to: {prefix}_travel_{window_name}.csv")

    features["distinct_places"].to_csv(f"{prefix}_Distinct_Places.csv", index=False)
    print(f"Number of distinct locations: {len(features['distinct_places'])}")
    trips = max(len(features["travel_info"].index) - 1, 0)
    print(f"Number of trips: {trips}")

    clusters_df = cast(pd.DataFrame, features["clusters"])
    clusters_df.to_csv(f"{prefix}_with_clusters.csv", index=False)
    centers_df = cast(pd.DataFrame, features["cluster_centers"])
    centers_df.to_csv(f"{prefix}_cluster_centers.csv", index=False)

    cluster_sizes = clusters_df.loc[clusters_df["cluster"] >= 0, "cluster"].value_counts().sort_values(
        ascending=False
    )
    print(f"Clusters found (excluding noise): {len(cluster_sizes)}")
    print("Cluster sizes:\n", cluster_sizes)
    if not centers_df.empty:
        print(centers_df)

    travel_map = features["map"]
    if travel_map is not None:
        out_html = f"{prefix}_track_map.html"
        travel_map.save(out_html)
        print(f"Saved interactive map to: {out_html}")
    else:
        print("Map not generated (missing coordinate data).")


if __name__ == "__main__":
    cli()
