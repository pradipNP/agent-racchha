"""Default intent resolver that preserves the incoming utterance unchanged."""

from __future__ import annotations

from app.core.context.models import SessionContext
from app.core.intent.models import ResolvedIntent


class PassthroughIntentResolver:
    """Returns the raw utterance as a single execute intent without modification."""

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
