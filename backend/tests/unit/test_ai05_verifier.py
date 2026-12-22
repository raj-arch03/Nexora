"""Unit tests for AI05 deterministic evidence-preserving answer verifier."""

from __future__ import annotations

from datetime import date

from app.ai.evidence import EvidenceItem, EvidencePeriod, build_evidence
from app.ai.verifier import VERIFIER_VERSION, verify_answer


def _oct_finance_ev() -> EvidenceItem:
    return build_evidence(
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
            "cogs": "30653.01",
            "gross_profit": "11991.99",
            "operating_expenses": "61150.00",
            "net_profit_pre_tax": "-49158.01",
            "gross_margin_pct": "28.1",
        },
    )


def _pen_inventory_ev() -> EvidenceItem:
    return build_evidence(
        source_module="supplyiq",
        evidence_kind="point_in_time_snapshot",
        source_ref="product:BB-PEN-001",
        as_of=date(2026, 10, 31),
        units="units",
        currency="INR",
        definition_version="inv-defs-v1",
        data_status="complete",
        facts={
            "sku": "BB-PEN-001",
            "on_hand": "42.000",
            "avg_cost": "77.8571",
            "inventory_value": "3270.00",
            "stock_status": "low_stock",
        },
    )


def _missing_cost_ev() -> EvidenceItem:
    return build_evidence(
        source_module="supplyiq",
        evidence_kind="point_in_time_snapshot",
        source_ref="product:BB-SPC-021",
        as_of=date(2026, 10, 31),
        units="units",
        currency="INR",
        definition_version="inv-defs-v1",
        data_status="incomplete",
        facts={
            "sku": "BB-SPC-021",
            "on_hand": "10.000",
            "avg_cost": None,
            "inventory_value": None,
            "complete_valuation": None,
            "known_valuation": "58717.00",
        },
    )


def _forecast_ok_ev() -> EvidenceItem:
    return build_evidence(
        source_module="pulse",
        evidence_kind="forecast_estimate",
        source_ref="forecast:demand:BB-PEN-001",
        as_of=date(2026, 10, 31),
        units="units",
        currency=None,
        definition_version="pulse-v1",
        data_status="ok",
        facts={
            "sku": "BB-PEN-001",
            "selected_model": "ETS",
            "horizon_months": 6,
            "points": [
                {
                    "target_month": "2026-11",
                    "predicted_value": "55.400",
                    "lower_80": "40.100",
                    "upper_80": "70.700",
                }
            ],
        },
    )


def _forecast_insufficient_ev() -> EvidenceItem:
    return build_evidence(
        source_module="pulse",
        evidence_kind="forecast_estimate",
        source_ref="forecast:demand:BB-NEW-050",
        as_of=date(2026, 10, 31),
        units="units",
        currency=None,
        definition_version="pulse-v1",
        data_status="insufficient_data",
        facts={"sku": "BB-NEW-050", "data_status": "insufficient_data"},
    )


def _doc_ev() -> EvidenceItem:
    return build_evidence(
        source_module="documents",
        evidence_kind="document_passage",
        source_ref="DOC-FIN-002#p1-c0",
        units="document_passage",
        currency=None,
        definition_version="bluebird-docs-v1.0.0",
        data_status="ok",
        facts={
            "doc_code": "DOC-FIN-002",
            "title": "Bluebird Stationers Supplier Payment Terms Policy",
            "version": "1.0",
            "page_number": 1,
            "locator": "Page 1, chunk 1",
            "passage": (
                "SUP-01 PaperWorld (Kolkata): Net 30 days from invoice date; "
                "SUP-02 InkCraft India (Pune): Net 15 days from invoice date."
            ),
        },
    )


# --- A. Financial facts ---


def test_financial_correct_net_profit_verified() -> None:
    ev = _oct_finance_ev()
    report = verify_answer(
        answer=f"Net profit in October 2026 was INR -49,158.01 [{ev.evidence_id}].",
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id],
    )
    assert report.verifier_version == VERIFIER_VERSION
    assert report.overall_status == "verified"
    assert report.checks_failed == 0
    assert report.claims[0].category == "financial_fact"


def test_financial_incorrect_amount_rejected() -> None:
    ev = _oct_finance_ev()
    report = verify_answer(
        answer=f"Net profit in October 2026 was INR 72,417.79 [{ev.evidence_id}].",
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id],
    )
    assert report.overall_status == "partially_supported" or report.overall_status == "unsupported"
    assert report.checks_failed >= 1
    assert any("unverified_amount" in r for r in report.rejected_claims)


def test_financial_incorrect_month_rejected() -> None:
    ev = _oct_finance_ev()
    report = verify_answer(
        answer=f"Net profit in September 2026 was INR -49,158.01 [{ev.evidence_id}].",
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id],
    )
    assert report.checks_failed >= 1
    assert any("period_or_month_mismatch" in r for r in report.rejected_claims)


def test_financial_incorrect_currency_rejected() -> None:
    ev = _oct_finance_ev()
    report = verify_answer(
        answer=f"Net profit in October 2026 was USD 42,645.00 [{ev.evidence_id}].",
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id],
    )
    assert report.checks_failed >= 1
    assert any("unexpected_currency" in r for r in report.rejected_claims)


# --- B. Inventory ---


def test_inventory_correct_quantity_and_valuation_verified() -> None:
    ev = _pen_inventory_ev()
    report = verify_answer(
        answer=(
            f"BB-PEN-001 has 42.000 units on hand valued at INR 3,270.00 "
            f"[{ev.evidence_id}]."
        ),
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id],
    )
    assert report.overall_status == "verified"
    assert report.checks_failed == 0

    ev_mc = _missing_cost_ev()
    r_uncomma = verify_answer(
        answer=f"The known inventory value is ₹58717.00 [{ev_mc.evidence_id}].",
        status="answered",
        evidence=[ev_mc],
        cited_evidence_ids=[ev_mc.evidence_id],
    )
    assert r_uncomma.overall_status == "verified"
    assert r_uncomma.checks_failed == 0


def test_inventory_missing_cost_cannot_be_zero() -> None:
    ev = _missing_cost_ev()
    report = verify_answer(
        answer=f"BB-SPC-021 avg cost is ₹0 [{ev.evidence_id}].",
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id],
    )
    assert report.checks_failed >= 1
    assert any("missing_value_treated_as_zero" in r for r in report.rejected_claims)


# --- C. Forecast ---


def test_forecast_correct_target_month_verified() -> None:
    ev = _forecast_ok_ev()
    report = verify_answer(
        answer=(
            f"The ETS forecast for BB-PEN-001 in 2026-11 is 55.400 units "
            f"(80% interval 40.100 to 70.700) [{ev.evidence_id}]."
        ),
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id],
    )
    assert report.overall_status == "verified"
    assert report.checks_failed == 0


def test_forecast_missing_or_wrong_target_month_rejected() -> None:
    ev = _forecast_ok_ev()
    r_missing = verify_answer(
        answer=f"The ETS forecast for BB-PEN-001 is 55.400 units [{ev.evidence_id}].",
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id],
    )
    assert r_missing.checks_failed >= 1
    assert any("forecast_missing_target_month" in r for r in r_missing.rejected_claims)

    r_wrong = verify_answer(
        answer=f"The ETS forecast for BB-PEN-001 in 2028-01 is 55.400 units [{ev.evidence_id}].",
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id],
    )
    assert r_wrong.checks_failed >= 1
    assert any("period_or_month_mismatch" in r for r in r_wrong.rejected_claims)


def test_forecast_insufficient_data_rejects_invented_prediction() -> None:
    ev = _forecast_insufficient_ev()
    report = verify_answer(
        answer=f"BB-NEW-050 demand forecast is 120 units [{ev.evidence_id}].",
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id],
    )
    assert report.checks_failed >= 1
    assert any("insufficient_data" in r for r in report.rejected_claims)


# --- D. Document evidence ---


def test_document_valid_quote_and_version_verified() -> None:
    ev = _doc_ev()
    report = verify_answer(
        answer=(
            'Under DOC-FIN-002 v1.0, "SUP-01 PaperWorld (Kolkata): Net 30 days from invoice date" '
            f"[{ev.evidence_id}]."
        ),
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id],
    )
    assert report.overall_status == "verified"
    assert report.checks_failed == 0
    assert any("paraphrasing" in w.lower() for w in report.warnings)


def test_document_unknown_citation_wrong_version_and_fake_quote_rejected() -> None:
    ev = _doc_ev()
    report = verify_answer(
        answer=(
            'Under DOC-FIN-002 v9.9, "SUP-01 offers Net 90 days forever" '
            "[ev_000000000000]."
        ),
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id, "ev_000000000000"],
    )
    assert report.checks_failed >= 2
    assert any("unknown_citation_id" in r for r in report.rejected_claims)
    assert any("document_version_mismatch" in r for r in report.rejected_claims)
    assert any("unsupported_quotation" in r for r in report.rejected_claims)


# --- E. General ---


def test_no_evidence_and_partial_evidence_and_abstention() -> None:
    r_none = verify_answer(
        answer="Revenue was INR 500.00.",
        status="answered",
        evidence=[],
        cited_evidence_ids=[],
    )
    assert r_none.overall_status == "unsupported"
    assert r_none.answer_status == "abstained"

    ev = _oct_finance_ev()
    r_bad_amt = verify_answer(
        answer=(
            f"Revenue in October 2026 was INR 42,645.00 [{ev.evidence_id}]. "
            f"Net profit in October 2026 was INR 999,999.00 [{ev.evidence_id}]."
        ),
        status="answered",
        evidence=[ev],
        cited_evidence_ids=[ev.evidence_id],
    )
    assert r_bad_amt.overall_status == "unsupported"
    assert r_bad_amt.answer_status == "abstained"

    doc = _doc_ev()
    r_partial = verify_answer(
        answer=f"Supplier payment policy allows standard credit terms [{doc.evidence_id}].",
        status="answered",
        evidence=[doc],
        cited_evidence_ids=[doc.evidence_id],
    )
    assert r_partial.overall_status == "partially_supported"
    assert r_partial.answer_status == "partial"

    r_abstain = verify_answer(
        answer="Insufficient evidence to answer.",
        status="abstained",
        evidence=[ev],
        cited_evidence_ids=[],
    )
    assert r_abstain.overall_status == "abstained"
