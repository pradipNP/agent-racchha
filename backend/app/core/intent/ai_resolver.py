"""AI-backed intent resolver using the Gemini provider boundary."""

from __future__ import annotations

from app.core.context.models import SessionContext
from app.core.intent.gemini_provider import GeminiIntentProvider
from app.core.intent.models import ResolvedIntent


class AiIntentResolver:
    """Resolves user utterances through the Gemini intent provider."""

    def __init__(self, provider: GeminiIntentProvider | None = None) -> None:
        self._provider = provider or GeminiIntentProvider()

    def resolve(
        self,
        utterance: str,
        *,
        context: SessionContext,
        available_commands: list[str],
    ) -> list[ResolvedIntent]:
        return self._provider.resolve_intents(
            utterance,
            context=context,
            available_commands=available_commands,
        )
