"""Integration tests for Context Engine in the command request flow."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.command_engine.decomposer import CommandDecomposer
from app.core.context.context_engine import ContextEngine
from app.core.intent.passthrough import PassthroughIntentResolver
from app.core.nlp.processor import RuleBasedLanguageProcessor
from app.dependencies import (
    get_command_decomposer,
    get_command_engine,
    get_command_registry,
    get_context_engine,
    get_language_processor,
    get_task_executor,
    get_task_planner,
)
from app.main import app
from app.services.command_service import CommandService
from app.services.tts_service import TTSService

client = TestClient(app)


@pytest.fixture
def isolated_context_engine() -> ContextEngine:
    engine = ContextEngine(session_id="integration-session")
    engine.clear()
    return engine


@pytest.fixture
def command_service(isolated_context_engine: ContextEngine) -> CommandService:
    return CommandService(
        command_engine=get_command_engine(),
        language_processor=get_language_processor(),
        context_engine=isolated_context_engine,
        command_registry=get_command_registry(),
        command_decomposer=get_command_decomposer(),
        intent_resolver=PassthroughIntentResolver(),
        tts_service=TTSService(synthesizer=MagicMock()),
        task_planner=get_task_planner(),
        task_executor=get_task_executor(),
    )


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_successful_command_updates_context(
    mock_popen, command_service: CommandService, isolated_context_engine: ContextEngine
) -> None:
    from app.domain.schemas.command import CommandRequest

    command_service.execute(CommandRequest(command="Please open notepad"))

    context = isolated_context_engine.get_context()
    assert context.session_id == "integration-session"
    assert context.last_normalized_command == "open notepad"
    assert context.last_plugin_executed == "SystemPlugin"
    assert context.last_application_referenced == "notepad"
    assert context.timestamp is not None
    mock_popen.assert_called_once()


def test_failed_command_does_not_update_context(
    command_service: CommandService, isolated_context_engine: ContextEngine
) -> None:
    from app.domain.schemas.command import CommandRequest

    with pytest.raises(Exception):
        command_service.execute(CommandRequest(command="open unknown-app"))

    context = isolated_context_engine.get_context()
    assert context.last_normalized_command is None
    assert context.last_plugin_executed is None
    assert context.last_application_referenced is None


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_post_command_updates_process_singleton_context(mock_popen) -> None:
    context_engine = get_context_engine()
    context_engine.clear()

    response = client.post("/command", json={"command": "open calculator"})

    assert response.status_code == 200

    context = context_engine.get_context()
    assert context.last_normalized_command == "open calculator"
    assert context.last_plugin_executed == "SystemPlugin"
    assert context.last_application_referenced == "calculator"


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_multi_word_application_is_stored_in_context(
    mock_popen, command_service: CommandService, isolated_context_engine: ContextEngine
) -> None:
    from app.domain.schemas.command import CommandRequest

    command_service.execute(CommandRequest(command="open task manager"))

    context = isolated_context_engine.get_context()
    assert context.last_application_referenced == "task manager"
