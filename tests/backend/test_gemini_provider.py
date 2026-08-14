"""Tests for the Gemini intent provider boundary."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from app.core.context.context_engine import ContextEngine
from app.core.context.models import ComputerContext, SessionContext
from app.core.intent.ai_resolver import AiIntentResolver
from app.core.intent.errors import GeminiConfigurationError, GeminiResponseError
from app.core.intent.fallback import FallbackIntentResolver
from app.core.intent.gemini_provider import GeminiIntentProvider
from app.core.intent.models import ResolvedIntent
from app.core.intent.prompt_builder import build_intent_resolution_prompt
from app.core.intent.passthrough import PassthroughIntentResolver
from app.core.observation.models import FilesystemContext, ObservationSnapshot, WindowInfo
from app.dependencies import (
    get_command_decomposer,
    get_command_engine,
    get_command_registry,
    get_context_engine,
    get_language_processor,
    get_task_executor,
    get_task_planner,
)
from app.domain.schemas.command import CommandRequest
from app.services.command_service import CommandService
from app.services.tts_service import TTSService


@pytest.fixture
def session_context() -> SessionContext:
    return ContextEngine(session_id="gemini-provider-session").get_context()


def _valid_response_json() -> str:
    return json.dumps(
        {
            "intents": [
                {
                    "canonical_command": "open notepad",
                    "confidence": 0.99,
                    "parameters": {},
                    "referent": None,
                    "mode": "execute",
                    "clarification_message": None,
                }
            ]
        }
    )


def test_gemini_provider_parses_successful_structured_response(
    session_context: SessionContext,
) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")

    with patch.object(provider, "_generate_json", return_value=_valid_response_json()):
        result = provider.resolve_intents(
            "notepad kholo",
            context=session_context,
            available_commands=["open notepad"],
        )

    assert result == [
        ResolvedIntent(
            canonical_command="open notepad",
            confidence=0.99,
            mode="execute",
        )
    ]


def test_gemini_provider_raises_on_invalid_json(session_context: SessionContext) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")

    with patch.object(provider, "_generate_json", return_value="not-json"):
        with pytest.raises(GeminiResponseError, match="invalid JSON"):
            provider.resolve_intents(
                "open notepad",
                context=session_context,
                available_commands=["open notepad"],
            )


def test_gemini_provider_raises_on_invalid_resolved_intent_data(
    session_context: SessionContext,
) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    payload = json.dumps(
        {
            "intents": [
                {
                    "canonical_command": "open notepad",
                    "confidence": 2.0,
                    "mode": "execute",
                }
            ]
        }
    )

    with patch.object(provider, "_generate_json", return_value=payload):
        with pytest.raises(GeminiResponseError):
            provider.resolve_intents(
                "open notepad",
                context=session_context,
                available_commands=["open notepad"],
            )


def test_gemini_provider_raises_when_api_key_missing(
    session_context: SessionContext,
) -> None:
    provider = GeminiIntentProvider(api_key="")

    with pytest.raises(GeminiConfigurationError, match="GEMINI_API_KEY"):
        provider.resolve_intents(
            "open notepad",
            context=session_context,
            available_commands=["open notepad"],
        )


def test_gemini_provider_raises_when_model_missing(
    session_context: SessionContext,
) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="")

    with pytest.raises(GeminiConfigurationError, match="GEMINI_MODEL"):
        provider.resolve_intents(
            "open notepad",
            context=session_context,
            available_commands=["open notepad"],
        )


def test_gemini_provider_empty_model_falls_back_through_resolver_chain(
    session_context: SessionContext,
) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="")

    resolver = FallbackIntentResolver(
        primary=AiIntentResolver(provider=provider),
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


def test_gemini_provider_timeout_failure_falls_back_through_resolver_chain(
    session_context: SessionContext,
) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")

    with patch.object(
        provider,
        "_generate_json",
        side_effect=TimeoutError("request timed out"),
    ):
        resolver = FallbackIntentResolver(
            primary=AiIntentResolver(provider=provider),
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


def test_ai_intent_resolver_missing_api_key_falls_back(
    session_context: SessionContext,
) -> None:
    resolver = FallbackIntentResolver(
        primary=AiIntentResolver(provider=GeminiIntentProvider(api_key="", model="")),
        fallback=PassthroughIntentResolver(),
    )

    result = resolver.resolve(
        "open notepad",
        context=session_context,
        available_commands=["open notepad"],
    )

    assert result[0].canonical_command == "open notepad"


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_wired_resolver_open_notepad_still_works_without_api_key(mock_popen) -> None:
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

    response = service.execute(CommandRequest(command="open notepad"))

    assert response.plugin == "SystemPlugin"
    assert response.status == "success"
    mock_popen.assert_called_once()


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_wired_resolver_multi_command_still_works_without_api_key(mock_popen) -> None:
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


def test_gemini_provider_parses_conversation_intent_with_response_message(
    session_context: SessionContext,
) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    payload = json.dumps(
        {
            "intents": [
                {
                    "canonical_command": "",
                    "confidence": 0.95,
                    "parameters": {},
                    "referent": None,
                    "mode": "conversation",
                    "clarification_message": None,
                    "response_message": "Main theek hoon! Aap kaise hain?",
                }
            ]
        }
    )

    with patch.object(provider, "_generate_json", return_value=payload):
        result = provider.resolve_intents(
            "Racchha Gurubhai, kya haal hai?",
            context=session_context,
            available_commands=["open notepad"],
        )

    assert result == [
        ResolvedIntent(
            canonical_command="",
            confidence=0.95,
            mode="conversation",
            response_message="Main theek hoon! Aap kaise hain?",
        )
    ]


def test_gemini_provider_raises_when_conversation_missing_response_message(
    session_context: SessionContext,
) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    payload = json.dumps(
        {
            "intents": [
                {
                    "canonical_command": "",
                    "confidence": 0.95,
                    "mode": "conversation",
                    "response_message": None,
                }
            ]
        }
    )

    with patch.object(provider, "_generate_json", return_value=payload):
        with pytest.raises(GeminiResponseError, match="response_message"):
            provider.resolve_intents(
                "Racchha Gurubhai, kya haal hai?",
                context=session_context,
                available_commands=["open notepad"],
            )


def test_gemini_provider_rejects_unregistered_execute_command(
    session_context: SessionContext,
) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    payload = json.dumps(
        {
            "intents": [
                {
                    "canonical_command": "increase brightness",
                    "confidence": 0.95,
                    "mode": "execute",
                }
            ]
        }
    )

    with patch.object(provider, "_generate_json", return_value=payload):
        with pytest.raises(GeminiResponseError, match="unsupported canonical_command"):
            provider.resolve_intents(
                "brightness badhao",
                context=session_context,
                available_commands=["open notepad"],
            )


def test_prompt_includes_computer_and_goal_context() -> None:
    engine = ContextEngine(session_id="prompt-computer-context")
    engine.update_from_observation(
        ObservationSnapshot(
            foreground=WindowInfo(
                hwnd=1,
                title="My Resume",
                process_name="explorer.exe",
                is_foreground=True,
            ),
            filesystem=FilesystemContext(current_path="D:\\My Resume", source="address_bar"),
            summary="Explorer at D:\\My Resume",
        )
    )
    engine.set_active_goal(
        active_goal="Open My Resume folder",
        goal_status="running",
        completed_steps=1,
        total_steps=2,
    )
    engine.set_browser_context(
        debug_port=9222,
        profile_dir="C:\\tmp\\profile",
        current_url="https://www.youtube.com/",
        verified=True,
    )
    context = engine.get_context()

    prompt = build_intent_resolution_prompt(
        utterance="Usme resume file kholo",
        context=context,
        available_commands=["open notepad"],
    )

    assert "CURRENT COMPUTER CONTEXT" in prompt
    assert "D:\\My Resume" in prompt
    assert "CURRENT BROWSER CONTEXT" in prompt
    assert "https://www.youtube.com/" in prompt
    assert "CURRENT GOAL CONTEXT" in prompt
    assert "Open My Resume folder" in prompt
    assert "Context resolution rules" in prompt


def test_gemini_provider_receives_computer_context_in_prompt() -> None:
    engine = ContextEngine(session_id="provider-computer-context")
    engine.set_computer_context(
        ComputerContext(
            active_application="explorer.exe",
            active_explorer_path="D:\\",
            last_action="navigate_path",
            last_action_result="verified",
        )
    )
    context = engine.get_context()
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")

    with patch.object(provider, "_generate_json", return_value=_valid_response_json()) as mock_generate:
        provider.resolve_intents(
            "My Resume folder kholo",
            context=context,
            available_commands=["open notepad"],
        )

    prompt = mock_generate.call_args.kwargs.get("prompt") or mock_generate.call_args.args[0]
    assert "CURRENT COMPUTER CONTEXT" in prompt
    assert "explorer.exe" in prompt
    assert "D:\\" in prompt

