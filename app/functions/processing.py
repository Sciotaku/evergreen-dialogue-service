"""Convenience wrappers around the feature-engineering scripts.

This module exposes dataframe-in/dataframe-out helpers that call the refactored
scripts in ``app/scripts`` and convert their Pandas outputs into JSON-friendly
structures for API responses.
"""

from __future__ import annotations

from typing import Any, Callable, Dict

import pandas as pd

from app.classes.sensors import SupportedSensor
from app.scripts.Travel_final import main as travel_feature_main
from app.scripts.feature_engineering_calls import main as call_feature_main
from app.scripts.sms_final import main as sms_feature_main

JSONSerializable = Any


def _df_to_records(df: pd.DataFrame | None) -> list[dict[str, Any]]:
    """Return dataframe rows as dictionaries (safe for JSON serialization)."""
    if df is None or df.empty:
        return []
    sanitized = df.where(pd.notnull(df), None)
    return sanitized.to_dict(orient="records")


def process_sms_features(
    df: pd.DataFrame,
    *,
    incoming_type: str = "SmsType.MESSAGE_TYPE_INBOX",
    outgoing_type: str = "SmsType.MESSAGE_TYPE_SENT",
    time_window: str = "D",
) -> Dict[str, list[dict[str, Any]]]:
    """Return aggregated incoming/outgoing SMS features."""
    features = sms_feature_main(
        df,
        incoming_type=incoming_type,
        outgoing_type=outgoing_type,
        time_window=time_window,
    )
    return {direction: _df_to_records(feature_df) for direction, feature_df in features.items()}


def process_call_features(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Return the running totals for call duration and count."""
    engineered_df = call_feature_main(df)
    return _df_to_records(engineered_df)


def process_travel_features(
    df: pd.DataFrame,
    *,
    time_window: str = "D",
    eps_km: float = 0.3,
    min_samples: int = 8,
    round_places: int = 2,
    include_map_html: bool = False,
) -> Dict[str, Any]:
    """Return GPS-derived travel features (segments, aggregates, DBSCAN, etc.)."""
    features = travel_feature_main(
        df,
        time_window=time_window,
        eps_km=eps_km,
        min_samples=min_samples,
        round_places=round_places,
        build_map=include_map_html,
    )

    response: Dict[str, Any] = {
        "travel_info": _df_to_records(features["travel_info"]),
        "movement_segments": _df_to_records(features["movement_segments"]),
        "stop_segments": _df_to_records(features["stop_segments"]),
        "travel_by_window": _df_to_records(features["travel_by_window"]),
        "distinct_places": _df_to_records(features["distinct_places"]),
        "clusters": _df_to_records(features["clusters"]),
        "cluster_centers": _df_to_records(features["cluster_centers"]),
    }

    if include_map_html:
        travel_map = features.get("map")
        response["map_html"] = travel_map.get_root().render() if travel_map is not None else None

    return response


ProcessorFunc = Callable[..., JSONSerializable]

PROCESSOR_MAP: dict[SupportedSensor, ProcessorFunc] = {
    SupportedSensor.SMS: process_sms_features,
    SupportedSensor.CALLS: process_call_features,
    SupportedSensor.GPS: process_travel_features,
}


def process_sensor_dataframe(
    sensor: SupportedSensor, df: pd.DataFrame, **kwargs: Any
) -> JSONSerializable:
    """Route dataframe to the appropriate feature pipeline."""
    try:
        processor = PROCESSOR_MAP[sensor]
    except KeyError as exc:
        raise ValueError(f"No processor configured for sensor: {sensor}") from exc

    return processor(df, **kwargs)


__all__ = [
    "process_sms_features",
    "process_call_features",
    "process_travel_features",
    "process_sensor_dataframe",
    "PROCESSOR_MAP",
]
