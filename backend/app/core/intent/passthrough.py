"""Default intent resolver that preserves the incoming utterance unchanged."""

from __future__ import annotations

from app.core.context.models import SessionContext


class PassthroughIntentResolver:
    """Returns the raw utterance as a single-item list without modification."""

    def resolve(
        self,
        utterance: str,
        *,
        context: SessionContext,
        available_commands: list[str],
    ) -> list[str]:
        _ = context
        _ = available_commands
        return [utterance]
