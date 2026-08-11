"""Fallback chain for intent resolver implementations."""

from __future__ import annotations

from app.core.context.models import SessionContext
from app.core.intent.models import ResolvedIntent
from app.core.intent.protocol import IntentResolver
from app.core.logger.logger import get_logger


class FallbackIntentResolver:
    """
    Attempts resolution with a primary resolver and falls back on failure.

    Keeps the command pipeline local and deterministic until an AI provider
    is wired into the primary resolver.
    """

    def __init__(self, primary: IntentResolver, fallback: IntentResolver) -> None:
        self._primary = primary
        self._fallback = fallback
        self._logger = get_logger(__name__)

    def resolve(
        self,
        utterance: str,
        *,
        context: SessionContext,
        available_commands: list[str],
    ) -> list[ResolvedIntent]:
        try:
            return self._primary.resolve(
                utterance,
                context=context,
                available_commands=available_commands,
            )
        except Exception as exc:
            self._logger.warning(
                "Primary intent resolver failed; using fallback: %s", exc
            )
            return self._fallback.resolve(
                utterance,
                context=context,
                available_commands=available_commands,
            )
