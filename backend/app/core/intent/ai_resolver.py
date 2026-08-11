"""Stub AI intent resolver for future provider integration."""

from __future__ import annotations

from app.core.context.models import SessionContext
from app.core.intent.models import ResolvedIntent


class AiIntentResolver:
    """
    Placeholder for a future AI-backed intent resolver.

    Currently returns a deterministic passthrough-style execute intent without
    making network calls or requiring external API credentials.
    """

    def resolve(
        self,
        utterance: str,
        *,
        context: SessionContext,
        available_commands: list[str],
    ) -> list[ResolvedIntent]:
        _ = context
        _ = available_commands
        return [
            ResolvedIntent(
                canonical_command=utterance,
                confidence=1.0,
                mode="execute",
            )
        ]
