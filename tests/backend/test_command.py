"""Integration tests for POST /command endpoint."""

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.core.intent.passthrough import PassthroughIntentResolver
from app.dependencies import (
    get_command_decomposer,
    get_command_engine,
    get_command_registry,
    get_context_engine,
    get_command_service,
    get_intent_resolver,
    get_language_processor,
    get_task_executor,
    get_task_planner,
)
from app.main import app
from app.services.command_service import CommandService
from app.services.tts_service import TTSService

client = TestClient(app)


def test_command_open_chrome_success() -> None:
    response = client.post("/command", json={"command": "open chrome"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["plugin"] == "ChromePlugin"
    assert payload["status"] == "success"
    assert payload["message"].strip()


def test_command_empty_returns_400() -> None:
    response = client.post("/command", json={"command": ""})

    assert response.status_code == 422


def test_command_unsupported_returns_404() -> None:
    passthrough_service = CommandService(
        command_engine=get_command_engine(),
        language_processor=get_language_processor(),
        context_engine=get_context_engine(),
        command_registry=get_command_registry(),
        command_decomposer=get_command_decomposer(),
        intent_resolver=PassthroughIntentResolver(),
        tts_service=TTSService(synthesizer=MagicMock()),
        task_planner=get_task_planner(),
        task_executor=get_task_executor(),
    )
    app.dependency_overrides[get_command_service] = lambda: passthrough_service
    try:
        response = client.post("/command", json={"command": "open firefox"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 404
