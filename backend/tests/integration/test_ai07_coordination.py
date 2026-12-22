"""Integration tests for AI07 coordinated multi-component retrieval & comparison fix."""

from __future__ import annotations

import json
import re
from collections.abc import Generator
from datetime import date

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.ai.context import resolve_turn_context
from app.ai.coordinator import plan_and_execute
from app.ai.providers.base import LLMChatMessage
from app.ai.providers.fake import FakeLLMProvider
from app.ai.service import send_chat_message
from app.config.settings import get_settings
from app.models.business import Organisation
from app.schemas.ai import ChatRequest

REF_DATE = date(2026, 10, 31)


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


def test_scenario_a_low_stock_forecast_join(db_session: Session) -> None:
    q = "Which low-stock products have the highest forecast demand next month?"
    resolved = resolve_turn_context(question=q, prior_state={}, ref_date=REF_DATE)
    res = plan_and_execute(
        session=db_session,
        question=q,
        resolved=resolved,
        prior_state={},
        coordinator_mode="coordinated",
    )
    assert res.execution_trace["mode_label"] == "E3_COORDINATED"
    assert "inventory_analyst" in res.components_invoked
    assert "forecast_analyst" in res.components_invoked
    assert len(res.execution_trace["derived_evidence_ids"]) == 1
    join_ev = next(e for e in res.evidence if e.definition_version == "ai07-join-v1")
    assert join_ev.facts["target_month"] == "2026-11"
    assert join_ev.facts["highest_forecast_sku"] == "BB-NBK-014"


def test_scenario_c_ai06_revenue_comparison_now_deterministic(db_session: Session) -> None:
    def _echo_llm(msgs: list[LLMChatMessage]) -> str:
        ev_ids = sorted(set(re.findall(r"ev_[0-9a-f]{12}", msgs[1].content)))
        return json.dumps(
            {
                "status": "answered",
                "answer": f"Deterministic comparison ready [{ev_ids[0]}].",
                "cited_evidence_ids": ev_ids[:2],
                "abstention_reason": None,
            }
        )

    provider = FakeLLMProvider(responder=_echo_llm)
    t1 = send_chat_message(
        db_session,
        ChatRequest(message="What was revenue in October 2026?"),
        llm_provider=provider,
    )
    t2 = send_chat_message(
        db_session,
        ChatRequest(
            conversation_id=t1.conversation_id,
            message="Compare it with the previous month.",
        ),
        llm_provider=provider,
    )
    assert t2.assistant_message.execution_trace is not None
    assert len(t2.assistant_message.execution_trace["derived_evidence_ids"]) == 1
    cmp_ev = next(
        e for e in t2.evidence if e.definition_version == "fin-defs-v1+cmp-v1"
    )
    assert cmp_ev.facts["calculation_method"] == "deterministic_decimal_diff"
    assert cmp_ev.facts["revenue_current"] == "42645.00"
    assert cmp_ev.facts["revenue_previous"] is not None
    assert cmp_ev.facts["revenue_difference"] is not None


def test_scenario_d_low_stock_purchasing_policy_and_partial_unknown_sku(
    db_session: Session,
) -> None:
    q = "Which low-stock products are covered by the purchasing approval policy?"
    resolved = resolve_turn_context(question=q, prior_state={}, ref_date=REF_DATE)
    res = plan_and_execute(
        session=db_session,
        question=q,
        resolved=resolved,
        prior_state={},
        coordinator_mode="coordinated",
    )
    assert "inventory_analyst" in res.components_invoked
    assert "document_analyst" in res.components_invoked

    # Partial failure: unknown SKU does not crash coordinator
    q_bad = "Show BB-ZZZ-999 inventory."
    res_bad = plan_and_execute(
        session=db_session,
        question=q_bad,
        resolved=resolve_turn_context(question=q_bad, prior_state={}, ref_date=REF_DATE),
        prior_state={},
        coordinator_mode="coordinated",
    )
    assert len(res_bad.partial_warnings) >= 1
    assert "BB-ZZZ-999" in res_bad.structured_query["missing_skus"]


def test_baseline_e1_mode_disables_context_and_joins(db_session: Session) -> None:
    q = "Which low-stock products have the highest forecast demand next month?"
    resolved = resolve_turn_context(
        question=q, prior_state={}, ref_date=REF_DATE, context_enabled=False
    )
    res = plan_and_execute(
        session=db_session,
        question=q,
        resolved=resolved,
        prior_state={},
        coordinator_mode="basic_retrieval",
    )
    assert res.execution_trace["mode_label"] == "E1_BASIC"
    assert res.execution_trace["derived_evidence_ids"] == []
