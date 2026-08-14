"""Tests for fixed task completion TTS policy."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from app.core.context.context_engine import ContextEngine
from app.core.intent.models import ResolvedIntent
from app.core.task.models import TASK_FAILURE_SPEECH, TASK_SUCCESS_SPEECH
from app.domain.schemas.command import CommandRequest
from app.services.tts_service import TTSService
from helpers import build_command_service


class _StaticIntentResolver:
    def __init__(self, intents: list[ResolvedIntent]) -> None:
        self._intents = intents

    def resolve(self, utterance, *, context, available_commands):
        _ = utterance
        _ = context
        _ = available_commands
        return self._intents


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_successful_task_speaks_exact_success_phrase(mock_popen) -> None:
    mock_tts = MagicMock()
    service = build_command_service(
        intent_resolver=_StaticIntentResolver(
            [ResolvedIntent(canonical_command="open notepad", mode="execute")]
        ),
        tts_service=TTSService(synthesizer=mock_tts),
    )

    service.execute(CommandRequest(command="open notepad"))

    mock_tts.speak.assert_called_once_with(TASK_SUCCESS_SPEECH)


@patch("app.core.plugins.system_plugin.subprocess.Popen", side_effect=FileNotFoundError)
def test_failed_task_speaks_exact_failure_phrase(mock_popen) -> None:
    mock_tts = MagicMock()
    service = build_command_service(
        intent_resolver=_StaticIntentResolver(
            [ResolvedIntent(canonical_command="open notepad", mode="execute")]
        ),
        tts_service=TTSService(synthesizer=mock_tts),
    )

    service.execute(CommandRequest(command="open notepad"))

    mock_tts.speak.assert_called_once_with(TASK_FAILURE_SPEECH)


def test_conversation_still_uses_gemini_response_for_tts() -> None:
    mock_tts = MagicMock()
    conversational = "Main bilkul badhiya hoon Gurubhai!"
    service = build_command_service(
        intent_resolver=_StaticIntentResolver(
            [
                ResolvedIntent(
                    canonical_command="",
                    mode="conversation",
                    response_message=conversational,
                )
            ]
        ),
        tts_service=TTSService(synthesizer=mock_tts),
        context_engine=ContextEngine(session_id="conversation-tts"),
    )

    service.execute(CommandRequest(command="Racchha Gurubhai, kya haal hai?"))

    mock_tts.speak.assert_called_once_with(conversational)
