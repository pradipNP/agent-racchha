"""Tests for the intent resolver abstraction."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.core.context.context_engine import ContextEngine
from app.core.context.models import SessionContext
from app.core.intent.models import ResolvedIntent
from app.core.intent.passthrough import PassthroughIntentResolver
from app.dependencies import (
    get_command_decomposer,
    get_command_engine,
    get_command_registry,
    get_context_engine,
    get_language_processor,
)
from app.domain.schemas.command import CommandRequest
from app.services.command_service import CommandService
from app.services.tts_service import TTSService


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
    service = CommandService(
        command_engine=get_command_engine(),
        language_processor=get_language_processor(),
        context_engine=get_context_engine(),
        command_registry=get_command_registry(),
        command_decomposer=get_command_decomposer(),
        intent_resolver=PassthroughIntentResolver(),
        tts_service=TTSService(synthesizer=MagicMock()),
    )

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
    service = CommandService(
        command_engine=get_command_engine(),
        language_processor=get_language_processor(),
        context_engine=get_context_engine(),
        command_registry=get_command_registry(),
        command_decomposer=get_command_decomposer(),
        intent_resolver=_SplitIntentResolver(),
        tts_service=TTSService(synthesizer=MagicMock()),
    )

    response = service.execute(CommandRequest(command="ignored utterance"))

    assert response.plugin == "Multiple"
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
