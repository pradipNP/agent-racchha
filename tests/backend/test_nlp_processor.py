"""Unit and integration tests for RuleBasedLanguageProcessor."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.nlp.processor import RuleBasedLanguageProcessor
from app.main import app

client = TestClient(app)


@pytest.fixture
def processor() -> RuleBasedLanguageProcessor:
    return RuleBasedLanguageProcessor()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Please, can you launch the text editor?", "open notepad"),
        ("Could you start the file manager?", "open explorer"),
        ("Run Calculator!", "open calculator"),
        ("launch paint please", "open paint"),
        ("start task manager", "open task manager"),
        ("open settings", "open settings"),
        ("Please launch the web browser", "open chrome"),
    ],
)
def test_processor_normalizes_conversational_input(
    processor: RuleBasedLanguageProcessor, raw: str, expected: str
) -> None:
    assert processor.process(raw) == expected


@patch("app.core.plugins.system_plugin.subprocess.Popen")
def test_command_accepts_natural_language_notepad(mock_popen) -> None:
    response = client.post(
        "/command",
        json={"command": "Please, can you launch the text editor?"},
    )

    assert response.status_code == 200
    assert response.json()["plugin"] == "SystemPlugin"
    assert response.json()["status"] == "success"
    mock_popen.assert_called_once()


@patch("app.core.plugins.chrome_plugin.ChromePlugin.execute")
def test_command_accepts_natural_language_browser(mock_execute) -> None:
    from app.core.plugins.plugin_result import PluginResult

    mock_execute.return_value = PluginResult(
        status="success", message="Command executed"
    )

    response = client.post(
        "/command",
        json={"command": "Could you please start the web browser?"},
    )

    assert response.status_code == 200
    assert response.json()["plugin"] == "ChromePlugin"
    mock_execute.assert_called_once()
