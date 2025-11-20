import argparse
import os
from pathlib import Path

import pandas as pd


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(
        description="Segment outdoor/indoor from light sensor and analyze screen unlocks."
    )
    p.add_argument(
        "light_csv",
        help="Path to light sensor CSV (e.g., .../00004_light_sensor.csv)",
    )
    p.add_argument(
        "screen_csv",
        help="Path to screen events CSV (e.g., .../00004_screen_event.csv)",
    )
    p.add_argument(
        "--outdir",
        default=None,
        help="Directory for outputs (default: alongside each input file).",
    )
    p.add_argument(
        "--outdoor-cutoff",
        type=float,
        default=400.0,
        help="Lux threshold to classify outdoor vs. indoor (default: 400).",
    )
    p.add_argument(
        "--min-duration",
        type=float,
        default=10.0,
        help="Minimum segment duration (seconds) to keep (default: 10).",
    )
    p.add_argument(
        "--window-start",
        type=int,
        default=1,
        help="Overnight window start hour (0-23), inclusive (default: 1).",
    )
    p.add_argument(
        "--window-end",
        type=int,
        default=5,
        help="Overnight window end hour (0-23), EXCLUSIVE (default: 5).",
    )
    p.add_argument(
        "--time-window",
        choices=["15min", "H", "D"],
        default="H",
        help=(
            "Aggregation window for additional SCREEN_UNLOCKED summary: "
            "'15min' (15-minute), 'H' (hourly, default), or 'D' (daily)."
        ),
    )
    return p.parse_args()


def segment_outdoor_indoor(
    light_sensor: pd.DataFrame, outdoor_cutoff: float, min_duration: float
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Segment light sensor data into outdoor and indoor periods based on lux threshold.

    Args:
        light_sensor: DataFrame containing light sensor readings with lux and timestamp columns.
        outdoor_cutoff: Lux threshold to classify outdoor vs indoor.
        min_duration: Minimum segment duration in seconds to keep.

    Returns:
        tuple[pd.DataFrame, pd.DataFrame]: Outdoor segments and indoor segments DataFrames.
    """
    # Sort just in case
    light_sensor = light_sensor.sort_values("timestamp").reset_index(drop=True)

    is_outdoors = []
    current_state_outdoor = False  # start as "inside"

    for i in range(len(light_sensor)):
        v = float(light_sensor.loc[i, "lux"])

        if current_state_outdoor:
            if v <= float(outdoor_cutoff):
                current_state_outdoor = False
        else:
            if v >= float(outdoor_cutoff):
                current_state_outdoor = True

        is_outdoors.append(current_state_outdoor)

    light_sensor["is_outdoors"] = is_outdoors

    outdoor_segments = []
    sleep_indoor_segments = []

    if len(light_sensor) > 0:
        segment_start_idx = 0
        seg_total_time = 0.0
        segment_state = light_sensor.loc[0, "is_outdoors"]

        for i in range(1, len(light_sensor)):
            same_state = light_sensor.loc[i, "is_outdoors"] == segment_state

            seconds = light_sensor.loc[i, "timestamp"] / 1000
            if pd.isna(seconds):
                seconds = 0.0
            seg_total_time += seconds

            if not same_state:  # then the segment is ended
                start_i = segment_start_idx
                end_i = i

                timestamp1 = light_sensor.loc[start_i, "timestamp"] / 1000
                timestamp2 = light_sensor.loc[end_i, "timestamp"] / 1000

                duration_s = (
                    (timestamp2 - timestamp1)
                    if pd.notna(timestamp1) and pd.notna(timestamp2)
                    else seg_total_time
                )

                if duration_s is None or pd.isna(duration_s) or duration_s < 0:
                    duration_s = seg_total_time

                rec = {
                    "time_1": timestamp1,
                    "time_2": timestamp2,
                    "duration_s": float(duration_s),
                    "start_index": int(start_i),
                    "end_index": int(end_i),
                }

                if segment_state:  # outdoor segment
                    if rec["duration_s"] >= min_duration:
                        outdoor_segments.append(rec)
                else:  # sleep/indoor segment
                    if rec["duration_s"] >= min_duration:
                        sleep_indoor_segments.append(rec)

                segment_start_idx = i
                segment_state = light_sensor.loc[i, "is_outdoors"]
                seg_total_time = 0.0

        # close final segment
        start_i = segment_start_idx
        end_i = len(light_sensor) - 1
        timestamp1 = light_sensor.loc[start_i, "timestamp"] / 1000
        timestamp2 = light_sensor.loc[end_i, "timestamp"] / 1000
        duration_s = float(seg_total_time)

        rec = {
            "time_1": timestamp1,
            "time_2": timestamp2,
            "duration_s": float(duration_s),
            "start_index": int(start_i),
            "end_index": int(end_i),
        }

        if segment_state:
            if rec["duration_s"] >= min_duration:
                outdoor_segments.append(rec)
        else:
            if rec["duration_s"] >= min_duration:
                sleep_indoor_segments.append(rec)

    outdoor_segments_df = pd.DataFrame(outdoor_segments)
    sleep_indoor_segments_df = pd.DataFrame(sleep_indoor_segments)
    return outdoor_segments_df, sleep_indoor_segments_df


def analyze_screen_unlocks(
    screen_df: pd.DataFrame, window_start: int, window_end: int
) -> tuple[pd.DataFrame, pd.DataFrame, float]:
    """Analyze screen unlock patterns within a specified time window.

    Args:
        screen_df: DataFrame containing screen events.
        window_start: Start hour of the overnight window (0-23).
        window_end: End hour of the overnight window (0-23, exclusive).

    Returns:
        tuple[pd.DataFrame, pd.DataFrame, float]: Per-hour unlocks, daily window unlocks, and average unlocks.
    """
    screen = screen_df.dropna().copy()
    screen["date"] = pd.to_datetime(screen["date"], utc=True, errors="coerce")

    unlocks = screen[screen["screenState"] == "ScreenStateEvent.SCREEN_UNLOCKED"].copy()

    if unlocks.empty:
        print("No SCREEN_UNLOCKED events found.")
        return pd.DataFrame(), pd.DataFrame(), 0.0

    # Day (midnight) and hour
    unlocks = unlocks.assign(
        day_ts=lambda x: pd.to_datetime(x["date"]).dt.floor("D"),
        hour=lambda x: pd.to_datetime(x["date"]).dt.hour,
    )

    # Counts per (day, hour)
    by_hour = (
        unlocks.groupby(["day_ts", "hour"])
        .size()
        .to_frame("unlock_count")
        .reset_index()
    )

    # Complete grid of days x hours
    all_days = pd.date_range(
        unlocks["day_ts"].min(),
        unlocks["day_ts"].max(),
        freq="D",
        tz=unlocks["day_ts"].dt.tz,
    )
    all_hours = pd.Index(range(24), name="hour")
    full_grid = pd.MultiIndex.from_product(
        [all_days, all_hours], names=["day_ts", "hour"]
    ).to_frame(index=False)

    by_hour_full = (
        full_grid.merge(by_hour, on=["day_ts", "hour"], how="left")
        .fillna({"unlock_count": 0})
        .astype({"unlock_count": "int64"})
    )

    # 1) Per-hour CSV (one row per hour per day)
    per_hour_csv = by_hour_full.assign(date=by_hour_full["day_ts"].dt.date)[
        ["date", "hour", "unlock_count"]
    ]

    # 2) Overnight window [start, end)
    # Ensure valid window
    window_start = max(0, min(23, window_start))
    window_end = max(0, min(24, window_end))

    window_mask = (by_hour_full["hour"] >= window_start) & (
        by_hour_full["hour"] < window_end
    )
    window = by_hour_full[window_mask]

    by_day_window = (
        window.groupby("day_ts")["unlock_count"]
        .sum()
        .to_frame("unlock_count_window")
        .reset_index()
    )

    daily_window_csv = by_day_window.assign(date=by_day_window["day_ts"].dt.date)[
        ["date", "unlock_count_window"]
    ]

    avg_unlocks = (
        float(daily_window_csv["unlock_count_window"].mean())
        if not daily_window_csv.empty
        else 0.0
    )
    print(
        f"Average SCREEN_UNLOCKED between {window_start}:00–{window_end}:00 per day: {avg_unlocks:.3f}"
    )

    return per_hour_csv, daily_window_csv, avg_unlocks


def aggregate_unlocks_by_window(
    screen_df: pd.DataFrame,
    time_window: str,
) -> pd.DataFrame:
    """Aggregate SCREEN_UNLOCKED events into fixed time windows.

    Uses the 'date' column (UTC) and floors to the given pandas offset alias.

    Args:
        screen_df: Screen events DataFrame.
        time_window: '15min', 'H', or 'D'.

    Returns:
        DataFrame with columns ['window_start', 'unlock_count'].
    """
    screen = screen_df.dropna().copy()
    screen["date"] = pd.to_datetime(screen["date"], utc=True, errors="coerce")

    unlocks = screen[screen["screenState"] == "ScreenStateEvent.SCREEN_UNLOCKED"].copy()
    if unlocks.empty:
        print("No SCREEN_UNLOCKED events found for windowed aggregation.")
        return pd.DataFrame()

    unlocks["window_start"] = unlocks["date"].dt.floor(time_window)

    by_window = (
        unlocks.groupby("window_start")
        .size()
        .to_frame("unlock_count")
        .reset_index()
        .sort_values("window_start")
    )

    return by_window


def main() -> None:
    """Process light sensor data and analyze screen unlock patterns.

    Segments light sensor data into outdoor/indoor periods and analyzes screen unlock
    patterns within specified time windows, saving results to CSV files.
    """
    args = parse_args()

    # Resolve output directories/prefixes
    outdir_light = args.outdir or os.path.dirname(args.light_csv) or "."
    outdir_screen = args.outdir or os.path.dirname(args.screen_csv) or "."
    Path(outdir_light).mkdir(parents=True, exist_ok=True)
    Path(outdir_screen).mkdir(parents=True, exist_ok=True)

    light_prefix = os.path.join(outdir_light, Path(args.light_csv).stem)
    screen_prefix = os.path.join(outdir_screen, Path(args.screen_csv).stem)

    # load data
    light_sensor = pd.read_csv(args.light_csv)
    screen = pd.read_csv(args.screen_csv)

    # Outdoor/Indoor segments
    outdoor_df, sleep_indoor_df = segment_outdoor_indoor(
        light_sensor, args.outdoor_cutoff, args.min_duration
    )

    outdoor_path = f"{light_prefix}_Outdoor_Segments.csv"
    sleep_indoor_path = f"{light_prefix}_Sleep_Indoor_Segments.csv"
    outdoor_df.to_csv(outdoor_path, index=False)
    sleep_indoor_df.to_csv(sleep_indoor_path, index=False)
    print(f"Saved outdoor segments to: {outdoor_path}")
    print(f"Saved sleep/indoor segments to: {sleep_indoor_path}")

    # Screen unlock analysis (per-hour + overnight window)
    per_hour_csv, daily_window_csv, avg_unlocks = analyze_screen_unlocks(
        screen, args.window_start, args.window_end
    )

    per_hour_path = f"{screen_prefix}_screen_unlocks_per_hour.csv"
    per_window_path = f"{screen_prefix}_screen_unlocks_{args.window_start}to{args.window_end}_daily.csv"

    if not per_hour_csv.empty:
        per_hour_csv.to_csv(per_hour_path, index=False)
        print(f"Saved per-hour unlock counts to: {per_hour_path}")

    if not daily_window_csv.empty:
        daily_window_csv.to_csv(per_window_path, index=False)
        print(
            f"Saved daily unlock counts for {args.window_start}:00–{args.window_end}:00 to: {per_window_path}"
        )

    # Additional windowed aggregation (15min / H / D) for SCREEN_UNLOCKED events
    if args.time_window:
        window_df = aggregate_unlocks_by_window(screen, args.time_window)
        if not window_df.empty:
            window_label = {
                "15min": "15min",
                "H": "hourly",
                "D": "daily",
            }[args.time_window]
            window_path = f"{screen_prefix}_screen_unlocks_{window_label}.csv"
            window_df.to_csv(window_path, index=False)
            print(
                f"Saved SCREEN_UNLOCKED counts aggregated by {window_label} windows to: {window_path}"
            )


if __name__ == "__main__":
    main()
