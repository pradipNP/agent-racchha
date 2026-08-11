"""Integration tests for POST /command endpoint."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_command_open_chrome_success() -> None:
    response = client.post("/command", json={"command": "open chrome"})

    assert response.status_code == 200
    assert response.json() == {
        "plugin": "ChromePlugin",
        "status": "success",
        "message": "Command executed",
    }


def test_command_empty_returns_400() -> None:
    response = client.post("/command", json={"command": ""})

    assert response.status_code == 422


def test_command_unsupported_returns_404() -> None:
    response = client.post("/command", json={"command": "open firefox"})

    assert response.status_code == 404
