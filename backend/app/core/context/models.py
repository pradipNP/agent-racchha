"""Session context data models."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class SessionContext:
    """Immutable snapshot of the current in-memory session state."""

    session_id: str
    last_normalized_command: str | None
    last_plugin_executed: str | None
    last_application_referenced: str | None
    timestamp: datetime | None
