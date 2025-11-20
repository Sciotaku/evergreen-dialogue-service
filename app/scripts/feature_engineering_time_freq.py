import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import signal, stats

WINDOW_NAME = {
    "none": "full",
    "15min": "15-minute",
    "H": "hourly",
    "D": "daily",
}


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments for accelerometer feature extraction."""
    parser = argparse.ArgumentParser(
        description=(
            "Compute accelerometer features (x, y, z) over fixed time windows "
            "or over the full file from a CSV with columns: "
            "x,y,z,date,timestamp,participant_number."
        )
    )
    parser.add_argument(
        "input",
        help="Path to input accelerometer CSV.",
    )
    parser.add_argument(
        "-w",
        "--time-window",
        choices=["none", "15min", "H", "D"],
        default="none",
        help=(
            "Window size: "
            "'none' = whole file as one window (default), "
            "'15min' = 15-minute windows, "
            "'H' = hourly, "
            "'D' = daily."
        ),
    )
    parser.add_argument(
        "-p",
        "--prefix",
        help="Output file prefix. Defaults to input path without extension.",
    )
    return parser.parse_args()


def extract_features(data: pd.DataFrame, col: str) -> dict[str, float]:
    """Extract time-domain and simple signal features for one column over a window."""
    col_values = pd.to_numeric(data[col], errors="coerce").dropna().to_numpy()

    features: dict[str, float] = {}

    if col_values.size == 0:
        nan = float("nan")
        base_keys = [
            "mean",
            "std",
            "median",
            "variance",
            "min",
            "max",
            "range",
            "percentile_25",
            "percentile_50",
            "percentile_75",
            "iqr",
            "skewness",
            "kurtosis",
            "energy",
            "entropy",
            "zero_crossing_rate",
            "rms",
            "avg_abs_diff",
            "covariance",
            "correlation",
            "avg_resultant_acc",
            "max_peaks",
            "min_peaks",
            "peak_occurrence",
            "time_between_peaks",
        ]
        for k in base_keys:
            features[k] = nan
        for i in range(10):
            features[f"bin_{i}"] = nan
        return features

    n = col_values.size

    # Basic statistics
    features["mean"] = float(np.mean(col_values))
    features["std"] = float(np.std(col_values))
    features["median"] = float(np.median(col_values))
    features["variance"] = float(np.var(col_values))
    features["min"] = float(np.min(col_values))
    features["max"] = float(np.max(col_values))
    features["range"] = features["max"] - features["min"]

    # Percentiles / IQR
    features["percentile_25"] = float(np.percentile(col_values, 25))
    features["percentile_50"] = float(np.percentile(col_values, 50))
    features["percentile_75"] = float(np.percentile(col_values, 75))
    features["iqr"] = float(stats.iqr(col_values))

    # Shape statistics
    features["skewness"] = float(stats.skew(col_values, bias=False))
    features["kurtosis"] = float(stats.kurtosis(col_values, bias=False))

    # Energy
    features["energy"] = float(np.sum(col_values**2))

    # Entropy over normalized magnitude distribution
    abs_sum = float(np.sum(np.abs(col_values)))
    if abs_sum > 0:
        p = np.abs(col_values) / abs_sum
        p = p[p > 0]
        features["entropy"] = float(-np.sum(p * np.log2(p)))
    else:
        features["entropy"] = 0.0

    # Zero-crossing rate
    if n > 1:
        zero_crossings = np.where(np.diff(np.sign(col_values)))[0]
        features["zero_crossing_rate"] = float(len(zero_crossings)) / n
    else:
        features["zero_crossing_rate"] = float("nan")

    # RMS
    rms = float(np.sqrt(np.mean(col_values**2)))
    features["rms"] = rms

    # Average absolute difference
    if n > 1:
        features["avg_abs_diff"] = float(np.mean(np.abs(np.diff(col_values))))
    else:
        features["avg_abs_diff"] = float("nan")

    # Covariance & correlation with itself
    features["covariance"] = float(np.cov(col_values, col_values)[0, 1])
    if np.allclose(col_values, col_values[0]):
        features["correlation"] = 1.0
    else:
        features["correlation"] = float(np.corrcoef(col_values, col_values)[0, 1])

    # Average resultant acceleration (for 1D it's just RMS)
    features["avg_resultant_acc"] = rms

    # Peaks & troughs
    if n > 1:
        peaks, _ = signal.find_peaks(col_values)
        troughs, _ = signal.find_peaks(-col_values)
        num_peaks = len(peaks)
        num_troughs = len(troughs)
        features["max_peaks"] = int(num_peaks)
        features["min_peaks"] = int(num_troughs)
        features["peak_occurrence"] = float(num_peaks + num_troughs) / n
        features["time_between_peaks"] = (
            float(np.mean(np.diff(peaks))) if num_peaks > 1 else float("nan")
        )
    else:
        features["max_peaks"] = 0
        features["min_peaks"] = 0
        features["peak_occurrence"] = 0.0
        features["time_between_peaks"] = float("nan")

    # Histogram (10 bins, density=True)
    hist, _ = np.histogram(col_values, bins=10, density=True)
    for i, h in enumerate(hist):
        features[f"bin_{i}"] = float(h)

    return features


def compute_windowed_features(
    df: pd.DataFrame,
    time_window: str,
    cols: list[str] | None = None,
) -> pd.DataFrame:
    """Group accelerometer data into time windows and compute features per window.

    Parameters
    df : pd.DataFrame
        Must contain 'timestamp' (ms since epoch) and sensor columns.
    time_window : str
        '15min', 'H', or 'D'. (Not 'none' – that is handled separately.)
    cols : list[str], optional
        Columns to compute features for (default: ['x', 'y', 'z']).

    Returns dataframe
    """
    if cols is None:
        cols = ["x", "y", "z"]

    df = df.copy()

    # Convert timestamp to datetime and floor into fixed windows
    df["window_start"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True).dt.floor(
        time_window
    )

    rows: list[dict] = []

    for window_start, group in df.groupby("window_start"):
        if group.empty:
            continue

        row: dict[str, float] = {
            "window_start": window_start,
            "point_count": len(group),
        }

        for column_name in cols:
            if column_name not in group.columns:
                continue
            feats = extract_features(group, column_name)
            for k, v in feats.items():
                row[f"{column_name}_{k}"] = v

        rows.append(row)

    result = pd.DataFrame(rows).sort_values("window_start").reset_index(drop=True)
    return result


def main() -> None:
    """Process accelerometer CSV to compute features over specified time windows."""
    args = parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    df = pd.read_csv(input_path)

    required = ["timestamp", "x", "y", "z"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns in CSV: {missing}")

    if args.prefix:
        prefix = args.prefix
    else:
        prefix = str(input_path.with_suffix(""))

    time_window = args.time_window

    if time_window == "none":
        # Single row: features over full file
        cols = ["x", "y", "z"]
        row: dict[str, float] = {
            "point_count": len(df),
        }
        for col in cols:
            if col in df.columns:
                feats = extract_features(df, col)
                for k, v in feats.items():
                    row[f"{col}_{k}"] = v

        result = pd.DataFrame([row])
        window_label = WINDOW_NAME[time_window]
    else:
        # Windowed features
        result = compute_windowed_features(
            df,
            time_window=time_window,
            cols=["x", "y", "z"],
        )
        window_label = WINDOW_NAME[time_window]

    out_path = Path(f"{prefix}_accel_features_{window_label}.csv")
    result.to_csv(out_path, index=False)

    print(f"Saved {window_label} accelerometer features to: {out_path}")


if __name__ == "__main__":
    main()
