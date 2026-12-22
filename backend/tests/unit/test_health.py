"""Unit tests for the M1 backend skeleton and health endpoint."""

from fastapi.testclient import TestClient

from app.api.v1 import health as health_module
from app.main import create_app


def test_root_health_returns_ok_and_request_id(monkeypatch) -> None:
    monkeypatch.setattr(
        health_module,
        "check_database_connection",
        lambda: {"status": "connected", "detail": "PostgreSQL responded to SELECT 1."},
    )
    client = TestClient(create_app())

    response = client.get("/health")

    assert response.status_code == 200
    assert "X-Request-ID" in response.headers
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "nexora-backend"
    assert body["currency"] == "INR"
    assert body["timezone"] == "Asia/Kolkata"
    assert body["database"]["status"] == "connected"


def test_api_v1_health_reports_unreachable_database_honestly(monkeypatch) -> None:
    monkeypatch.setattr(
        health_module,
        "check_database_connection",
        lambda: {
            "status": "unreachable",
            "detail": "PostgreSQL is not reachable at the configured DATABASE_URL.",
        },
    )
    client = TestClient(create_app())

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"]["status"] == "unreachable"
    assert "password" not in response.text.lower()


def test_unknown_route_uses_standard_error_envelope() -> None:
    client = TestClient(create_app())

    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "NOT_FOUND"
    assert "message" in body["error"]
    assert isinstance(body["error"]["details"], dict)
