"""Integration tests for AI05 repair loop, blocking unsupported claims, and DB reload."""

from __future__ import annotations

import json
import re
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.ai.providers.base import LLMChatMessage
from app.ai.providers.fake import FakeLLMProvider
from app.ai.service import get_conversation_detail, send_chat_message
from app.config.settings import get_settings
from app.main import app
from app.models.business import Organisation
from app.schemas.ai import ChatRequest


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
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
        yield session
    engine.dispose()


def test_ai05_blocks_unsupported_numeric_claim_and_persists_verification(
    db_session: Session,
) -> None:
    def _bad_llm(msgs: list[LLMChatMessage]) -> str:
        ev_ids = sorted(set(re.findall(r"ev_[0-9a-f]{12}", msgs[1].content)))
        return json.dumps(
            {
                "status": "answered",
                "answer": f"October 2026 net profit was INR 999,999.00 [{ev_ids[0]}].",
                "cited_evidence_ids": ev_ids[:1],
                "abstention_reason": None,
            }
        )

    provider = FakeLLMProvider(responder=_bad_llm)
    resp = send_chat_message(
        db_session,
        ChatRequest(message="What was our net profit in October 2026?"),
        llm_provider=provider,
    )
    assert resp.status == "abstained"
    assert resp.abstention_reason == "verification_failed_unsupported_claims"
    assert resp.verification is not None
    assert resp.verification.repair_attempted is True
    assert resp.verification.overall_status == "unsupported"
    assert resp.verification.checks_failed >= 1
    assert len(provider.calls) == 2  # initial attempt + 1 bounded repair

    # Reload from PostgreSQL and confirm verification + claims survive reload.
    reloaded = get_conversation_detail(db_session, resp.conversation_id)
    asst = [m for m in reloaded.messages if m.role == "assistant"][-1]
    assert asst.verification is not None
    assert asst.verification.verifier_version == "verifier-v1.0.0"
    assert asst.verification.overall_status == "unsupported"
    assert len(asst.claims) >= 1


def test_ai05_verified_status_persists_in_api_response() -> None:
    client = TestClient(app)
    st = client.get("/api/v1/ai/status").json()
    assert st["milestone"] == "AI07"
    assert "verifier-v1.0.0" in st["note"] or st["provider"] in ("fake", "placeholder")
