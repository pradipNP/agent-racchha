"""Integration tests for multi-command utterances and TTS hooks."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.task.models import TASK_SUCCESS_SPEECH
from app.dependencies import get_command_service, get_tts_service
from app.main import app
from app.services.command_service import CommandService
from app.services.tts_service import TTSService

client = TestClient(app)


@pytest.fixture
def mock_tts_service() -> TTSService:
    return TTSService(synthesizer=MagicMock())


@pytest.fixture
def command_service_with_mock_tts(mock_tts_service: TTSService) -> CommandService:
    from app.core.intent.ai_resolver import AiIntentResolver
    from app.core.intent.fallback import FallbackIntentResolver
    from app.core.intent.gemini_provider import GeminiIntentProvider
    from app.core.intent.passthrough import PassthroughIntentResolver
    from app.dependencies import (
        get_command_decomposer,
        get_command_engine,
        get_command_registry,
        get_context_engine,
        get_language_processor,
        get_task_executor,
        get_task_planner,
    )

    intent_resolver = FallbackIntentResolver(
        primary=AiIntentResolver(provider=GeminiIntentProvider(api_key="", model="")),
        fallback=PassthroughIntentResolver(),
    )

    return CommandService(
        command_engine=get_command_engine(),
        language_processor=get_language_processor(),
        context_engine=get_context_engine(),
        command_registry=get_command_registry(),
        command_decomposer=get_command_decomposer(),
        intent_resolver=intent_resolver,
        tts_service=mock_tts_service,
        task_planner=get_task_planner(),
        task_executor=get_task_executor(),
    )


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_multi_command_executes_sequentially(
    mock_popen,
    command_service_with_mock_tts: CommandService,
    mock_tts_service: TTSService,
) -> None:
    from app.domain.schemas.command import CommandRequest

    app.dependency_overrides[get_command_service] = lambda: command_service_with_mock_tts

    try:
        response = client.post(
            "/command",
            json={"command": "hello raksha open notepad"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["plugin"] == "Task"
    assert payload["status"] == "success"
    assert "Hello! How can I help you today?" in payload["message"]
    assert "Opened notepad" in payload["message"]
    assert payload["results"] == [
        {
            "command": "hello raksha",
            "plugin": "ConversationPlugin",
            "status": "success",
            "message": "Hello! How can I help you today?",
        },
        {
            "command": "open notepad",
            "plugin": "SystemPlugin",
            "status": "success",
            "message": "Opened notepad",
        },
    ]
    mock_popen.assert_called_once()
    mock_tts_service._synthesizer.speak.assert_called_once_with(TASK_SUCCESS_SPEECH)  # noqa: SLF001


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_single_command_still_returns_single_response_shape(
    mock_popen,
    command_service_with_mock_tts: CommandService,
) -> None:
    app.dependency_overrides[get_command_service] = lambda: command_service_with_mock_tts

    try:
        response = client.post("/command", json={"command": "hello raksha"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["plugin"] == "ConversationPlugin"
    assert payload["status"] == "success"
    assert "results" not in payload


def test_tts_failure_does_not_break_command_execution(
    command_service_with_mock_tts: CommandService,
    mock_tts_service: TTSService,
) -> None:
    from app.domain.schemas.command import CommandRequest

    mock_tts_service._synthesizer.speak.side_effect = RuntimeError("TTS failed")  # noqa: SLF001

    response = command_service_with_mock_tts.execute(
        CommandRequest(command="hello raksha")
    )

    assert response.status == "success"
    assert response.message == "Hello! How can I help you today?"
