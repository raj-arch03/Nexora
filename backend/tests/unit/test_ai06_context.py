"""Unit tests for AI06 context resolution, forecast target dates, and AI05 label semantics."""

from __future__ import annotations

from datetime import date

from app.ai.context import resolve_turn_context, select_recent_history
from app.ai.evidence import build_evidence
from app.ai.verifier import verify_answer

REF_DATE = date(2026, 10, 31)


def test_forecast_next_month_resolves_to_november_2026_not_april_2027() -> None:
    turn = resolve_turn_context(
        question="Forecast BB-PEN-001 for next month.",
        prior_state={},
        ref_date=REF_DATE,
    )
    assert turn.intent == "forecast"
    assert turn.forecast_target_month == "2026-11"
    assert turn.forecast_scope == "single_month"
    assert turn.resolved_skus == ["BB-PEN-001"]

    ev = build_evidence(
        source_module="pulse",
        evidence_kind="forecast_estimate",
        source_ref="forecast:test:BB-PEN-001",
        as_of=REF_DATE,
        units="units",
        currency=None,
        definition_version="pulse-v1",
        data_status="ok",
        facts={
            "sku": "BB-PEN-001",
            "models": [
                {
                    "method": "statsmodels_ets",
                    "points": [
                        {"period": "2026-11", "point": "140.000"},
                        {"period": "2027-04", "point": "139.909"},
                    ],
                }
            ],
        },
    )
    # Wrong month (2027-04) MUST be rejected when 2026-11 was requested.
    r_wrong = verify_answer(
        answer=f"Forecast for BB-PEN-001 in 2027-04 is 139.909 units [{ev.evidence_id}].",
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id],
        expected_forecast_target_month="2026-11",
    )
    assert r_wrong.overall_status == "unsupported"
    assert any("forecast_target_month_mismatch" in x for x in r_wrong.rejected_claims)

    # Matching month (2026-11) passes.
    r_ok = verify_answer(
        answer=f"Forecast for BB-PEN-001 in 2026-11 is 140.000 units [{ev.evidence_id}].",
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id],
        expected_forecast_target_month="2026-11",
    )
    assert r_ok.overall_status == "verified"


def test_zero_checks_run_is_not_labeled_verified() -> None:
    ev = build_evidence(
        source_module="supplyiq",
        evidence_kind="point_in_time_snapshot",
        source_ref="product:BB-SPC-021",
        as_of=REF_DATE,
        units="units",
        currency="INR",
        definition_version="inv-defs-v1",
        data_status="incomplete",
        facts={"sku": "BB-SPC-021", "avg_cost": None, "inventory_value": None},
    )
    report = verify_answer(
        answer=(
            "The valuation of BB-SPC-021 is incomplete because unit cost is absent "
            f"[{ev.evidence_id}]."
        ),
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id],
    )
    assert report.checks_run == 0
    assert report.overall_status == "not_verifiable"


def test_singular_ordinal_plural_and_ambiguous_entity_resolution() -> None:
    two_skus_state = {
        "context_v1": {
            "last_intent": "inventory",
            "selected_skus": ["BB-PEN-001", "BB-NBK-014"],
            "previous_result_order": ["BB-PEN-001", "BB-NBK-014"],
        }
    }
    # Sequence D: ambiguous singular pronoun with 2 SKUs
    d = resolve_turn_context(
        question="What is its forecast?",
        prior_state=two_skus_state,
        ref_date=REF_DATE,
    )
    assert d.needs_clarification is True
    assert d.clarification_options == ["BB-PEN-001", "BB-NBK-014"]

    # Ordinal resolution ("second item")
    o = resolve_turn_context(
        question="Show the second item inventory.",
        prior_state=two_skus_state,
        ref_date=REF_DATE,
    )
    assert o.needs_clarification is False
    assert o.resolved_skus == ["BB-NBK-014"]

    # Plural resolution ("those products")
    p = resolve_turn_context(
        question="Which of those products has the highest forecast demand next month?",
        prior_state=two_skus_state,
        ref_date=REF_DATE,
    )
    assert p.needs_clarification is False
    assert p.resolved_skus == ["BB-PEN-001", "BB-NBK-014"]
    assert p.forecast_target_month == "2026-11"


def test_sequence_j_ambiguous_demand_asks_clarification() -> None:
    turn = resolve_turn_context(
        question="Which of those has the highest demand?",
        prior_state={"context_v1": {"selected_skus": ["BB-PEN-001", "BB-NBK-014"]}},
        ref_date=REF_DATE,
    )
    assert turn.needs_clarification is True
    assert len(turn.clarification_options) == 2


def test_period_comparison_topic_switch_and_baseline_mode() -> None:
    oct_state = {
        "context_v1": {
            "last_intent": "finance",
            "selected_period_start": "2026-10-01",
            "selected_period_end": "2026-11-01",
        }
    }
    cmp_turn = resolve_turn_context(
        question="Compare it with the previous month.",
        prior_state=oct_state,
        ref_date=REF_DATE,
    )
    assert cmp_turn.resolved_period_start == "2026-10-01"
    assert cmp_turn.resolved_period_end == "2026-11-01"
    assert cmp_turn.comparison_period_start == "2026-09-01"
    assert cmp_turn.comparison_period_end == "2026-10-01"

    # Topic switch finance -> inventory clears finance period
    sw = resolve_turn_context(
        question="Show inventory valuation.",
        prior_state=oct_state,
        ref_date=REF_DATE,
    )
    assert sw.intent == "inventory"
    assert sw.topic_switched is True
    assert sw.resolved_period_start is None

    # Context-disabled baseline ignores prior SKUs
    base = resolve_turn_context(
        question="What is its forecast?",
        prior_state={"context_v1": {"selected_skus": ["BB-PEN-001"]}},
        ref_date=REF_DATE,
        context_enabled=False,
    )
    assert base.context_mode == "basic_retrieval_no_context"
    assert base.needs_clarification is True


def test_history_selection_is_bounded() -> None:
    long_hist = [
        ("user" if i % 2 == 0 else "assistant", f"msg {i} " + "x" * 600) for i in range(12)
    ]
    selected = select_recent_history(long_hist, max_messages=4, max_chars_per_message=400)
    assert len(selected) == 4
    assert all(len(m["content"]) <= 400 for m in selected)
