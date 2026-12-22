"""Integration tests for AI07b fixes against seeded Bluebird PostgreSQL."""

from __future__ import annotations

from collections.abc import Generator
from datetime import date

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.ai.context import resolve_turn_context
from app.ai.coordinator import plan_and_execute
from app.ai.generator import generate_grounded_answer
from app.ai.providers.base import LLMChatMessage
from app.ai.providers.fake import FakeLLMProvider
from app.config.settings import get_settings
from app.models.business import Organisation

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


def test_single_turn_named_month_compare_produces_derived_comparison(
    db_session: Session,
) -> None:
    q = "Compare October 2026 revenue with September 2026."
    resolved = resolve_turn_context(question=q, prior_state={}, ref_date=REF_DATE)
    res = plan_and_execute(
        session=db_session,
        question=q,
        resolved=resolved,
        prior_state={},
        coordinator_mode="coordinated",
    )
    assert "finance_analyst" in res.components_invoked
    assert len(res.execution_trace["derived_evidence_ids"]) == 1
    cmp_ev = next(e for e in res.evidence if e.definition_version == "fin-defs-v1+cmp-v1")
    assert cmp_ev.facts["revenue_current"] == "42645.00"
    assert cmp_ev.facts["revenue_previous"] is not None
    assert cmp_ev.facts["revenue_difference"] is not None


def test_incomplete_cost_forecast_join_runs_both_analysts(db_session: Session) -> None:
    q = "Which products have forecast demand but incomplete inventory cost data?"
    resolved = resolve_turn_context(question=q, prior_state={}, ref_date=REF_DATE)
    res = plan_and_execute(
        session=db_session,
        question=q,
        resolved=resolved,
        prior_state={},
        coordinator_mode="coordinated",
    )
    assert "inventory_analyst" in res.components_invoked
    assert "forecast_analyst" in res.components_invoked
    assert len(res.execution_trace["derived_evidence_ids"]) == 1
    join_ev = next(e for e in res.evidence if e.definition_version == "ai07-join-v1")
    skus = [r["sku"] for r in join_ev.facts["rows"]]
    assert "BB-SPC-021" in skus
    spc_row = next(r for r in join_ev.facts["rows"] if r["sku"] == "BB-SPC-021")
    assert spc_row["avg_cost"] is None


def test_invalid_llm_json_uses_deterministic_fallback_template(db_session: Session) -> None:
    def _garbage(_msgs: list[LLMChatMessage]) -> str:
        return "not valid json at all {{{"

    res = generate_grounded_answer(
        session=db_session,
        provider=FakeLLMProvider(responder=_garbage),
        question="Compare October 2026 revenue with September 2026.",
        conversation_history=[],
        conversation_state={},
        coordinator_mode="coordinated",
    )
    assert res.status == "answered"
    assert "[Deterministic fallback from verified evidence]" in res.answer
    assert "42645.00" in res.answer
    assert res.execution_trace is not None
    assert res.execution_trace["initial_json_failed"] is True
    assert res.execution_trace["json_repair_attempted"] is True
    assert res.execution_trace["json_repair_succeeded"] is False
    assert res.execution_trace["fallback_used"] is True
    assert res.execution_trace["response_mode"] == "deterministic_fallback"
