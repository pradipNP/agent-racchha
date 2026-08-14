"""Tests ensuring task execution does not speak per-step Gemini messages."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from app.core.intent.models import ResolvedIntent
from app.core.task.models import TASK_SUCCESS_SPEECH
from app.domain.schemas.command import CommandRequest
from app.services.tts_service import TTSService
from helpers import build_command_service


class _MultiStepIntentResolver:
    def resolve(self, utterance, *, context, available_commands):
        _ = utterance
        _ = context
        _ = available_commands
        return [
            ResolvedIntent(
                canonical_command="open notepad",
                mode="execute",
                response_message="Bilkul Gurubhai, Notepad khol raha hoon.",
            ),
            ResolvedIntent(
                canonical_command="open calculator",
                mode="execute",
                response_message="Calculator bhi khol raha hoon.",
            ),
        ]


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_multi_step_task_speaks_only_once_with_success_phrase(mock_popen) -> None:
    mock_tts = MagicMock()
    service = build_command_service(
        intent_resolver=_MultiStepIntentResolver(),
        tts_service=TTSService(synthesizer=mock_tts),
    )

    service.execute(CommandRequest(command="open notepad then open calculator"))

    mock_tts.speak.assert_called_once_with(TASK_SUCCESS_SPEECH)
    speak_many = getattr(mock_tts, "speak_many", MagicMock())
    speak_many.assert_not_called()
