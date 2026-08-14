"""Tests for AI conversation, context memory, and natural execute responses."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from app.core.context.context_engine import ContextEngine, MAX_RECENT_TURNS
from app.core.context.models import SessionContext
from app.core.intent.ai_resolver import AiIntentResolver
from app.core.intent.errors import GeminiResponseError
from app.core.intent.fallback import FallbackIntentResolver
from app.core.intent.gemini_provider import GeminiIntentProvider
from app.core.intent.models import ResolvedIntent
from app.core.task.models import TASK_SUCCESS_SPEECH
from app.core.intent.passthrough import PassthroughIntentResolver
from app.core.intent.prompt_builder import build_intent_resolution_prompt
from app.dependencies import (
    get_command_decomposer,
    get_command_engine,
    get_command_registry,
    get_language_processor,
)
from app.domain.schemas.command import CommandRequest
from app.services.command_service import CommandService
from app.services.tts_service import TTSService
from helpers import build_command_service


@pytest.fixture
def isolated_context() -> ContextEngine:
    engine = ContextEngine(session_id="ai-conversation-session")
    engine.clear()
    return engine


@pytest.fixture
def session_context(isolated_context: ContextEngine) -> SessionContext:
    return isolated_context.get_context()


def _command_service(
    intent_resolver,
    context_engine: ContextEngine,
    mock_tts: MagicMock | None = None,
) -> CommandService:
    synthesizer = mock_tts or MagicMock()
    return build_command_service(
        intent_resolver=intent_resolver,
        context_engine=context_engine,
        tts_service=TTSService(synthesizer=synthesizer),
    )


def _intent_payload(mode: str, **fields: object) -> str:
    base = {
        "canonical_command": "",
        "confidence": 0.95,
        "parameters": {},
        "referent": None,
        "clarification_message": None,
        "response_message": None,
        "mode": mode,
    }
    base.update(fields)
    return json.dumps({"intents": [base]})


class _StaticIntentResolver:
    def __init__(self, intents: list[ResolvedIntent]) -> None:
        self._intents = intents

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
        return self._intents


def test_prompt_includes_recent_turns(session_context: SessionContext) -> None:
    engine = ContextEngine(session_id=session_context.session_id)
    engine.record_interaction(
        user_message="Racchha kya haal hai?",
        assistant_message="Main bilkul badhiya hoon Gurubhai!",
        mode="conversation",
        canonical_command=None,
        referent=None,
    )
    context = engine.get_context()

    prompt = build_intent_resolution_prompt(
        utterance="Python kya hota hai?",
        context=context,
        available_commands=["open notepad"],
    )

    assert "recent_turns" in prompt
    assert "Racchha kya haal hai?" in prompt
    assert "Python kya hota hai?" in prompt


def test_gemini_provider_parses_conversation_greeting(session_context: SessionContext) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    payload = _intent_payload(
        "conversation",
        canonical_command=None,
        response_message="Main bilkul badhiya hoon Gurubhai! Aap bataiye, main aaj aapki kya madad karun?",
    )

    with patch.object(provider, "_generate_json", return_value=payload):
        result = provider.resolve_intents(
            "Racchha Gurubhai, kya haal hai?",
            context=session_context,
            available_commands=["open notepad"],
        )

    assert result[0].mode == "conversation"
    assert "Gurubhai" in (result[0].response_message or "")


def test_gemini_provider_parses_knowledge_conversation(session_context: SessionContext) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    payload = _intent_payload(
        "conversation",
        response_message=(
            "Python ek popular programming language hai jo automation, web development, "
            "data science aur AI mein kaafi use hoti hai."
        ),
    )

    with patch.object(provider, "_generate_json", return_value=payload):
        result = provider.resolve_intents(
            "Python kya hota hai?",
            context=session_context,
            available_commands=["open notepad"],
        )

    assert result[0].mode == "conversation"
    assert "Python" in (result[0].response_message or "")


@pytest.mark.parametrize(
    ("utterance", "response_message"),
    [
        ("Notepad kholo", "Bilkul Gurubhai, Notepad khol raha hoon."),
        ("Open notepad", "Sure Gurubhai, opening Notepad."),
        ("notepad open kar do", "Bilkul Gurubhai, Notepad khol raha hoon."),
    ],
)
def test_gemini_provider_parses_execute_variants(
    session_context: SessionContext,
    utterance: str,
    response_message: str,
) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    payload = _intent_payload(
        "execute",
        canonical_command="open notepad",
        response_message=response_message,
    )

    with patch.object(provider, "_generate_json", return_value=payload):
        result = provider.resolve_intents(
            utterance,
            context=session_context,
            available_commands=["open notepad"],
        )

    assert result[0].mode == "execute"
    assert result[0].canonical_command == "open notepad"
    assert result[0].response_message == response_message


def test_gemini_provider_parses_clarify_intent(session_context: SessionContext) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    payload = _intent_payload(
        "clarify",
        canonical_command=None,
        confidence=0.55,
        clarification_message="Gurubhai, aap kis application ko band karna chahte hain?",
    )

    with patch.object(provider, "_generate_json", return_value=payload):
        result = provider.resolve_intents(
            "Usko band karo.",
            context=session_context,
            available_commands=["open notepad"],
        )

    assert result[0].mode == "clarify"
    assert "application" in (result[0].clarification_message or "")


def test_gemini_provider_parses_unsupported_intent(session_context: SessionContext) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    payload = _intent_payload(
        "unsupported",
        response_message=(
            "Ise abhi Racchha ke available computer capabilities ke through perform "
            "nahi kar sakta, Gurubhai."
        ),
    )

    with patch.object(provider, "_generate_json", return_value=payload):
        result = provider.resolve_intents(
            "Photoshop install karo",
            context=session_context,
            available_commands=["open notepad"],
        )

    assert result[0].mode == "unsupported"
    assert result[0].response_message


def test_gemini_provider_rejects_unsupported_without_response_message(
    session_context: SessionContext,
) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    payload = _intent_payload("unsupported", response_message=None)

    with patch.object(provider, "_generate_json", return_value=payload):
        with pytest.raises(GeminiResponseError, match="response_message"):
            provider.resolve_intents(
                "Install Photoshop",
                context=session_context,
                available_commands=["open notepad"],
            )


def test_gemini_provider_rejects_shell_command(session_context: SessionContext) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    payload = _intent_payload(
        "execute",
        canonical_command="run_powershell",
        response_message="Running shell.",
    )

    with patch.object(provider, "_generate_json", return_value=payload):
        with pytest.raises(GeminiResponseError, match="unsupported canonical_command"):
            provider.resolve_intents(
                "powershell chalao",
                context=session_context,
                available_commands=["open notepad"],
            )


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_execute_uses_fixed_task_success_tts_for_executable_intents(
    mock_popen, isolated_context: ContextEngine
) -> None:
    mock_tts = MagicMock()
    resolver = _StaticIntentResolver(
        [
            ResolvedIntent(
                canonical_command="open notepad",
                confidence=0.99,
                mode="execute",
                response_message="Bilkul Gurubhai, Notepad khol raha hoon.",
            )
        ]
    )
    service = _command_service(resolver, isolated_context, mock_tts)

    response = service.execute(CommandRequest(command="Notepad kholo"))

    assert response.status == "success"
    assert response.message == "Opened notepad"
    mock_tts.speak.assert_called_once_with(TASK_SUCCESS_SPEECH)
    mock_popen.assert_called_once()


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_execute_falls_back_to_plugin_message_in_api_when_gemini_response_missing(
    mock_popen, isolated_context: ContextEngine
) -> None:
    mock_tts = MagicMock()
    resolver = _StaticIntentResolver(
        [
            ResolvedIntent(
                canonical_command="open notepad",
                confidence=0.99,
                mode="execute",
            )
        ]
    )
    service = _command_service(resolver, isolated_context, mock_tts)

    response = service.execute(CommandRequest(command="Open notepad"))

    assert response.message == "Opened notepad"
    mock_tts.speak.assert_called_once_with(TASK_SUCCESS_SPEECH)


def test_conversation_records_context_turn(isolated_context: ContextEngine) -> None:
    mock_tts = MagicMock()
    resolver = _StaticIntentResolver(
        [
            ResolvedIntent(
                canonical_command="",
                mode="conversation",
                response_message="Main bilkul badhiya hoon Gurubhai!",
            )
        ]
    )
    service = _command_service(resolver, isolated_context, mock_tts)

    service.execute(CommandRequest(command="Racchha Gurubhai, kya haal hai?"))

    context = isolated_context.get_context()
    assert context.last_user_utterance == "Racchha Gurubhai, kya haal hai?"
    assert context.last_assistant_message == "Main bilkul badhiya hoon Gurubhai!"
    assert context.last_intent_mode == "conversation"
    assert len(context.recent_turns) == 1


def test_recent_turns_retained_across_conversation(isolated_context: ContextEngine) -> None:
    mock_tts = MagicMock()
    resolver = _StaticIntentResolver(
        [
            ResolvedIntent(
                canonical_command="",
                mode="conversation",
                response_message="Main bilkul badhiya hoon Gurubhai!",
            )
        ]
    )
    service = _command_service(resolver, isolated_context, mock_tts)

    service.execute(CommandRequest(command="Racchha kya haal hai?"))
    service.execute(CommandRequest(command="Python kya hota hai?"))

    context = isolated_context.get_context()
    assert len(context.recent_turns) == 2
    assert context.recent_turns[0].user_message == "Racchha kya haal hai?"
    assert context.recent_turns[1].user_message == "Python kya hota hai?"


def test_contextual_follow_up_included_in_prompt() -> None:
    engine = ContextEngine(session_id="follow-up-session")
    engine.record_interaction(
        user_message="Brightness badhao",
        assistant_message="Bilkul Gurubhai, brightness badha raha hoon.",
        mode="execute",
        canonical_command="increase brightness",
        referent="brightness",
        normalized_command="increase brightness",
        plugin_executed="SystemPlugin",
        application_referenced="brightness",
    )
    context = engine.get_context()

    prompt = build_intent_resolution_prompt(
        utterance="Thoda aur badhao",
        context=context,
        available_commands=["increase brightness", "open notepad"],
    )

    assert "Thoda aur badhao" in prompt
    assert "Brightness badhao" in prompt
    assert "increase brightness" in prompt


def test_gemini_failure_falls_back_to_deterministic_execute(
    session_context: SessionContext,
) -> None:
    provider = GeminiIntentProvider(api_key="test-key", model="test-model")
    resolver = FallbackIntentResolver(
        primary=AiIntentResolver(provider=provider),
        fallback=PassthroughIntentResolver(),
    )

    with patch.object(provider, "_generate_json", side_effect=TimeoutError("timeout")):
        result = resolver.resolve(
            "open notepad",
            context=session_context,
            available_commands=["open notepad"],
        )

    assert result[0].mode == "execute"
    assert result[0].canonical_command == "open notepad"


def test_recent_turns_are_bounded(isolated_context: ContextEngine) -> None:
    for index in range(MAX_RECENT_TURNS + 2):
        isolated_context.record_interaction(
            user_message=f"user-{index}",
            assistant_message=f"assistant-{index}",
            mode="conversation",
        )

    context = isolated_context.get_context()
    assert len(context.recent_turns) == MAX_RECENT_TURNS
    assert context.recent_turns[0].user_message == "user-2"
    assert context.recent_turns[-1].user_message == f"user-{MAX_RECENT_TURNS + 1}"
