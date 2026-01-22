"""
Device / sensor-related dataclasses were removed.

This module previously contained device payload types and integration token
structures (Canvas/Google Calendar). Those features were intentionally removed
to focus the backend on dialogue management. Importing this module will raise
an ImportError to make any remaining references explicit during cleanup.
"""

raise ImportError("app.classes.dataclasses was removed: device/sensor dataclasses and integration tokens are no longer included")
