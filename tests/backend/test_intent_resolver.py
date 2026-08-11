"""Tests for the intent resolver abstraction."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.core.context.context_engine import ContextEngine
from app.core.context.models import SessionContext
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


def test_passthrough_resolver_returns_single_item_list(session_context: SessionContext) -> None:
    resolver = PassthroughIntentResolver()

    result = resolver.resolve(
        "open notepad",
        context=session_context,
        available_commands=["open notepad"],
    )

    assert result == ["open notepad"]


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

    assert result == ["Racchha Gurubhai, aur kya haal hai?"]


class _SplitIntentResolver:
    def resolve(
        self,
        utterance: str,
        *,
        context: SessionContext,
        available_commands: list[str],
    ) -> list[str]:
        _ = utterance
        _ = context
        _ = available_commands
        return ["open notepad", "open calculator"]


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
