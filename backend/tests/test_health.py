from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.workers.celery_app import ping


def test_healthz_returns_200() -> None:
    """Verify /healthz returns 200 OK with expected metadata."""
    client = TestClient(app)
    response = client.get("/healthz")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "land-record-api"
    assert "not legal advice" in payload["disclaimer"].lower()


def test_settings_defaults() -> None:
    """Verify default routing thresholds are loaded safely."""
    settings = get_settings()
    assert 0.0 <= settings.reject_threshold < settings.auto_accept_threshold <= 1.0


def test_worker_ping_task() -> None:
    """Verify Celery ping task executes synchronously."""
    assert ping() == "pong"
