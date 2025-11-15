"""
Integration clients for external academic services such as Canvas and Google Calendar.

These modules expose async-friendly client abstractions that can be reused across the
application without relying on HTTP endpoints. The public surface is intentionally small
and focused on the core data that the device ingest pipeline needs.
"""

__all__ = [
    "canvas",
    "google_calendar",
]

