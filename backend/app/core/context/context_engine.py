"""In-memory session context engine for the current Racchha AI session."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from app.core.context.models import SessionContext
from app.core.logger.logger import get_logger


class ContextEngine:
    """
    Maintains short-lived session state for the active assistant session.

    State lives in process memory only — no database or disk persistence.
    """

    def __init__(self, session_id: str | None = None) -> None:
        self._session_id = session_id or str(uuid.uuid4())
        self._last_normalized_command: str | None = None
        self._last_plugin_executed: str | None = None
        self._last_application_referenced: str | None = None
        self._timestamp: datetime | None = None
        self._logger = get_logger(__name__)

    @property
    def session_id(self) -> str:
        return self._session_id

    def update(
        self,
        *,
        normalized_command: str,
        plugin_executed: str,
        application_referenced: str,
    ) -> SessionContext:
        """Record the outcome of the most recently processed command."""
        self._last_normalized_command = normalized_command
        self._last_plugin_executed = plugin_executed
        self._last_application_referenced = application_referenced
        self._timestamp = datetime.now(UTC)

        self._logger.info(
            "Context updated: session=%s command=%s plugin=%s application=%s",
            self._session_id,
            normalized_command,
            plugin_executed,
            application_referenced,
        )

        return self.get_context()

    def get_context(self) -> SessionContext:
        """Return an immutable snapshot of the current session context."""
        return SessionContext(
            session_id=self._session_id,
            last_normalized_command=self._last_normalized_command,
            last_plugin_executed=self._last_plugin_executed,
            last_application_referenced=self._last_application_referenced,
            timestamp=self._timestamp,
        )

    def clear(self) -> None:
        """Reset mutable session fields while preserving the session identifier."""
        self._last_normalized_command = None
        self._last_plugin_executed = None
        self._last_application_referenced = None
        self._timestamp = None
        self._logger.info("Context cleared for session=%s", self._session_id)
