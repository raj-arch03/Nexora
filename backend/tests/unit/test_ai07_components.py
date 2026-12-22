"""Unit tests for AI07 specialized analyst components & deterministic derived evidence."""

from __future__ import annotations

from datetime import date

from app.ai.components import (
    build_period_comparison_evidence,
    build_sku_forecast_join_evidence,
)
from app.ai.coordinator import mode_to_eval_label
from app.ai.evidence import EvidencePeriod, build_evidence


def test_deterministic_period_comparison_calculations() -> None:
    cur = build_evidence(
        source_module="profitpilot",
        evidence_kind="period_metric",
        source_ref="finance.summary",
        period=EvidencePeriod(start=date(2026, 10, 1), end_exclusive=date(2026, 11, 1)),
        as_of=date(2026, 10, 31),
        units="currency",
        currency="INR",
        definition_version="fin-defs-v1",
        data_status="complete",
        facts={
            "revenue": "42645.00",
            "operating_expenses": "61150.00",
            "net_profit_pre_tax": "-49158.01",
        },
    )
    prev = build_evidence(
        source_module="profitpilot",
        evidence_kind="period_metric",
        source_ref="finance.summary",
        period=EvidencePeriod(start=date(2026, 9, 1), end_exclusive=date(2026, 10, 1)),
        as_of=date(2026, 10, 31),
        units="currency",
        currency="INR",
        definition_version="fin-defs-v1",
        data_status="complete",
        facts={
            "revenue": "50000.00",
            "operating_expenses": "0.00",
            "net_profit_pre_tax": "-20000.00",
        },
    )
    cmp_ev = build_period_comparison_evidence(current_ev=cur, previous_ev=prev)
    assert cmp_ev.definition_version == "fin-defs-v1+cmp-v1"
    assert cmp_ev.facts["revenue_difference"] == "-7355.00"
    assert cmp_ev.facts["revenue_percent_change"] == "-14.71"
    # Zero previous operating expenses -> percent_change must be None (no division by zero).
    assert cmp_ev.facts["comparisons"]["operating_expenses"]["percent_change"] is None
    assert cmp_ev.facts["source_evidence_ids"] == [cur.evidence_id, prev.evidence_id]


def test_deterministic_period_comparison_handles_missing_and_currency_mismatch() -> None:
    cur = build_evidence(
        source_module="profitpilot",
        evidence_kind="period_metric",
        source_ref="finance.summary",
        period=EvidencePeriod(start=date(2026, 10, 1), end_exclusive=date(2026, 11, 1)),
        as_of=date(2026, 10, 31),
        units="currency",
        currency="INR",
        definition_version="fin-defs-v1",
        data_status="incomplete",
        facts={"revenue": None, "operating_expenses": "10.00", "net_profit_pre_tax": None},
    )
    prev = build_evidence(
        source_module="profitpilot",
        evidence_kind="period_metric",
        source_ref="finance.summary",
        period=EvidencePeriod(start=date(2026, 9, 1), end_exclusive=date(2026, 10, 1)),
        as_of=date(2026, 10, 31),
        units="currency",
        currency="INR",
        definition_version="fin-defs-v1",
        data_status="complete",
        facts={"revenue": "100.00", "operating_expenses": "10.00", "net_profit_pre_tax": "5.00"},
    )
    res = build_period_comparison_evidence(current_ev=cur, previous_ev=prev)
    assert res.data_status == "incomplete"
    assert res.facts["comparisons"]["revenue"]["absolute_difference"] is None


def test_sku_forecast_join_picks_highest_and_preserves_insufficient_and_null_cost() -> None:
    inv_ev = build_evidence(
        source_module="supplyiq",
        evidence_kind="point_in_time_snapshot",
        source_ref="inventory.low_stock",
        as_of=date(2026, 10, 31),
        units="units",
        currency="INR",
        definition_version="inv-defs-v1",
        data_status="incomplete",
        facts={
            "items": [
                {"sku": "BB-PEN-001", "on_hand": "42.000", "avg_cost": "77.8571"},
                {"sku": "BB-NBK-014", "on_hand": "44.000", "avg_cost": "42.0000"},
                {"sku": "BB-NEW-050", "on_hand": "20.000", "avg_cost": None},
            ]
        },
    )
    fc_pen = build_evidence(
        source_module="pulse",
        evidence_kind="forecast_estimate",
        source_ref="fc:pen",
        as_of=date(2026, 10, 31),
        units="units",
        currency=None,
        definition_version="pulse-v1",
        data_status="ok",
        facts={
            "sku": "BB-PEN-001",
            "models": [
                {
                    "method": "statsmodels_ets",
                    "status": "ok",
                    "points": [{"period": "2026-11", "point": "139.612"}],
                }
            ],
        },
    )
    fc_nbk = build_evidence(
        source_module="pulse",
        evidence_kind="forecast_estimate",
        source_ref="fc:nbk",
        as_of=date(2026, 10, 31),
        units="units",
        currency=None,
        definition_version="pulse-v1",
        data_status="ok",
        facts={
            "sku": "BB-NBK-014",
            "models": [
                {
                    "method": "statsmodels_ets",
                    "status": "ok",
                    "points": [{"period": "2026-11", "point": "150.159"}],
                }
            ],
        },
    )
    fc_new = build_evidence(
        source_module="pulse",
        evidence_kind="forecast_estimate",
        source_ref="fc:new",
        as_of=date(2026, 10, 31),
        units="units",
        currency=None,
        definition_version="pulse-v1",
        data_status="insufficient_data",
        facts={"sku": "BB-NEW-050", "models": []},
    )
    join = build_sku_forecast_join_evidence(
        inventory_evs=[inv_ev],
        forecast_evs=[fc_pen, fc_nbk, fc_new],
        target_month="2026-11",
        join_label="test_join",
    )
    assert join.data_status == "incomplete"
    assert join.facts["highest_forecast_sku"] == "BB-NBK-014"
    assert join.facts["highest_forecast_units"] == "150.159"
    new_row = next(r for r in join.facts["rows"] if r["sku"] == "BB-NEW-050")
    assert new_row["avg_cost"] is None
    assert new_row["forecast_status"] == "insufficient_data"


def test_mode_to_eval_label() -> None:
    assert mode_to_eval_label("basic_retrieval") == "E1_BASIC"
    assert mode_to_eval_label("context_aware") == "E2_CONTEXT"
    assert mode_to_eval_label("coordinated") == "E3_COORDINATED"
