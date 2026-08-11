"""Contracts for resolving raw user utterances into executable command strings."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.core.context.models import SessionContext


@runtime_checkable
class IntentResolver(Protocol):
    """
    Maps a raw user utterance into one or more canonical command strings.

    Future AI implementations can use session context and available command
    metadata while preserving the existing decomposition and execution pipeline.
    """

    def resolve(
        self,
        utterance: str,
        *,
        context: SessionContext,
        available_commands: list[str],
    ) -> list[str]:
        """Return command strings to feed into the existing command pipeline."""
