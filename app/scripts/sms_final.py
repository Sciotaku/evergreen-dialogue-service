import argparse
import os
from pathlib import Path
from typing import Dict

import pandas as pd


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments for SMS data analysis.

    Returns:
        argparse.Namespace: Parsed command-line arguments.
    """
    p = argparse.ArgumentParser(
        description="Compute per-day counts (and first/last timestamps) for incoming and outgoing SMS."
    )
    p.add_argument(
        "input_csv",
        help="Path to SMS CSV (e.g., data/.../00004_sms_record.csv)",
    )
    p.add_argument(
        "--outdir",
        default=None,
        help="Directory for outputs (default: alongside input_csv).",
    )
    p.add_argument(
        "--incoming-type",
        default="SmsType.MESSAGE_TYPE_INBOX",
        help="Column value indicating incoming messages (default: SmsType.MESSAGE_TYPE_INBOX).",
    )
    p.add_argument(
        "--outgoing-type",
        default="SmsType.MESSAGE_TYPE_SENT",
        help="Column value indicating outgoing messages (default: SmsType.MESSAGE_TYPE_SENT).",
    )
    p.add_argument(
        "--time-window",
        type=str,
        default="D",
        choices=["15min", "H", "D"],
        help="Time window for SMS aggregation: 15min (15 minutes), H (hourly), or D (daily).",
    )
    return p.parse_args()


def summarize_by_day(df: pd.DataFrame) -> pd.DataFrame:
    """Summarize SMS messages by day, computing counts and timestamp ranges.

    Args:
        df: DataFrame containing SMS records filtered to one direction (incoming/outgoing).

    Returns:
        pd.DataFrame: Daily summary with message counts and first/last timestamps.
    """
    # Expect df to already be filtered to one direction and have 'timestamp'
    if df.empty:
        return pd.DataFrame(
            columns=["day_utc", "Timestamp_start", "Timestamp_end", "count"]
        )

    df = (
        df.dropna(subset=["timestamp"])
        .sort_values("timestamp")
        .reset_index(drop=True)
        .copy()
    )
    df["ts"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)

    g = df.groupby(df["ts"].dt.floor("D"))
    per_day = g.agg(
        Timestamp_start=("timestamp", lambda s: float(s.min()) / 1000.0),
        Timestamp_end=("timestamp", lambda s: float(s.max()) / 1000.0),
        count=("timestamp", "size"),
    ).reset_index(names="day_utc")

    return per_day


def _aggregate_by_window(
    df: pd.DataFrame, message_type: str
) -> pd.DataFrame:  # pragma: no cover - helper is simple
    """Aggregate filtered SMS records by the prepared `window_start` column."""
    subset = df[df["type"] == message_type].copy()
    if subset.empty:
        return pd.DataFrame(
            columns=["window_start", "count", "Timestamp_start", "Timestamp_end"]
        )

    return (
        subset.groupby("window_start")
        .agg(
            count=("timestamp", "size"),
            Timestamp_start=("timestamp", lambda s: float(s.min()) / 1000.0),
            Timestamp_end=("timestamp", lambda s: float(s.max()) / 1000.0),
        )
        .reset_index()
    )


def main(
    df: pd.DataFrame,
    incoming_type: str = "SmsType.MESSAGE_TYPE_INBOX",
    outgoing_type: str = "SmsType.MESSAGE_TYPE_SENT",
    time_window: str = "D",
) -> Dict[str, pd.DataFrame]:
    """Return engineered SMS features for incoming and outgoing traffic.

    Args:
        df: Raw SMS dataframe that contains at least the columns `timestamp` and `type`.
        incoming_type: Marker used in `type` column for incoming messages.
        outgoing_type: Marker used in `type` column for outgoing messages.
        time_window: Pandas-compatible resampling window (15min, H, D).

    Returns:
        dict[str, pd.DataFrame]: Window-level aggregates for incoming/outgoing messages.
            Keys: ``incoming`` and ``outgoing``.
    """
    features_df = df.copy()
    features_df["ts"] = pd.to_datetime(
        features_df["timestamp"], unit="ms", utc=True, errors="coerce"
    )
    features_df["window_start"] = features_df["ts"].dt.floor(time_window)

    incoming_features = _aggregate_by_window(features_df, incoming_type)
    outgoing_features = _aggregate_by_window(features_df, outgoing_type)

    return {"incoming": incoming_features, "outgoing": outgoing_features}


def cli() -> None:
    """Command-line entry point to generate CSV outputs."""
    args = parse_args()
    outdir = args.outdir or os.path.dirname(args.input_csv) or "."
    Path(outdir).mkdir(parents=True, exist_ok=True)
    prefix = os.path.join(outdir, Path(args.input_csv).stem)

    df = pd.read_csv(args.input_csv)
    features = main(
        df,
        incoming_type=args.incoming_type,
        outgoing_type=args.outgoing_type,
        time_window=args.time_window,
    )
    window_name = {"15min": "15-minute", "H": "hourly", "D": "daily"}[args.time_window]

    incoming_path = f"{prefix}_sms_incoming_{window_name}.csv"
    features["incoming"].to_csv(incoming_path, index=False)
    print(f"Saved incoming-per-{window_name} to: {incoming_path}")
    print(
        "Total Number of Incoming messages:",
        int(features["incoming"]["count"].sum()) if not features["incoming"].empty else 0,
    )

    outgoing_path = f"{prefix}_sms_outgoing_{window_name}.csv"
    features["outgoing"].to_csv(outgoing_path, index=False)
    print(f"Saved outgoing-per-{window_name} to: {outgoing_path}")
    print(
        "Total Number of Outgoing messages:",
        int(features["outgoing"]["count"].sum()) if not features["outgoing"].empty else 0,
    )


if __name__ == "__main__":
    cli()
