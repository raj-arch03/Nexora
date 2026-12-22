"""Integration tests for AI06 multi-turn conversations, clarifications, and isolation."""

from __future__ import annotations

import json
import re
from collections.abc import Generator

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.ai.providers.base import LLMChatMessage
from app.ai.providers.fake import FakeLLMProvider
from app.ai.service import send_chat_message
from app.config.settings import get_settings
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


def _echo_llm(msgs: list[LLMChatMessage]) -> str:
    ev_ids = sorted(set(re.findall(r"ev_[0-9a-f]{12}", msgs[1].content)))
    return json.dumps(
        {
            "status": "answered",
            "answer": f"Grounded reply citing {', '.join(ev_ids[:2])}.",
            "cited_evidence_ids": ev_ids[:2],
            "abstention_reason": None,
        }
    )


def test_sequence_b_revenue_and_previous_month_comparison(db_session: Session) -> None:
    provider = FakeLLMProvider(responder=_echo_llm)
    t1 = send_chat_message(
        db_session,
        ChatRequest(message="What was revenue in October 2026?"),
        llm_provider=provider,
    )
    assert t1.status == "answered"
    t2 = send_chat_message(
        db_session,
        ChatRequest(
            conversation_id=t1.conversation_id,
            message="Compare it with the previous month.",
        ),
        llm_provider=provider,
    )
    # Must retrieve fresh finance.summary evidence for both Oct 2026 and Sep 2026!
    periods = [
        (ev.period["start"], ev.period["end_exclusive"])
        for ev in t2.evidence
        if ev.period is not None
    ]
    assert ("2026-10-01", "2026-11-01") in periods
    assert ("2026-09-01", "2026-10-01") in periods


def test_sequence_c_d_g_h_i_j_conversations(db_session: Session) -> None:
    provider = FakeLLMProvider(responder=_echo_llm)

    # Sequence C: BB-PEN-001 -> weighted-average cost
    c1 = send_chat_message(
        db_session,
        ChatRequest(message="Show BB-PEN-001 inventory."),
        llm_provider=provider,
    )
    c2 = send_chat_message(
        db_session,
        ChatRequest(
            conversation_id=c1.conversation_id,
            message="What is its weighted-average cost?",
        ),
        llm_provider=provider,
    )
    assert any(ev.facts.get("sku") == "BB-PEN-001" for ev in c2.evidence)

    # Sequence D: 2 SKUs -> ambiguous "its forecast" -> needs_clarification
    d1 = send_chat_message(
        db_session,
        ChatRequest(message="Show BB-PEN-001 and BB-NBK-014."),
        llm_provider=provider,
    )
    d2 = send_chat_message(
        db_session,
        ChatRequest(conversation_id=d1.conversation_id, message="What is its forecast?"),
        llm_provider=provider,
    )
    assert d2.status == "needs_clarification"
    assert "BB-PEN-001" in d2.clarification_options
    assert "BB-NBK-014" in d2.clarification_options

    # Sequence G: New conversation must NOT leak BB-PEN-001 from earlier thread
    g = send_chat_message(
        db_session,
        ChatRequest(message="What is its forecast?"),
        llm_provider=provider,
    )
    assert g.status == "needs_clarification"

    # Sequence H: Forecast next month targets 2026-11 explicitly
    h = send_chat_message(
        db_session,
        ChatRequest(message="Forecast BB-PEN-001 for next month."),
        llm_provider=provider,
    )
    assert h.assistant_message.structured_query is not None
    assert h.assistant_message.structured_query["forecast_target_month"] == "2026-11"

    # Sequence I: BB-NEW-050 -> insufficient_data preserved
    i1 = send_chat_message(
        db_session,
        ChatRequest(message="Show BB-NEW-050."),
        llm_provider=provider,
    )
    i2 = send_chat_message(
        db_session,
        ChatRequest(conversation_id=i1.conversation_id, message="What is its forecast?"),
        llm_provider=provider,
    )
    assert i2.status == "abstained"
    assert any(ev.data_status == "insufficient_data" for ev in i2.evidence)

    # Sequence J: ambiguous demand asks clarification
    j = send_chat_message(
        db_session,
        ChatRequest(
            conversation_id=d1.conversation_id,
            message="Which of those has the highest demand?",
        ),
        llm_provider=provider,
    )
    assert j.status == "needs_clarification"
