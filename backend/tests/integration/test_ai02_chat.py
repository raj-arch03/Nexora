"""Integration tests for AI02 Nexora AI conversation and message foundation."""

from __future__ import annotations

import uuid
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.config.settings import get_settings
from app.main import app
from app.models.business import Organisation


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    engine = create_engine(get_settings().database_url, pool_pre_ping=True)
    with Session(engine) as session:
        org_exists = (
            session.execute(
                select(Organisation.id).where(Organisation.slug == "bluebird-stationers")
            ).scalar_one_or_none()
            is not None
        )
    if not org_exists:
        engine.dispose()
        pytest.skip("Bluebird dataset not seeded in PostgreSQL.")

    def _override_get_db() -> Generator[Session, None, None]:
        db = Session(engine)
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as tc:
            yield tc
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_ai_status_is_honest_development_placeholder(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "placeholder")
    get_settings.cache_clear()
    try:
        resp = client.get("/api/v1/ai/status")
        assert resp.status_code == 200
        body = resp.json()
        assert body["milestone"] == "AI07"
        assert body["llm_connected"] is False
        assert isinstance(body["rag_connected"], bool)
        assert body["tools_connected"] is True
        assert body["is_development_placeholder"] is True
        assert body["is_synthetic"] is True
    finally:
        get_settings.cache_clear()


def test_conversation_lifecycle_persistence_and_cleanup(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "placeholder")
    get_settings.cache_clear()
    try:
        _run_placeholder_lifecycle(client)
    finally:
        get_settings.cache_clear()


def _run_placeholder_lifecycle(client: TestClient) -> None:
    # 1. Explicit create conversation
    created = client.post("/api/v1/ai/conversations", json={})
    assert created.status_code == 201
    cid = created.json()["id"]
    assert created.json()["messages"] == []

    try:
        # 2. Send first message (auto-titles thread, returns explicit development placeholder)
        msg1 = client.post(
            "/api/v1/ai/chat",
            json={"conversation_id": cid, "message": "What was October 2026 revenue?"},
        )
        assert msg1.status_code == 200
        b1 = msg1.json()
        assert b1["conversation_id"] == cid
        assert b1["model_info"]["is_development_placeholder"] is True
        assert b1["model_info"]["model_class"] == "fake"
        assert "Development Response" in b1["answer"]
        assert "ProfitPilot" in b1["answer"]
        assert b1["evidence"] == []
        assert b1["claims"] == []
        assert b1["conversation_title"] == "What was October 2026 revenue?"

        # 3. Send follow-up message in same conversation
        msg2 = client.post(
            "/api/v1/ai/chat",
            json={"conversation_id": cid, "message": "Which SKUs are low on stock?"},
        )
        assert msg2.status_code == 200
        assert "SupplyIQ" in msg2.json()["answer"]

        # 4. Retrieve persisted history and confirm chronological ordering & timestamps
        detail = client.get(f"/api/v1/ai/conversations/{cid}")
        assert detail.status_code == 200
        msgs = detail.json()["messages"]
        assert len(msgs) == 4
        assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant"]
        assert msgs[0]["content"] == "What was October 2026 revenue?"
        assert msgs[2]["content"] == "Which SKUs are low on stock?"

        # 5. List endpoint includes conversation with accurate count
        listing = client.get("/api/v1/ai/conversations")
        assert listing.status_code == 200
        match = next(item for item in listing.json()["items"] if item["id"] == cid)
        assert match["message_count"] == 4
    finally:
        # Leave synthetic DB clean after test run.
        deleted = client.delete(f"/api/v1/ai/conversations/{cid}")
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True

    assert client.get(f"/api/v1/ai/conversations/{cid}").status_code == 404


def test_empty_message_and_unknown_ids_rejected(client: TestClient) -> None:
    assert client.post("/api/v1/ai/chat", json={"message": ""}).status_code == 422
    assert client.post("/api/v1/ai/chat", json={"message": "   \n\t  "}).status_code == 422
    assert (
        client.post(
            "/api/v1/ai/chat",
            json={"message": "hello", "coordinator_mode": "invalid_mode"},
        ).status_code
        == 422
    )
    assert client.get(f"/api/v1/ai/conversations/{uuid.uuid4()}").status_code == 404
    assert client.get("/api/v1/ai/conversations/not-a-uuid").status_code == 422


def test_existing_four_integrated_modules_remain_healthy(client: TestClient) -> None:
    fin = client.get(
        "/api/v1/finance/summary",
        params={"start": "2025-01-01", "end": "2026-11-01", "as_of": "2026-10-31"},
    )
    assert fin.status_code == 200
    assert fin.json()["metrics"]["revenue"] == "4215292.50"

    inv = client.get("/api/v1/inventory/summary", params={"as_of": "2026-10-31"})
    assert inv.status_code == 200
    assert inv.json()["known_valuation"] == "58717.00"

    nb = client.get(
        "/api/v1/neurobiz/summary",
        params={"start": "2025-01-01", "end": "2026-11-01", "as_of": "2026-10-31"},
    )
    assert nb.status_code == 200
    assert nb.json()["financials"]["revenue"] == "4215292.50"

    fc = client.get("/api/v1/forecasts/summary")
    assert fc.status_code == 200
    assert fc.json()["has_runs"] is True
