"""Backend integration tests for Sprint 1."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_returns_app_info() -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "name": "Racchha AI",
        "version": "0.1.0",
        "status": "running",
    }
