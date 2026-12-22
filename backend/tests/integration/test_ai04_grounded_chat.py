"""Integration tests for AI04 grounded answer generation with mocked LLM & live DB."""

from __future__ import annotations

import json
import re
from collections.abc import Generator

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.ai.generator import GROUNDED_PROMPT_VERSION, generate_grounded_answer
from app.ai.providers.base import LLMChatMessage, LLMUnavailableError
from app.ai.providers.fake import FakeLLMProvider
from app.config.settings import get_settings
from app.models.business import Organisation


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


def _extract_ev_ids(msgs: list[LLMChatMessage]) -> list[str]:
    return sorted(set(re.findall(r"ev_[0-9a-f]{12}", msgs[1].content)))


@pytest.mark.parametrize(
    ("question", "expected_snippet"),
    [
        ("What was our net profit in October 2026?", "-49158.01"),
        ("Which products are low in stock?", "BB-PEN-001"),
        ("What is the known inventory value?", "58717.00"),
        ("What demand is forecast for BB-PEN-001?", "statsmodels_ets"),
        ("Why is BB-SPC-021 valuation incomplete?", "BB-SPC-021"),
    ],
)
def test_grounded_generator_passes_exact_evidence_for_core_questions(
    db_session: Session,
    question: str,
    expected_snippet: str,
) -> None:
    def responder(msgs: list[LLMChatMessage]) -> str:
        ev_ids = _extract_ev_ids(msgs)
        assert len(ev_ids) >= 1
        assert expected_snippet in msgs[1].content
        target_note = " for target month 2026-11" if "forecast" in question.lower() else ""
        return json.dumps(
            {
                "status": "answered",
                "answer": f"Grounded reply referencing {expected_snippet}{target_note}.",
                # Include one fake citation ID to verify strict stripping!
                "cited_evidence_ids": [ev_ids[0], "ev_hallucinated"],
                "abstention_reason": None,
            }
        )

    res = generate_grounded_answer(
        session=db_session,
        provider=FakeLLMProvider(responder=responder),
        question=question,
        conversation_history=[],
        conversation_state={},
    )
    assert res.status == "answered"
    assert res.prompt_version == GROUNDED_PROMPT_VERSION
    assert "ev_hallucinated" not in res.cited_evidence_ids
    assert len(res.cited_evidence_ids) == 1
    assert len(res.evidence) >= 1


def test_unavailable_month_forces_abstained(db_session: Session) -> None:
    def responder(msgs: list[LLMChatMessage]) -> str:
        # Even if an LLM mistakenly tried to say "answered", empty evidence MUST force abstained.
        return json.dumps(
            {
                "status": "answered",
                "answer": "Revenue was 0.00.",
                "cited_evidence_ids": _extract_ev_ids(msgs),
                "abstention_reason": None,
            }
        )

    res = generate_grounded_answer(
        session=db_session,
        provider=FakeLLMProvider(responder=responder),
        question="What was revenue in an unavailable month?",
        conversation_history=[],
        conversation_state={},
    )
    assert res.status == "abstained"
    assert res.evidence[0].data_status == "empty"


def test_repair_retry_handles_invalid_json_once(db_session: Session) -> None:
    calls = 0

    def responder(msgs: list[LLMChatMessage]) -> str:
        nonlocal calls
        calls += 1
        if calls == 1:
            return "not valid json at all"
        return json.dumps(
            {
                "status": "answered",
                "answer": "Recovered on repair pass.",
                "cited_evidence_ids": _extract_ev_ids(msgs),
                "abstention_reason": None,
            }
        )

    res = generate_grounded_answer(
        session=db_session,
        provider=FakeLLMProvider(responder=responder),
        question="What is the known inventory value?",
        conversation_history=[],
        conversation_state={},
    )
    assert calls == 2
    assert res.status == "answered"
    assert res.answer == "Recovered on repair pass."


def test_provider_failure_propagates_never_silently_faked(db_session: Session) -> None:
    with pytest.raises(LLMUnavailableError):
        generate_grounded_answer(
            session=db_session,
            provider=FakeLLMProvider(fail_with="Ollama offline"),
            question="What was our net profit in October 2026?",
            conversation_history=[],
            conversation_state={},
        )
