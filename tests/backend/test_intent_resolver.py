"""Tests for the intent resolver abstraction."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.core.context.context_engine import ContextEngine
from app.core.context.models import SessionContext
from app.core.intent.models import ResolvedIntent
from app.core.intent.passthrough import PassthroughIntentResolver
from app.core.task.models import TASK_SUCCESS_SPEECH
from app.domain.schemas.command import CommandRequest
from app.services.tts_service import TTSService
from helpers import build_command_service


@pytest.fixture
def session_context() -> SessionContext:
    return ContextEngine(session_id="intent-test-session").get_context()


def test_resolved_intent_defaults() -> None:
    intent = ResolvedIntent(canonical_command="open notepad")

    assert intent.canonical_command == "open notepad"
    assert intent.confidence == 1.0
    assert intent.parameters == {}
    assert intent.referent is None
    assert intent.mode == "execute"
    assert intent.clarification_message is None
    assert intent.response_message is None


def test_resolved_intent_rejects_invalid_confidence() -> None:
    with pytest.raises(ValueError, match="confidence must be between 0.0 and 1.0"):
        ResolvedIntent(canonical_command="open notepad", confidence=1.5)


def test_passthrough_resolver_returns_one_resolved_intent(
    session_context: SessionContext,
) -> None:
    resolver = PassthroughIntentResolver()

    result = resolver.resolve(
        "open notepad",
        context=session_context,
        available_commands=["open notepad"],
    )

    assert len(result) == 1
    assert result[0] == ResolvedIntent(
        canonical_command="open notepad",
        confidence=1.0,
        mode="execute",
    )


def test_passthrough_resolver_preserves_punctuation_and_casing(
    session_context: SessionContext,
) -> None:
    resolver = PassthroughIntentResolver()
    utterance = "Racchha Gurubhai, aur kya haal hai?"

    result = resolver.resolve(
        utterance,
        context=session_context,
        available_commands=[],
    )

    assert len(result) == 1
    assert result[0].canonical_command == utterance
    assert result[0].mode == "execute"


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_command_service_executes_open_notepad(mock_popen) -> None:
    service = build_command_service()

    response = service.execute(CommandRequest(command="open notepad"))

    assert response.plugin == "SystemPlugin"
    assert response.status == "success"
    assert response.message == "Opened notepad"
    mock_popen.assert_called_once()


class _SplitIntentResolver:
    def resolve(
        self,
        utterance: str,
        *,
        context: SessionContext,
        available_commands: list[str],
    ) -> list[ResolvedIntent]:
        _ = utterance
        _ = context
        _ = available_commands
        return [
            ResolvedIntent(canonical_command="open notepad"),
            ResolvedIntent(canonical_command="open calculator"),
        ]


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_command_service_uses_resolver_output_before_execution(mock_popen) -> None:
    service = build_command_service(intent_resolver=_SplitIntentResolver())

    response = service.execute(CommandRequest(command="ignored utterance"))

    assert response.plugin == "Task"
    assert response.status == "success"
    assert [item.model_dump() for item in response.results or []] == [
        {
            "command": "open notepad",
            "plugin": "SystemPlugin",
            "status": "success",
            "message": "Opened notepad",
        },
        {
            "command": "open calculator",
            "plugin": "SystemPlugin",
            "status": "success",
            "message": "Opened calculator",
        },
    ]
    assert mock_popen.call_count == 2


class _ConversationIntentResolver:
    def resolve(
        self,
        utterance: str,
        *,
        context: SessionContext,
        available_commands: list[str],
    ) -> list[ResolvedIntent]:
        _ = utterance
        _ = context
        _ = available_commands
        return [
            ResolvedIntent(
                canonical_command="",
                confidence=0.95,
                mode="conversation",
                response_message="Main bilkul theek hoon, Gurubhai! Aap sunao.",
            )
        ]


class _ExecuteNotepadIntentResolver:
    def resolve(
        self,
        utterance: str,
        *,
        context: SessionContext,
        available_commands: list[str],
    ) -> list[ResolvedIntent]:
        _ = utterance
        _ = context
        _ = available_commands
        return [
            ResolvedIntent(
                canonical_command="open notepad",
                confidence=0.98,
                mode="execute",
                response_message="Bilkul Gurubhai, Notepad khol raha hoon.",
            )
        ]


def test_command_service_returns_conversation_response_with_tts() -> None:
    mock_tts = MagicMock()
    service = build_command_service(
        intent_resolver=_ConversationIntentResolver(),
        tts_service=TTSService(synthesizer=mock_tts),
    )

    response = service.execute(
        CommandRequest(command="Racchha Gurubhai, kya haal hai?")
    )

    assert response.plugin == "ConversationPlugin"
    assert response.status == "success"
    assert response.message == "Main bilkul theek hoon, Gurubhai! Aap sunao."
    mock_tts.speak.assert_called_once_with(
        "Main bilkul theek hoon, Gurubhai! Aap sunao."
    )


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_command_service_executes_notepad_from_resolved_execute_intent(
    mock_popen,
) -> None:
    mock_tts = MagicMock()
    service = build_command_service(
        intent_resolver=_ExecuteNotepadIntentResolver(),
        tts_service=TTSService(synthesizer=mock_tts),
    )

    response = service.execute(CommandRequest(command="Notepad kholo"))

    assert response.plugin == "SystemPlugin"
    assert response.status == "success"
    assert response.message == "Opened notepad"
    mock_tts.speak.assert_called_once_with(TASK_SUCCESS_SPEECH)
    mock_popen.assert_called_once()
