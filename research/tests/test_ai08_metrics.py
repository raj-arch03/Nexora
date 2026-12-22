"""Deterministic unit tests for the AI08 evaluation benchmark, metrics, and bootstrap."""

from __future__ import annotations

import json
from pathlib import Path

from research.eval.metrics import (
    aggregate_mode_results,
    paired_group_bootstrap,
    retrieval_metrics,
    score_case,
)

BENCH_PATH = Path(__file__).resolve().parents[1] / "benchmark" / "ai08_benchmark_v1.jsonl"


def _load_cases() -> list[dict]:
    return [json.loads(line) for line in BENCH_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_benchmark_schema_and_split_group_integrity() -> None:
    cases = _load_cases()
    assert len(cases) == 60
    assert sum(1 for c in cases if c["split"] == "dev") == 18
    assert sum(1 for c in cases if c["split"] == "held_out") == 42

    # Ensure zero conversation group_ids leak across dev and held_out.
    dev_groups = {c["group_id"] for c in cases if c["split"] == "dev"}
    ho_groups = {c["group_id"] for c in cases if c["split"] == "held_out"}
    assert dev_groups.isdisjoint(ho_groups)


def test_retrieval_metrics_edge_cases() -> None:
    assert retrieval_metrics(retrieved_sources=["a"], relevant_sources=[]) == {
        "precision_at_k": None,
        "recall_at_k": None,
        "mrr": None,
    }
    assert retrieval_metrics(retrieved_sources=[], relevant_sources=["DOC-FIN-002"]) == {
        "precision_at_k": 0.0,
        "recall_at_k": 0.0,
        "mrr": 0.0,
    }
    res = retrieval_metrics(
        retrieved_sources=["DOC-SUP-001#p1-c0", "DOC-FIN-002#p1-c0"],
        relevant_sources=["DOC-FIN-002"],
        k=5,
    )
    assert res["precision_at_k"] == 0.5
    assert res["recall_at_k"] == 1.0
    assert res["mrr"] == 0.5


def test_score_case_separates_fallback_from_model_only() -> None:
    case = {
        "case_id": "T1",
        "answerability": "answerable",
        "expected_status": "answered",
        "expected_entities": ["BB-PEN-001"],
        "expected_dates": ["2026-11"],
        "expected_numbers": ["139.612"],
        "expected_substrings": [],
        "relevant_sources": ["demand:BB-PEN-001"],
    }
    resp = {
        "status": "answered",
        "answer": "[Deterministic fallback] BB-PEN-001 2026-11 ETS forecast is 139.612 units.",
        "evidence": [{"source_id": "forecast:run:demand:BB-PEN-001"}],
        "execution_trace": {"fallback_used": True, "response_mode": "deterministic_fallback"},
        "verification": {"overall_status": "verified"},
    }
    sc = score_case(case, resp)
    assert sc["full_correct"] is True
    assert sc["model_only_correct"] is False
    assert sc["fallback_used"] is True


def test_aggregate_and_paired_group_bootstrap() -> None:
    rec_a = [
        {"case_id": "c1", "group_id": "g1", "category": "fin", "answerability": "answerable", "latency_ms": 100, "scores": {"full_correct": False, "model_only_correct": False, "incorrect_abstention": True, "correct_abstention": False, "correct_clarification": False, "precision_at_k": 0.5, "recall_at_k": 1.0, "mrr": 0.5, "initial_json_failed": False, "json_repair_attempted": False, "fallback_used": False}},
        {"case_id": "c2", "group_id": "g2", "category": "fin", "answerability": "unanswerable", "latency_ms": 200, "scores": {"full_correct": True, "model_only_correct": True, "incorrect_abstention": False, "correct_abstention": True, "correct_clarification": False, "precision_at_k": None, "recall_at_k": None, "mrr": None, "initial_json_failed": False, "json_repair_attempted": False, "fallback_used": False}},
    ]
    rec_b = [
        {**rec_a[0], "scores": {**rec_a[0]["scores"], "full_correct": True, "model_only_correct": True, "incorrect_abstention": False}},
        rec_a[1],
    ]
    agg = aggregate_mode_results(rec_a)
    assert agg["n_cases"] == 2
    assert agg["full_accuracy"] == 0.5
    assert agg["incorrect_abstention_count"] == 1
    assert agg["correct_abstention_rate"] == 1.0

    boot = paired_group_bootstrap(rec_a, rec_b, iterations=200, seed=42)
    assert boot["n_paired"] == 2
    assert boot["diff_b_minus_a"] == 0.5
