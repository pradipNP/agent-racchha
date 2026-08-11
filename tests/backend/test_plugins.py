"""Integration tests for GET /plugins endpoint."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_list_plugins_returns_chrome_plugin() -> None:
    response = client.get("/plugins")

    assert response.status_code == 200

    plugins = response.json()
    assert len(plugins) >= 1

    chrome = next(p for p in plugins if p["name"] == "ChromePlugin")
    assert chrome == {
        "name": "ChromePlugin",
        "version": "1.0.0",
        "description": "Handles Chrome-related commands",
        "supported_commands": ["open chrome"],
    }
