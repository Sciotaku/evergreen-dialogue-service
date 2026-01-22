"""
Token store support was removed: Canvas and Google Calendar credential storage
are no longer part of the codebase after the integrations cleanup.

This file now raises on import so that any leftover references are obvious and
can be removed safely. If you intentionally need token storage again, re-add a
purpose-built implementation.
"""

raise ImportError("app.services.token_store was removed: token storage for Canvas/Google Calendar is no longer included")

