"""Tests for SystemPlugin discovery, metadata, and command execution."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.command_engine.command import Command
from app.core.plugins.plugin_discovery import discover_plugins
from app.core.plugins.system_plugin import SystemPlugin
from app.main import app

client = TestClient(app)

SYSTEM_COMMANDS = [
    ("open notepad", "notepad.exe"),
    ("open calculator", "calc.exe"),
    ("open paint", "mspaint.exe"),
    ("open explorer", "explorer.exe"),
    ("open task manager", "taskmgr.exe"),
]


def test_discover_plugins_includes_system_plugin() -> None:
    names = {plugin.name for plugin in discover_plugins()}
    assert "SystemPlugin" in names


def test_system_plugin_metadata() -> None:
    plugin = SystemPlugin()
    plugin.initialize()

    assert plugin.metadata.name == "SystemPlugin"
    assert plugin.metadata.version == "1.0.0"
    assert plugin.metadata.description == "Handles Windows system application commands"
    assert plugin.metadata.supported_commands == [
        "open notepad",
        "open calculator",
        "open paint",
        "open explorer",
        "open settings",
        "open task manager",
    ]


def test_get_plugins_lists_system_plugin() -> None:
    response = client.get("/plugins")

    assert response.status_code == 200

    system = next(p for p in response.json() if p["name"] == "SystemPlugin")
    assert system["version"] == "1.0.0"
    assert system["description"] == "Handles Windows system application commands"
    assert system["supported_commands"] == [
        "open notepad",
        "open calculator",
        "open paint",
        "open explorer",
        "open settings",
        "open task manager",
    ]


@pytest.mark.parametrize(("raw_command", "executable"), SYSTEM_COMMANDS)
@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_command_open_executable_success(
    mock_popen: MagicMock, raw_command: str, executable: str
) -> None:
    response = client.post("/command", json={"command": raw_command})

    assert response.status_code == 200
    payload = response.json()
    target = raw_command.split(maxsplit=1)[1]
    assert payload["plugin"] == "SystemPlugin"
    assert payload["status"] == "success"
    assert target.replace(" ", "") in payload["message"].lower().replace(" ", "")

    mock_popen.assert_called_once()
    launched_command = mock_popen.call_args.args[0]
    assert launched_command == [executable]


@patch("app.core.plugins.system_plugin.os.startfile")
def test_command_open_settings_success(mock_startfile: MagicMock) -> None:
    response = client.post("/command", json={"command": "open settings"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["plugin"] == "SystemPlugin"
    assert payload["status"] == "success"
    assert "settings" in payload["message"].lower()
    mock_startfile.assert_called_once_with("ms-settings:")


@patch("app.core.plugins.system_plugin.subprocess.Popen", side_effect=FileNotFoundError)
def test_command_open_notepad_returns_error_when_missing(mock_popen: MagicMock) -> None:
    response = client.post("/command", json={"command": "open notepad"})

    assert response.status_code == 200
    assert response.json()["plugin"] == "SystemPlugin"
    assert response.json()["status"] == "error"
    assert "not found" in response.json()["message"].lower()
    mock_popen.assert_called_once()


@patch("app.core.plugins.system_plugin.sys.platform", "linux")
def test_system_plugin_execute_returns_error_on_non_windows() -> None:
    plugin = SystemPlugin()
    plugin.initialize()

    result = plugin.execute(Command(raw="open notepad", action="open", target="notepad"))

    assert result.status == "error"
    assert result.message == "SystemPlugin is only supported on Windows."
