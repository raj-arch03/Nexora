"""Unit tests for AI07b: dual-period comparisons, incomplete_skus extraction, fallback."""

from __future__ import annotations

from datetime import date

import pytest

from app.ai.context import resolve_turn_context
from app.ai.coordinator import _extract_skus_from_evidence
from app.ai.evidence import build_evidence

REF_DATE = date(2026, 10, 31)


@pytest.mark.parametrize(
    "question",
    [
        "Compare October 2026 revenue with September 2026.",
        "Compare September and October 2026 net profit.",
        "What is the difference between October and September revenue?",
        "Compare this month with last month.",
    ],
)
def test_explicit_dual_period_comparison_parsing(question: str) -> None:
    resolved = resolve_turn_context(question=question, prior_state={}, ref_date=REF_DATE)
    assert resolved.resolved_period_start == "2026-10-01"
    assert resolved.resolved_period_end == "2026-11-01"
    assert resolved.comparison_period_start == "2026-09-01"
    assert resolved.comparison_period_end == "2026-10-01"


def test_extract_skus_reads_incomplete_skus_and_deduplicates() -> None:
    ev = build_evidence(
        source_module="supplyiq",
        evidence_kind="point_in_time_snapshot",
        source_ref="inventory.valuation",
        as_of=REF_DATE,
        units="INR",
        currency="INR",
        definition_version="inv-defs-v1",
        data_status="incomplete",
        facts={
            "incomplete_skus": ["BB-SPC-021", "bb-spc-021"],
            "items": [{"sku": "BB-PEN-001"}],
        },
    )
    assert _extract_skus_from_evidence([ev]) == ["BB-SPC-021", "BB-PEN-001"]

    empty_ev = build_evidence(
        source_module="supplyiq",
        evidence_kind="point_in_time_snapshot",
        source_ref="inventory.valuation",
        as_of=REF_DATE,
        units="INR",
        currency="INR",
        definition_version="inv-defs-v1",
        data_status="complete",
        facts={"incomplete_skus": []},
    )
    assert _extract_skus_from_evidence([empty_ev]) == []
