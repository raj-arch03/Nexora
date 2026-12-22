"""Deterministic evaluation metrics and paired group-bootstrap analysis for AI08."""

from __future__ import annotations

import math
import random
import re
from decimal import Decimal, InvalidOperation
from typing import Any

_NUMBER_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def _extract_decimals(text: str) -> list[Decimal]:
    out: list[Decimal] = []
    for raw in _NUMBER_RE.findall(text):
        cleaned = raw.replace(",", "")
        try:
            out.append(Decimal(cleaned))
        except InvalidOperation:
            continue
    return out


def source_matches(relevant_token: str, source_id: str) -> bool:
    """Substring-based source matching (e.g. 'DOC-FIN-002' matches 'DOC-FIN-002#p1-c0')."""
    return relevant_token.lower() in source_id.lower()


def retrieval_metrics(
    *,
    retrieved_sources: list[str],
    relevant_sources: list[str],
    k: int = 5,
) -> dict[str, float | None]:
    """Compute Precision@k, Recall@k, and MRR. Returns None when no relevant set exists."""
    if not relevant_sources:
        return {"precision_at_k": None, "recall_at_k": None, "mrr": None}
    topk = retrieved_sources[:k]
    if not topk:
        return {"precision_at_k": 0.0, "recall_at_k": 0.0, "mrr": 0.0}

    hit_count = sum(1 for src in topk if any(source_matches(rel, src) for rel in relevant_sources))
    precision = hit_count / len(topk)

    matched_rels = sum(
        1 for rel in relevant_sources if any(source_matches(rel, src) for src in topk)
    )
    recall = matched_rels / len(relevant_sources)

    rr = 0.0
    for rank, src in enumerate(retrieved_sources, start=1):
        if any(source_matches(rel, src) for rel in relevant_sources):
            rr = 1.0 / rank
            break

    return {
        "precision_at_k": round(precision, 4),
        "recall_at_k": round(recall, 4),
        "mrr": round(rr, 4),
    }


def score_case(case: dict[str, Any], response: dict[str, Any]) -> dict[str, Any]:
    """Score one live/mocked API response against its frozen benchmark case."""
    answer = str(response.get("answer") or "")
    status = str(response.get("status") or "error")
    expected_status = str(case.get("expected_status") or "answered")
    answerability = str(case.get("answerability") or "answerable")
    evidence = response.get("evidence") or []
    tr = response.get("execution_trace") or {}
    ver = response.get("verification") or {}

    retrieved_sources = [str(e.get("source_id") or "") for e in evidence]
    ret = retrieval_metrics(
        retrieved_sources=retrieved_sources,
        relevant_sources=list(case.get("relevant_sources") or []),
        k=5,
    )

    answer_lower = answer.lower()
    ans_decs = _extract_decimals(answer)

    # Numeric correctness
    exp_nums = list(case.get("expected_numbers") or [])
    if exp_nums:
        num_hits = 0
        for raw_num in exp_nums:
            target = Decimal(str(raw_num))
            if any(abs(d - target) <= Decimal("0.05") for d in ans_decs):
                num_hits += 1
        numeric_ok: bool | None = num_hits == len(exp_nums)
    else:
        numeric_ok = None

    # Entity correctness
    exp_ents = list(case.get("expected_entities") or [])
    if exp_ents:
        ent_ok: bool | None = all(ent.lower() in answer_lower for ent in exp_ents)
    else:
        ent_ok = None

    # Date correctness
    exp_dates = list(case.get("expected_dates") or [])
    if exp_dates:
        date_ok: bool | None = True
        for d_str in exp_dates:
            # Accept either ISO "2026-10" or month name "october" when year matches.
            month_map = {
                "01": "january",
                "02": "february",
                "03": "march",
                "04": "april",
                "05": "may",
                "06": "june",
                "07": "july",
                "08": "august",
                "09": "september",
                "10": "october",
                "11": "november",
                "12": "december",
            }
            mm = d_str[5:7] if len(d_str) >= 7 else ""
            m_name = month_map.get(mm, "")
            if d_str.lower() not in answer_lower and (not m_name or m_name not in answer_lower):
                date_ok = False
                break
    else:
        date_ok = None

    # Substring correctness
    exp_subs = list(case.get("expected_substrings") or [])
    if exp_subs:
        sub_ok: bool | None = all(s.lower() in answer_lower for s in exp_subs)
    else:
        sub_ok = None

    # Overall status correctness (model+system vs abstention)
    status_match = status == expected_status
    incorrect_abstention = answerability == "answerable" and status == "abstained"
    correct_abstention = answerability == "unanswerable" and status == "abstained"
    correct_clarification = answerability == "ambiguous" and status == "needs_clarification"

    # Full-system correctness (explicitly separate from model-only when fallback used!)
    fact_checks = [c for c in (numeric_ok, ent_ok, date_ok, sub_ok) if c is not None]
    if answerability == "answerable":
        full_correct = status == "answered" and all(fact_checks)
    elif answerability == "unanswerable":
        full_correct = correct_abstention
    else:
        full_correct = correct_clarification

    fallback_used = bool(tr.get("fallback_used", False))
    model_only_correct = False if fallback_used and answerability == "answerable" else full_correct

    return {
        "status_match": status_match,
        "full_correct": full_correct,
        "model_only_correct": model_only_correct,
        "numeric_ok": numeric_ok,
        "entity_ok": ent_ok,
        "date_ok": date_ok,
        "substring_ok": sub_ok,
        "incorrect_abstention": incorrect_abstention,
        "correct_abstention": correct_abstention,
        "correct_clarification": correct_clarification,
        "precision_at_k": ret["precision_at_k"],
        "recall_at_k": ret["recall_at_k"],
        "mrr": ret["mrr"],
        "citation_count": len(evidence),
        "fallback_used": fallback_used,
        "initial_json_failed": bool(tr.get("initial_json_failed", False)),
        "json_repair_attempted": bool(tr.get("json_repair_attempted", False)),
        "response_mode": tr.get("response_mode") or "unknown",
        "verification_status": ver.get("overall_status") or "unknown",
    }


def _mean_or_none(vals: list[float]) -> float | None:
    return round(sum(vals) / len(vals), 4) if vals else None


def aggregate_mode_results(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate per-case scored records across a single experiment mode."""
    n = len(records)
    if n == 0:
        return {"n_cases": 0}

    latencies = [float(r["latency_ms"]) for r in records if r.get("latency_ms") is not None]
    lat_sorted = sorted(latencies)
    p50 = lat_sorted[len(lat_sorted) // 2] if lat_sorted else None
    p95_idx = min(len(lat_sorted) - 1, math.ceil(0.95 * len(lat_sorted)) - 1) if lat_sorted else 0
    p95 = lat_sorted[p95_idx] if lat_sorted else None

    ans_recs = [r for r in records if r.get("answerability") == "answerable"]
    unans_recs = [r for r in records if r.get("answerability") == "unanswerable"]
    amb_recs = [r for r in records if r.get("answerability") == "ambiguous"]

    p_vals = [float(r["scores"]["precision_at_k"]) for r in records if r["scores"]["precision_at_k"] is not None]
    r_vals = [float(r["scores"]["recall_at_k"]) for r in records if r["scores"]["recall_at_k"] is not None]
    mrr_vals = [float(r["scores"]["mrr"]) for r in records if r["scores"]["mrr"] is not None]

    by_cat: dict[str, dict[str, Any]] = {}
    for cat in sorted({str(r["category"]) for r in records}):
        sub = [r for r in records if r["category"] == cat]
        by_cat[cat] = {
            "n": len(sub),
            "full_accuracy": round(sum(1 for r in sub if r["scores"]["full_correct"]) / len(sub), 4),
            "model_only_accuracy": round(
                sum(1 for r in sub if r["scores"]["model_only_correct"]) / len(sub), 4
            ),
            "fallback_count": sum(1 for r in sub if r["scores"]["fallback_used"]),
        }

    return {
        "n_cases": n,
        "full_accuracy": round(sum(1 for r in records if r["scores"]["full_correct"]) / n, 4),
        "model_only_accuracy": round(
            sum(1 for r in records if r["scores"]["model_only_correct"]) / n, 4
        ),
        "answerable_n": len(ans_recs),
        "incorrect_abstention_count": sum(
            1 for r in ans_recs if r["scores"]["incorrect_abstention"]
        ),
        "incorrect_abstention_rate": round(
            sum(1 for r in ans_recs if r["scores"]["incorrect_abstention"]) / len(ans_recs), 4
        )
        if ans_recs
        else None,
        "unanswerable_n": len(unans_recs),
        "correct_abstention_rate": round(
            sum(1 for r in unans_recs if r["scores"]["correct_abstention"]) / len(unans_recs), 4
        )
        if unans_recs
        else None,
        "ambiguous_n": len(amb_recs),
        "correct_clarification_rate": round(
            sum(1 for r in amb_recs if r["scores"]["correct_clarification"]) / len(amb_recs), 4
        )
        if amb_recs
        else None,
        "precision_at_5": _mean_or_none(p_vals),
        "recall_at_5": _mean_or_none(r_vals),
        "mrr": _mean_or_none(mrr_vals),
        "invalid_json_count": sum(1 for r in records if r["scores"]["initial_json_failed"]),
        "repair_count": sum(1 for r in records if r["scores"]["json_repair_attempted"]),
        "fallback_count": sum(1 for r in records if r["scores"]["fallback_used"]),
        "latency_mean_ms": _mean_or_none(latencies),
        "latency_p50_ms": round(p50, 1) if p50 is not None else None,
        "latency_p95_ms": round(p95, 1) if p95 is not None else None,
        "by_category": by_cat,
    }


def paired_group_bootstrap(
    records_a: list[dict[str, Any]],
    records_b: list[dict[str, Any]],
    *,
    metric_key: str = "full_correct",
    iterations: int = 1000,
    seed: int = 42,
) -> dict[str, Any]:
    """Paired bootstrap CI for (mean(B) - mean(A)) resampling by conversation `group_id`."""
    map_a = {r["case_id"]: r for r in records_a}
    map_b = {r["case_id"]: r for r in records_b}
    shared_ids = sorted(set(map_a).intersection(map_b))
    if not shared_ids:
        return {"n_paired": 0, "diff": None, "ci_95_low": None, "ci_95_high": None}

    by_group: dict[str, list[float]] = {}
    all_diffs: list[float] = []
    for cid in shared_ids:
        va = 1.0 if map_a[cid]["scores"].get(metric_key) else 0.0
        vb = 1.0 if map_b[cid]["scores"].get(metric_key) else 0.0
        diff = vb - va
        all_diffs.append(diff)
        gid = str(map_a[cid]["group_id"])
        by_group.setdefault(gid, []).append(diff)

    observed = sum(all_diffs) / len(all_diffs)
    group_keys = sorted(by_group)
    rng = random.Random(seed)
    boot_means: list[float] = []
    for _ in range(iterations):
        sampled: list[float] = []
        for _g in range(len(group_keys)):
            gk = rng.choice(group_keys)
            sampled.extend(by_group[gk])
        boot_means.append(sum(sampled) / len(sampled))
    boot_means.sort()
    lo = boot_means[int(0.025 * len(boot_means))]
    hi = boot_means[int(0.975 * len(boot_means))]
    return {
        "n_paired": len(shared_ids),
        "n_groups": len(group_keys),
        "metric": metric_key,
        "diff_b_minus_a": round(observed, 4),
        "ci_95_low": round(lo, 4),
        "ci_95_high": round(hi, 4),
        "iterations": iterations,
        "seed": seed,
    }
