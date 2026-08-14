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
    assert chrome["name"] == "ChromePlugin"
    assert chrome["version"] == "2.0.0"
    assert "open chrome" in chrome["supported_commands"]
    assert "browser navigate" in chrome["supported_commands"]
    assert "browser search" in chrome["supported_commands"]
    assert "browser play result" in chrome["supported_commands"]
