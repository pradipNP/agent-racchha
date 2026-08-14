"""Tests for AI stub and fallback intent resolver wiring."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from app.core.context.context_engine import ContextEngine
from app.core.context.models import SessionContext
from app.core.intent.ai_resolver import AiIntentResolver
from app.core.intent.ai_resolver import AiIntentResolver
from app.core.intent.fallback import FallbackIntentResolver
from app.core.intent.gemini_provider import GeminiIntentProvider
from app.core.intent.passthrough import PassthroughIntentResolver
from app.core.intent.models import ResolvedIntent
from app.core.intent.passthrough import PassthroughIntentResolver
from app.dependencies import (
    get_command_decomposer,
    get_command_engine,
    get_command_registry,
    get_context_engine,
    get_intent_resolver,
    get_language_processor,
    get_task_executor,
    get_task_planner,
)
from app.domain.schemas.command import CommandRequest
from app.services.command_service import CommandService
from app.services.tts_service import TTSService


@pytest.fixture
def session_context() -> SessionContext:
    return ContextEngine(session_id="fallback-intent-session").get_context()


def test_ai_intent_resolver_delegates_to_provider(session_context: SessionContext) -> None:
    provider = MagicMock()
    provider.resolve_intents.return_value = [
        ResolvedIntent(
            canonical_command="open notepad",
            confidence=1.0,
            mode="execute",
        )
    ]
    resolver = AiIntentResolver(provider=provider)

    result = resolver.resolve(
        "open notepad",
        context=session_context,
        available_commands=["open notepad"],
    )

    provider.resolve_intents.assert_called_once_with(
        "open notepad",
        context=session_context,
        available_commands=["open notepad"],
    )
    assert result[0].canonical_command == "open notepad"


class _PrimaryIntentResolver:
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
        return [ResolvedIntent(canonical_command="open calculator")]


class _FailingPrimaryIntentResolver:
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
        raise RuntimeError("primary resolver unavailable")


def test_fallback_intent_resolver_returns_primary_result(
    session_context: SessionContext,
) -> None:
    resolver = FallbackIntentResolver(
        primary=_PrimaryIntentResolver(),
        fallback=PassthroughIntentResolver(),
    )

    result = resolver.resolve(
        "ignored",
        context=session_context,
        available_commands=[],
    )

    assert result == [ResolvedIntent(canonical_command="open calculator")]


def test_fallback_intent_resolver_uses_passthrough_on_primary_failure(
    session_context: SessionContext,
) -> None:
    resolver = FallbackIntentResolver(
        primary=_FailingPrimaryIntentResolver(),
        fallback=PassthroughIntentResolver(),
    )

    result = resolver.resolve(
        "open notepad",
        context=session_context,
        available_commands=["open notepad"],
    )

    assert result == [
        ResolvedIntent(
            canonical_command="open notepad",
            confidence=1.0,
            mode="execute",
        )
    ]


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_wired_intent_resolver_executes_open_notepad(mock_popen) -> None:
    gemini_message = "Bilkul Gurubhai, abhi Notepad khol raha hoon."
    intent_resolver = MagicMock()
    intent_resolver.resolve.return_value = [
        ResolvedIntent(
            canonical_command="open notepad",
            confidence=1.0,
            mode="execute",
            response_message=gemini_message,
        )
    ]
    service = CommandService(
        command_engine=get_command_engine(),
        language_processor=get_language_processor(),
        context_engine=get_context_engine(),
        command_registry=get_command_registry(),
        command_decomposer=get_command_decomposer(),
        intent_resolver=intent_resolver,
        tts_service=TTSService(synthesizer=MagicMock()),
        task_planner=get_task_planner(),
        task_executor=get_task_executor(),
    )

    response = service.execute(CommandRequest(command="open notepad"))

    assert response.plugin == "SystemPlugin"
    assert response.status == "success"
    assert response.message == "Opened notepad"
    mock_popen.assert_called_once()


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_wired_intent_resolver_supports_multi_command(mock_popen) -> None:
    intent_resolver = FallbackIntentResolver(
        primary=AiIntentResolver(provider=GeminiIntentProvider(api_key="", model="")),
        fallback=PassthroughIntentResolver(),
    )
    service = CommandService(
        command_engine=get_command_engine(),
        language_processor=get_language_processor(),
        context_engine=get_context_engine(),
        command_registry=get_command_registry(),
        command_decomposer=get_command_decomposer(),
        intent_resolver=intent_resolver,
        tts_service=TTSService(synthesizer=MagicMock()),
        task_planner=get_task_planner(),
        task_executor=get_task_executor(),
    )

    response = service.execute(CommandRequest(command="hello raksha open notepad"))

    assert response.plugin == "Task"
    assert response.status == "success"
    assert len(response.results or []) == 2
    mock_popen.assert_called_once()
