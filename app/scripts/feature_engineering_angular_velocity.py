# scripts/feature_engineering_angular_velocity.py

import os
import sys

import numpy as np
import pandas as pd
from scipy.signal import welch
from scipy.stats import entropy


def create_datetime_index(
    df: pd.DataFrame, time_col: str = "timestamp"
) -> pd.DataFrame:
    """Convert the time column to datetime and set it as the DataFrame index."""
    df[time_col] = pd.to_datetime(df[time_col], unit="us", errors="coerce")

    # sort by datetime index to allow for rolling time windows
    df = df.set_index(time_col).sort_index()

    df = df.loc[df.index.notna()]
    return df


def calculate_angular_velocity_magnitude(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate the magnitude of angular velocity from gyroscope data."""
    df["angular_velocity_magnitude"] = (
        df["x"] ** 2 + df["y"] ** 2 + df["z"] ** 2
    ) ** 0.5
    return df


def _calculate_angular_velocity_peak_flag(
    df: pd.DataFrame, threshold: float
) -> pd.DataFrame:
    """(Helper) Calculate if a given row exceeds the angular velocity peak threshold."""
    df["angular_velocity_peak_flag"] = (
        df["angular_velocity_magnitude"] > threshold
    ).astype(int)
    return df


def calculate_angular_velocity_peak_count_over_window(
    df: pd.DataFrame, window_size: str = "15min", threshold: float = 1.0
) -> pd.DataFrame:
    """Calculate the count of high-velocity peaks over a rolling time window."""
    if "angular_velocity_peak_flag" not in df.columns:
        df = _calculate_angular_velocity_peak_flag(df, threshold=threshold)

    df["angular_velocity_peak_count"] = (
        df["angular_velocity_peak_flag"]
        .rolling(window=window_size, min_periods=1)
        .sum()
    )
    return df


def calculate_mean_angular_velocity_over_window(
    df: pd.DataFrame, window_size: str = "15min"
) -> pd.DataFrame:
    """Calculate the mean angular velocity magnitude over a rolling window."""
    df["mean_angular_velocity"] = (
        df["angular_velocity_magnitude"]
        .rolling(window=window_size, min_periods=1)
        .mean()
    )
    return df


def calculate_variance_angular_velocity_over_window(
    df: pd.DataFrame, window_size: str = "15min"
) -> pd.DataFrame:
    """Calculate the variance of angular velocity magnitude over a rolling window."""
    df["variance_angular_velocity"] = (
        df["angular_velocity_magnitude"]
        .rolling(window=window_size, min_periods=1)
        .var()
    )
    return df


def calculate_total_angular_velocity_over_window(
    df: pd.DataFrame, window_size: str = "15min"
) -> pd.DataFrame:
    """Calculate the total angular velocity magnitude over a rolling window."""
    df["total_angular_velocity"] = (
        df["angular_velocity_magnitude"]
        .rolling(window=window_size, min_periods=1)
        .sum()
    )
    return df


def _compute_spectral_entropy_for_segment(segment: np.ndarray) -> float:
    """Helper function to calculate spectral entropy for a single segment."""
    f, pxx = welch(segment, nperseg=len(segment))

    # check for zero power spectrum (constant signal)
    pxx_sum = np.sum(pxx)
    if pxx_sum == 0:
        return np.nan

    pxx_norm = pxx / pxx_sum
    return float(entropy(pxx_norm))


def calculate_spectral_entropy_of_angular_velocity(
    df: pd.DataFrame, window_size: int = 256
) -> pd.DataFrame:
    """Compute spectral entropy of angular velocity magnitude over a rolling *sample* window."""
    df["spectral_entropy_angular_velocity"] = (
        df["angular_velocity_magnitude"]
        .rolling(window=window_size, min_periods=window_size)
        .apply(_compute_spectral_entropy_for_segment, raw=True)
    )

    return df


def perform_feature_engineering(df: pd.DataFrame) -> pd.DataFrame:
    """Wrapper function to perform feature engineering on angular velocity data."""
    df["timestamp"] = pd.to_numeric(df["timestamp"], errors="coerce")
    df = create_datetime_index(df)

    # drop rows with NaNs in x, y, z columns
    df = df.dropna(subset=["x", "y", "z"])
    if df.empty:
        print("DataFrame is empty after dropping NaNs. Exiting.")
        return df

    # --- Feature Calculation ---
    df = calculate_angular_velocity_magnitude(df)

    # Create the instantaneous peak flag
    peak_count_threshold = 1.0
    df = _calculate_angular_velocity_peak_flag(df, threshold=peak_count_threshold)

    # Calculate rolling statistics using time windows
    time_window = "15min"
    df = calculate_mean_angular_velocity_over_window(df, window_size=time_window)
    df = calculate_variance_angular_velocity_over_window(df, window_size=time_window)
    df = calculate_total_angular_velocity_over_window(df, window_size=time_window)

    # 3. Calculate the rolling peak count using the flag
    df = calculate_angular_velocity_peak_count_over_window(
        df, window_size=time_window, threshold=peak_count_threshold
    )

    # Calculate spectral entropy using a sample-based window
    # Note: Assumes relatively constant sampling rate.
    sample_window = 256
    df = calculate_spectral_entropy_of_angular_velocity(df, window_size=sample_window)

    return df


def main() -> None:
    """Main execution function for feature engineering on angular velocity data."""
    # --- Main Execution ---

    if len(sys.argv) == 2 and os.path.exists(sys.argv[1]):
        data_path = sys.argv[1]
    elif len(sys.argv) > 2:
        print("Usage: python3 feature_engineering_angular_velocity.py <data_path>")
        sys.exit(1)
    else:
        data_path = "../../data/moodtriggers_00004/00004_angular_velocity_sample.csv"
        print(f"No data path provided. Using default path: {data_path}")

    if len(sys.argv) > 1:
        data_path = sys.argv[1]

    if not os.path.exists(data_path):
        print(f"Data path {data_path} does not exist. Exiting.")
        sys.exit(1)

    df = pd.read_csv(data_path)
    print(f"Loaded data from {data_path} with shape {df.shape}")

    print("Performing feature engineering on angular velocity data...")
    df = perform_feature_engineering(df)

    if not df.empty:
        output_path = data_path.replace(".csv", "_with_features.csv")

        df = df.reset_index()

        df.to_csv(output_path, index=False)
        print(f"Saved augmented data with features to {output_path}")
        print("Dataframe header after feature engineering:")
        print(df.head())
        print("Feature engineering completed successfully.")
        print("Exiting...")
    else:
        print("Feature engineering resulted in an empty DataFrame. No file saved.")
        exit(1)


if __name__ == "__main__":
    main()
