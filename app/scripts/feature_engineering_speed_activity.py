# scripts/feature_engineering_speed_activity.py

from typing import cast

import pandas as pd


def extract_features(
    df: pd.DataFrame, max_speed_window: str = "15min", av_speed_window: str = "15min"
) -> pd.DataFrame:
    """Performs feature extraction on location data with specified time windows."""
    df["timestamp"] = pd.to_numeric(df["timestamp"], errors="coerce")
    df["speed"] = pd.to_numeric(df["speed"], errors="coerce")
    df["altitude"] = pd.to_numeric(df["altitude"], errors="coerce")
    df = df.dropna(subset=["timestamp", "speed", "altitude"])

    max_speed(df, window=max_speed_window)
    av_speed(df, window=av_speed_window)
    intra_variance(df)
    altitude_change(df)

    return df


def max_speed(df: pd.DataFrame, window: str = "15min") -> pd.DataFrame:
    """Finds max speed with default time window of 15 minutes; use %M for minutes, %h for hours, and %d for days."""
    df["max_speed"] = df["speed"].rolling(window=window, min_periods=1).max()
    return df


def av_speed(df: pd.DataFrame, window: str = "15min") -> pd.DataFrame:
    """Calculates avergae speed with default time window of 15 minutes; use %M for minutes, %h for hours, and %d for days."""
    df["average_speed"] = df["speed"].rolling(window=window, min_periods=1).mean()
    return df


def intra_variance(df: pd.DataFrame) -> pd.DataFrame:
    """Calculates day-to-day and week-to-week changes for max speed, average speed."""
    # still need to integrate distance traveled

    df["datetime"] = pd.to_datetime(df["timestamp"], unit="ms")
    df = df.set_index("datetime")
    df = df.sort_index()
    # df.index = pd.to_datetime(df.index)
    df["date"] = pd.Series(df.index).dt.normalize()

    daily = cast(
        pd.DataFrame, df.groupby("date")[["average_speed", "max_speed"]].mean()
    )

    var_cols = []
    for col in daily.columns:
        day_diff_col = f"{col}_day_diff"
        week_diff_col = f"{col}_week_diff"

        daily[day_diff_col] = daily[col] - daily[col].shift(1)
        daily[week_diff_col] = daily[col] - daily[col].shift(7)

        var_cols.extend([day_diff_col, week_diff_col])

    for col in var_cols:
        df[col] = daily[col].reindex(df["date"]).to_numpy()

    df = df.drop(columns=["date"])
    df = df.reset_index(drop=True)
    df = df.drop(columns=["datetime"], errors="ignore")

    return df


def altitude_change(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate altitude changes by timestamp (not window)."""
    df["altitude_change"] = df["altitude"].diff(periods=1).fillna(0)
    return df


def main() -> None:
    """Prompt user for file path, generates new csv with activity features."""
    path = input("Enter path to CSV file: ").strip()
    df = pd.read_csv(path)
    df = extract_features(df)
    df.to_csv(path.replace(".csv", "_with_features.csv"), index=False)


if __name__ == "__main__":
    main()
