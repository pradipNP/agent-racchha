"""Contracts for session context storage implementations."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.core.context.models import SessionContext


@runtime_checkable
class ContextStore(Protocol):
    """
    Interface for session context storage.

    The in-memory ContextEngine implements this today. A future Memory Engine
    can implement the same contract to add persistence without changing callers.
    """

    def update(
        self,
        *,
        normalized_command: str,
        plugin_executed: str,
        application_referenced: str,
    ) -> SessionContext: ...

    def get_context(self) -> SessionContext: ...

    def clear(self) -> None: ...
