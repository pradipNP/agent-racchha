"""Tests for ConversationPlugin discovery and command handling."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.command_engine.command import Command
from app.core.plugins.conversation_plugin import ConversationPlugin
from app.core.plugins.plugin_discovery import discover_plugins
from app.main import app

client = TestClient(app)


def test_discover_plugins_includes_conversation_plugin() -> None:
    names = {plugin.name for plugin in discover_plugins()}
    assert "ConversationPlugin" in names


@pytest.mark.parametrize(
    ("raw_command", "expected_message"),
    [
        ("hello raksha", "Hello! How can I help you today?"),
        ("hi raksha", "Hi! How can I help you today?"),
        ("hey raksha", "Hey! How can I help you today?"),
        ("good morning", "Good morning! I hope you have a wonderful day."),
        ("how are you", "I'm doing well, thank you for asking!"),
        ("who are you", "I'm Racchha AI, your desktop operating assistant."),
        ("what is your name", "My name is Racchha AI."),
    ],
)
def test_conversation_plugin_execute_returns_response(
    raw_command: str, expected_message: str
) -> None:
    plugin = ConversationPlugin()
    plugin.initialize()

    parts = raw_command.split(maxsplit=1)
    command = Command(raw=raw_command, action=parts[0], target=parts[1])

    result = plugin.execute(command)

    assert result.status == "success"
    assert result.message == expected_message


def test_post_command_hello_raksha_success() -> None:
    response = client.post("/command", json={"command": "hello raksha"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["plugin"] == "ConversationPlugin"
    assert payload["status"] == "success"
    assert payload["message"].strip()


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_open_notepad_still_uses_system_plugin(mock_popen) -> None:
    response = client.post("/command", json={"command": "open notepad"})

    assert response.status_code == 200
    assert response.json()["plugin"] == "SystemPlugin"
    mock_popen.assert_called_once()
