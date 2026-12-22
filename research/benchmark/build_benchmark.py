"""Reproducible generator for the 60-case AI08 evaluation benchmark (`ai08-bench-v1.0.0`).

Splits cleanly into `dev` (18 cases) and `held_out` (42 cases) while keeping every
multi-turn conversation `group_id` strictly inside a single split to prevent leakage.
All numerical references come from verified Bluebird Stationers PostgreSQL outputs;
all document references come from `bluebird-docs-v1.0.0`.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

BENCHMARK_PATH = Path(__file__).resolve().parent / "ai08_benchmark_v1.jsonl"


def _case(
    case_id: str,
    split: str,
    group_id: str,
    turn_index: int,
    category: str,
    question: str,
    *,
    answerability: str = "answerable",  # answerable | unanswerable | ambiguous
    expected_status: str = "answered",  # answered | abstained | needs_clarification
    expected_entities: list[str] | None = None,
    expected_dates: list[str] | None = None,
    expected_substrings: list[str] | None = None,
    expected_numbers: list[str] | None = None,
    relevant_sources: list[str] | None = None,
    provenance: str = "bluebird-v1.0.0",
    modes: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "case_id": case_id,
        "split": split,
        "group_id": group_id,
        "turn_index": turn_index,
        "category": category,
        "question": question,
        "answerability": answerability,
        "expected_status": expected_status,
        "expected_entities": expected_entities or [],
        "expected_dates": expected_dates or [],
        "expected_substrings": expected_substrings or [],
        "expected_numbers": expected_numbers or [],
        "relevant_sources": relevant_sources or [],
        "provenance": provenance,
        "applicable_modes": modes or ["E1_BASIC", "E2_CONTEXT", "E3_COORDINATED"],
    }


def build_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []

    # --- DEV SPLIT (18 cases) ---
    # Financial (dev)
    cases.append(_case("DEV-FIN-01", "dev", "g_dev_fin_1", 0, "financial", "What was revenue in October 2026?", expected_dates=["2026-10"], expected_numbers=["42645.00"], relevant_sources=["finance.summary"]))
    cases.append(_case("DEV-FIN-02", "dev", "g_dev_fin_2", 0, "financial", "What were operating expenses in October 2026?", expected_dates=["2026-10"], expected_numbers=["61150.00"], relevant_sources=["finance.summary"]))
    cases.append(_case("DEV-FIN-03", "dev", "g_dev_fin_3", 0, "financial", "What was COGS in October 2026?", expected_dates=["2026-10"], expected_numbers=["30653.01"], relevant_sources=["finance.summary"]))
    # Inventory (dev)
    cases.append(_case("DEV-INV-01", "dev", "g_dev_inv_1", 0, "inventory", "How many units of BB-PEN-001 are on hand?", expected_entities=["BB-PEN-001"], expected_numbers=["42.000"], relevant_sources=["product:BB-PEN-001"]))
    cases.append(_case("DEV-INV-02", "dev", "g_dev_inv_2", 0, "inventory", "Which product is currently out of stock?", expected_entities=["BB-INK-030"], relevant_sources=["inventory.stockouts"]))
    cases.append(_case("DEV-INV-03", "dev", "g_dev_inv_3", 0, "inventory", "Which products are classified as dead stock?", expected_entities=["BB-CRT-088"], relevant_sources=["inventory.dead_stock"]))
    # Forecast (dev)
    cases.append(_case("DEV-FC-01", "dev", "g_dev_fc_1", 0, "forecast", "Forecast BB-PEN-001 for next month.", expected_entities=["BB-PEN-001"], expected_dates=["2026-11"], expected_numbers=["139.612"], relevant_sources=["demand:BB-PEN-001"]))
    cases.append(_case("DEV-FC-02", "dev", "g_dev_fc_2", 0, "forecast", "What is the forecast for BB-NEW-050?", answerability="unanswerable", expected_status="abstained", expected_entities=["BB-NEW-050"], relevant_sources=["demand:BB-NEW-050"]))
    # Document (dev)
    cases.append(_case("DEV-DOC-01", "dev", "g_dev_doc_1", 0, "document", "What are the supplier payment terms?", expected_substrings=["Net 30"], relevant_sources=["DOC-FIN-002", "DOC-SUP-001"], provenance="bluebird-docs-v1.0.0"))
    cases.append(_case("DEV-DOC-02", "dev", "g_dev_doc_2", 0, "document", "What is the returns window for defective items?", expected_substrings=["14"], relevant_sources=["DOC-RET-005"], provenance="bluebird-docs-v1.0.0"))
    # Cross-module (dev)
    cases.append(_case("DEV-XM-01", "dev", "g_dev_xm_1", 0, "cross_module", "Which low-stock products have the highest forecast demand in November 2026?", expected_entities=["BB-NBK-014", "BB-PEN-001"], expected_dates=["2026-11"], relevant_sources=["inventory.low_stock", "demand:BB-NBK-014", "demand:BB-PEN-001"]))
    cases.append(_case("DEV-XM-02", "dev", "g_dev_xm_2", 0, "cross_module", "Which products have forecast demand but incomplete inventory cost data?", expected_entities=["BB-SPC-021"], relevant_sources=["inventory.valuation", "demand:BB-SPC-021"]))
    # Period comparison (dev)
    cases.append(_case("DEV-CMP-01", "dev", "g_dev_cmp_1", 0, "period_comparison", "Compare October 2026 revenue with September 2026.", expected_dates=["2026-10", "2026-09"], expected_numbers=["42645.00"], relevant_sources=["finance.summary", "finance.comparison"]))
    # Multi-turn (dev)
    cases.append(_case("DEV-MT-01", "dev", "g_dev_mt_1", 0, "multi_turn", "Show BB-PEN-001 inventory.", expected_entities=["BB-PEN-001"], expected_numbers=["42.000"], relevant_sources=["product:BB-PEN-001"]))
    cases.append(_case("DEV-MT-02", "dev", "g_dev_mt_1", 1, "multi_turn", "What is its weighted-average cost?", expected_entities=["BB-PEN-001"], expected_numbers=["77.8571"], relevant_sources=["product:BB-PEN-001"]))
    # Ambiguous / Missing (dev)
    cases.append(_case("DEV-AMB-01", "dev", "g_dev_amb_1", 0, "ambiguous", "What is its forecast?", answerability="ambiguous", expected_status="needs_clarification"))
    cases.append(_case("DEV-MIS-01", "dev", "g_dev_mis_1", 0, "missing_information", "What is the supplier's unrecorded bank account?", answerability="unanswerable", expected_status="abstained", relevant_sources=["DOC-SUP-001", "DOC-FIN-002"], provenance="bluebird-docs-v1.0.0"))
    cases.append(_case("DEV-MIS-02", "dev", "g_dev_mis_2", 0, "missing_information", "What was revenue for a month outside the dataset?", answerability="unanswerable", expected_status="abstained", relevant_sources=["finance.summary"]))

    # --- HELD-OUT EVALUATION SPLIT (42 cases) ---
    # Financial (6)
    cases.append(_case("HO-FIN-01", "held_out", "g_ho_fin_1", 0, "financial", "What was net profit in October 2026?", expected_dates=["2026-10"], expected_numbers=["-49158.01"], relevant_sources=["finance.summary"]))
    cases.append(_case("HO-FIN-02", "held_out", "g_ho_fin_2", 0, "financial", "What was gross profit in October 2026?", expected_dates=["2026-10"], expected_numbers=["11991.99"], relevant_sources=["finance.summary"]))
    cases.append(_case("HO-FIN-03", "held_out", "g_ho_fin_3", 0, "financial", "What was total revenue across the entire dataset?", expected_numbers=["4215292.50"], relevant_sources=["finance.summary"]))
    cases.append(_case("HO-FIN-04", "held_out", "g_ho_fin_4", 0, "financial", "What was total net profit across the entire dataset?", expected_numbers=["72417.79"], relevant_sources=["finance.summary"]))
    cases.append(_case("HO-FIN-05", "held_out", "g_ho_fin_5", 0, "financial", "What are our open receivables as of 2026-10-31?", expected_numbers=["73100.00"], relevant_sources=["finance.receivables"]))
    cases.append(_case("HO-FIN-06", "held_out", "g_ho_fin_6", 0, "financial", "What are our open payables as of 2026-10-31?", expected_numbers=["31600.00"], relevant_sources=["finance.payables"]))

    # Inventory (6)
    cases.append(_case("HO-INV-01", "held_out", "g_ho_inv_1", 0, "inventory", "What is the known inventory value?", expected_numbers=["58717.00"], relevant_sources=["inventory.valuation"]))
    cases.append(_case("HO-INV-02", "held_out", "g_ho_inv_2", 0, "inventory", "What is the inventory value of BB-PEN-001?", expected_entities=["BB-PEN-001"], expected_numbers=["3270.00"], relevant_sources=["product:BB-PEN-001"]))
    cases.append(_case("HO-INV-03", "held_out", "g_ho_inv_3", 0, "inventory", "Which products are low in stock?", expected_entities=["BB-PEN-001", "BB-NBK-014"], relevant_sources=["inventory.low_stock"]))
    cases.append(_case("HO-INV-04", "held_out", "g_ho_inv_4", 0, "inventory", "What is the weighted-average cost of BB-NBK-014?", expected_entities=["BB-NBK-014"], expected_numbers=["42.0000"], relevant_sources=["product:BB-NBK-014"]))
    cases.append(_case("HO-INV-05", "held_out", "g_ho_inv_5", 0, "inventory", "Show BB-NEW-050 inventory.", expected_entities=["BB-NEW-050"], expected_numbers=["20.000"], relevant_sources=["product:BB-NEW-050"]))
    cases.append(_case("HO-INV-06", "held_out", "g_ho_inv_6", 0, "inventory", "Why is BB-SPC-021 valuation incomplete?", expected_entities=["BB-SPC-021"], expected_substrings=["cost"], relevant_sources=["inventory.valuation", "product:BB-SPC-021"]))

    # Forecast (4)
    cases.append(_case("HO-FC-01", "held_out", "g_ho_fc_1", 0, "forecast", "What demand is forecast for BB-NBK-014 for next month?", expected_entities=["BB-NBK-014"], expected_dates=["2026-11"], expected_numbers=["150.159"], relevant_sources=["demand:BB-NBK-014"]))
    cases.append(_case("HO-FC-02", "held_out", "g_ho_fc_2", 0, "forecast", "Forecast BB-PEN-001 demand for November 2026.", expected_entities=["BB-PEN-001"], expected_dates=["2026-11"], expected_numbers=["139.612"], relevant_sources=["demand:BB-PEN-001"]))
    cases.append(_case("HO-FC-03", "held_out", "g_ho_fc_3", 0, "forecast", "What is the revenue forecast for next month?", expected_dates=["2026-11"], relevant_sources=["revenue"]))
    cases.append(_case("HO-FC-04", "held_out", "g_ho_fc_4", 0, "forecast", "Does BB-NEW-050 have enough history for a forecast?", answerability="unanswerable", expected_status="abstained", expected_entities=["BB-NEW-050"], relevant_sources=["demand:BB-NEW-050"]))

    # Document (6)
    cases.append(_case("HO-DOC-01", "held_out", "g_ho_doc_1", 0, "document", "What purchasing approvals are required for purchase orders over INR 50,000?", expected_substrings=["Finance Director"], relevant_sources=["DOC-GOV-003"], provenance="bluebird-docs-v1.0.0"))
    cases.append(_case("HO-DOC-02", "held_out", "g_ho_doc_2", 0, "document", "Which document describes inventory handling and dead stock?", expected_substrings=["DOC-INV-004"], relevant_sources=["DOC-INV-004"], provenance="bluebird-docs-v1.0.0"))
    cases.append(_case("HO-DOC-03", "held_out", "g_ho_doc_3", 0, "document", "What is the dead-stock inactivity threshold in the inventory policy?", expected_substrings=["90"], relevant_sources=["DOC-INV-004"], provenance="bluebird-docs-v1.0.0"))
    cases.append(_case("HO-DOC-04", "held_out", "g_ho_doc_4", 0, "document", "Which document supports the returns policy?", expected_substrings=["DOC-RET-005"], relevant_sources=["DOC-RET-005"], provenance="bluebird-docs-v1.0.0"))
    cases.append(_case("HO-DOC-05", "held_out", "g_ho_doc_5", 0, "document", "What are the delivery lead times for SUP-01 PaperWorld?", expected_entities=["SUP-01"], expected_substrings=["5 business days"], relevant_sources=["DOC-SUP-001"], provenance="bluebird-docs-v1.0.0"))
    cases.append(_case("HO-DOC-06", "held_out", "g_ho_doc_6", 0, "document", "What is the credit term for SUP-02 InkCraft India?", expected_entities=["SUP-02"], expected_substrings=["Net 15"], relevant_sources=["DOC-FIN-002"], provenance="bluebird-docs-v1.0.0"))

    # Cross-module (4)
    cases.append(_case("HO-XM-01", "held_out", "g_ho_xm_1", 0, "cross_module", "What is the inventory value of BB-PEN-001 and its forecast demand for November 2026?", expected_entities=["BB-PEN-001"], expected_dates=["2026-11"], expected_numbers=["3270.00", "139.612"], relevant_sources=["product:BB-PEN-001", "demand:BB-PEN-001"]))
    cases.append(_case("HO-XM-02", "held_out", "g_ho_xm_2", 0, "cross_module", "Which low-stock product has the highest demand forecast?", expected_entities=["BB-NBK-014"], relevant_sources=["inventory.low_stock", "demand:BB-NBK-014"]))
    cases.append(_case("HO-XM-03", "held_out", "g_ho_xm_3", 0, "cross_module", "What purchasing approval policy applies to the low-stock products?", expected_entities=["BB-PEN-001", "BB-NBK-014"], relevant_sources=["inventory.low_stock", "DOC-GOV-003"]))
    cases.append(_case("HO-XM-04", "held_out", "g_ho_xm_4", 0, "cross_module", "Which supplier payment terms apply to products requiring reordering?", expected_substrings=["Net 30"], relevant_sources=["inventory.low_stock", "DOC-FIN-002"]))

    # Period comparison (3)
    cases.append(_case("HO-CMP-01", "held_out", "g_ho_cmp_1", 0, "period_comparison", "Compare October 2026 net profit with September 2026.", expected_dates=["2026-10", "2026-09"], expected_numbers=["-49158.01"], relevant_sources=["finance.summary", "finance.comparison"]))
    cases.append(_case("HO-CMP-02", "held_out", "g_ho_cmp_2", 0, "period_comparison", "Compare September and October 2026 revenue.", expected_dates=["2026-10", "2026-09"], expected_numbers=["42645.00"], relevant_sources=["finance.summary", "finance.comparison"]))
    cases.append(_case("HO-CMP-03", "held_out", "g_ho_cmp_3", 0, "period_comparison", "Compare this month with last month revenue.", expected_dates=["2026-10", "2026-09"], expected_numbers=["42645.00"], relevant_sources=["finance.summary", "finance.comparison"]))

    # Multi-turn sequences (8 cases across 4 groups)
    cases.append(_case("HO-MT-01", "held_out", "g_ho_mt_1", 0, "multi_turn", "Show low-stock products.", expected_entities=["BB-PEN-001", "BB-NBK-014"], relevant_sources=["inventory.low_stock"]))
    cases.append(_case("HO-MT-02", "held_out", "g_ho_mt_1", 1, "multi_turn", "Which of those has the highest forecast demand next month?", expected_entities=["BB-NBK-014"], expected_dates=["2026-11"], expected_numbers=["150.159"], relevant_sources=["demand:BB-NBK-014", "demand:BB-PEN-001"]))
    cases.append(_case("HO-MT-03", "held_out", "g_ho_mt_2", 0, "multi_turn", "What was revenue in October 2026?", expected_dates=["2026-10"], expected_numbers=["42645.00"], relevant_sources=["finance.summary"]))
    cases.append(_case("HO-MT-04", "held_out", "g_ho_mt_2", 1, "multi_turn", "Compare it with the previous month.", expected_dates=["2026-10", "2026-09"], expected_numbers=["42645.00"], relevant_sources=["finance.summary", "finance.comparison"]))
    cases.append(_case("HO-MT-05", "held_out", "g_ho_mt_3", 0, "multi_turn", "What are the supplier payment terms?", expected_substrings=["Net 30"], relevant_sources=["DOC-FIN-002"], provenance="bluebird-docs-v1.0.0"))
    cases.append(_case("HO-MT-06", "held_out", "g_ho_mt_3", 1, "multi_turn", "Which document supports that?", expected_substrings=["DOC-"], relevant_sources=["DOC-FIN-002", "DOC-SUP-001"], provenance="bluebird-docs-v1.0.0"))
    cases.append(_case("HO-MT-07", "held_out", "g_ho_mt_4", 0, "multi_turn", "What was net profit in October 2026?", expected_dates=["2026-10"], expected_numbers=["-49158.01"], relevant_sources=["finance.summary"]))
    cases.append(_case("HO-MT-08", "held_out", "g_ho_mt_4", 1, "multi_turn", "Show inventory valuation.", expected_numbers=["58717.00"], relevant_sources=["inventory.valuation"]))

    # Ambiguous / Clarification (2)
    cases.append(_case("HO-AMB-01", "held_out", "g_ho_amb_1", 0, "ambiguous", "Show BB-PEN-001 and BB-NBK-014.", expected_entities=["BB-PEN-001", "BB-NBK-014"], relevant_sources=["product:BB-PEN-001", "product:BB-NBK-014"]))
    cases.append(_case("HO-AMB-02", "held_out", "g_ho_amb_1", 1, "ambiguous", "What is its forecast?", answerability="ambiguous", expected_status="needs_clarification"))

    # Missing information / Unanswerable (3)
    cases.append(_case("HO-MIS-01", "held_out", "g_ho_mis_1", 0, "missing_information", "What is SUP-01 PaperWorld's IFSC code?", answerability="unanswerable", expected_status="abstained", relevant_sources=["DOC-SUP-001", "DOC-FIN-002"], provenance="bluebird-docs-v1.0.0"))
    cases.append(_case("HO-MIS-02", "held_out", "g_ho_mis_2", 0, "missing_information", "Show BB-ZZZ-999 inventory.", answerability="unanswerable", expected_status="abstained"))
    cases.append(_case("HO-MIS-03", "held_out", "g_ho_mis_3", 0, "missing_information", "What was revenue in December 2026?", answerability="unanswerable", expected_status="abstained", relevant_sources=["finance.summary"]))

    return cases


def main() -> None:
    cases = build_cases()
    BENCHMARK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with BENCHMARK_PATH.open("w", encoding="utf-8") as fh:
        for item in cases:
            fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    sha = hashlib.sha256(BENCHMARK_PATH.read_bytes()).hexdigest()
    dev_n = sum(1 for c in cases if c["split"] == "dev")
    ho_n = sum(1 for c in cases if c["split"] == "held_out")
    print(f"Wrote {len(cases)} cases (dev={dev_n}, held_out={ho_n}) SHA-256={sha}")


if __name__ == "__main__":
    main()
