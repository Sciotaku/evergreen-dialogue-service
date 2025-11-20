import argparse
import os
from pathlib import Path

import pandas as pd


DEFAULT_DATA_PATH = "../../data/moodtriggers_00004/00004_call_record.csv"


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments for call feature engineering."""
    parser = argparse.ArgumentParser(
        description="Engineer aggregate call features (duration/count)."
    )
    parser.add_argument(
        "data_path",
        nargs="?",
        default=DEFAULT_DATA_PATH,
        help=f"Path to call CSV (default: {DEFAULT_DATA_PATH})",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Optional path for the engineered CSV (defaults to <input>_with_features.csv).",
    )
    return parser.parse_args()


def perform_feature_engineering(df: pd.DataFrame) -> pd.DataFrame:
    """Wrapper function to perform feature engineering on call data."""
    calculate_total_call_duration(df)
    calculate_total_call_count(df)
    return df


def calculate_total_call_duration(df: pd.DataFrame) -> pd.DataFrame:
    """Cumulate total call duration from call records in the DataFrame."""
    df["total_call_duration"] = df["duration"].cumsum()
    return df


def calculate_total_call_count(df: pd.DataFrame) -> pd.DataFrame:
    """Cumulate total call count from call records in the DataFrame."""
    df["total_call_count"] = range(1, len(df) + 1)
    return df


def main(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of the dataframe with engineered features added."""
    engineered_df = df.copy()
    return perform_feature_engineering(engineered_df)


def cli() -> None:
    """Command-line entry point for call feature engineering."""
    args = parse_args()
    data_path = args.data_path
    if not os.path.exists(data_path):
        print(f"Data path {data_path} does not exist. Exiting.")
        raise SystemExit(1)

    df = pd.read_csv(data_path)
    print(f"Loaded data from {data_path} with shape {df.shape}")

    print("Performing feature engineering on call data...")
    engineered_df = main(df)

    if engineered_df.empty:
        print("Feature engineering resulted in an empty DataFrame. No file saved.")
        raise SystemExit(1)

    output_path = args.output or str(
        Path(data_path).with_name(Path(data_path).stem + "_with_features.csv")
    )
    engineered_df.to_csv(output_path, index=False)

    print(f"Saved augmented data with features to {output_path}")
    print("Dataframe header after feature engineering:")
    print(engineered_df.head())
    print("Feature engineering completed successfully.")


if __name__ == "__main__":
    cli()
