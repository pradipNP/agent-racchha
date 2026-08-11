"""Contracts for resolving raw user utterances into executable command strings."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.core.context.models import SessionContext
from app.core.intent.models import ResolvedIntent


@runtime_checkable
class IntentResolver(Protocol):
    """
    Maps a raw user utterance into one or more structured intents.

    Future AI implementations can use session context and available command
    metadata while preserving the existing decomposition and execution pipeline.
    """

    def resolve(
        self,
        utterance: str,
        *,
        context: SessionContext,
        available_commands: list[str],
    ) -> list[ResolvedIntent]:
        """Return structured intents to feed into the existing command pipeline."""
