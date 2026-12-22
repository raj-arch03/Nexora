"""Dedicated query coordinator for Nexora AI (`AI07`).

Supports three evaluation-comparable coordinator modes:
- `E1_BASIC` (`coordinator_mode="basic_retrieval"`): single-turn, no context, single-path.
- `E2_CONTEXT` (`coordinator_mode="context_aware"`): context-aware, simpler single-path.
- `E3_COORDINATED` (`coordinator_mode="coordinated"`): full multi-component planner with
  deterministic SKU joins and Decimal period comparisons.

Bounded execution (`MAX_TOOL_CALLS = 10`) and graceful partial-result handling.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Literal

from sqlalchemy.orm import Session

from app.ai.components import (
    ComponentCallResult,
    build_period_comparison_evidence,
    build_sku_forecast_join_evidence,
    run_document_analyst,
    run_finance_analyst,
    run_forecast_analyst,
    run_inventory_analyst,
    run_kpi_analyst,
)
from app.ai.context import ResolvedTurn, update_context_from_turn
from app.ai.evidence import EvidenceItem

EvalModeLabel = Literal["E1_BASIC", "E2_CONTEXT", "E3_COORDINATED"]
MAX_TOOL_CALLS = 10


def mode_to_eval_label(coordinator_mode: str) -> EvalModeLabel:
    if coordinator_mode == "basic_retrieval":
        return "E1_BASIC"
    if coordinator_mode == "context_aware":
        return "E2_CONTEXT"
    return "E3_COORDINATED"


@dataclass(frozen=True)
class CoordinatedExecutionResult:
    evidence: list[EvidenceItem]
    components_invoked: list[str]
    updated_state: dict[str, Any]
    structured_query: dict[str, Any]
    execution_trace: dict[str, Any]
    partial_warnings: list[str] = field(default_factory=list)


def _extract_skus_from_evidence(evs: list[EvidenceItem]) -> list[str]:
    skus: list[str] = []
    for ev in evs:
        if ev.source_module != "supplyiq":
            continue
        if isinstance(ev.facts.get("sku"), str):
            sku = str(ev.facts["sku"]).upper()
            if sku not in skus:
                skus.append(sku)
        incomplete_skus = ev.facts.get("incomplete_skus")
        if isinstance(incomplete_skus, list):
            for raw_sku in incomplete_skus:
                if isinstance(raw_sku, str):
                    sku = raw_sku.upper()
                    if sku not in skus:
                        skus.append(sku)
        for key in ("items", "incomplete_items"):
            items = ev.facts.get(key)
            if isinstance(items, list):
                for it in items:
                    if isinstance(it, dict) and isinstance(it.get("sku"), str):
                        sku = str(it["sku"]).upper()
                        if sku not in skus:
                            skus.append(sku)
    return skus


def _record_step(
    records: list[ComponentCallResult],
    res: ComponentCallResult,
    evidence: list[EvidenceItem],
    components: list[str],
    warnings: list[str],
) -> None:
    records.append(res)
    if res.component not in components:
        components.append(res.component)
    if res.status == "error" and res.error_message:
        warnings.append(f"{res.component} ({res.tool_name}) failed: {res.error_message}")
    elif res.status == "ok":
        evidence.extend(res.evidence)


def plan_and_execute(
    *,
    session: Session,
    question: str,
    resolved: ResolvedTurn,
    prior_state: dict[str, Any],
    coordinator_mode: str = "coordinated",
    conversation_id: str | None = None,
) -> CoordinatedExecutionResult:
    """Build and execute a bounded typed retrieval plan across specialized analysts."""
    t0 = time.monotonic()
    eval_label = mode_to_eval_label(coordinator_mode)
    lower = question.lower()
    as_of_str = resolved.as_of_date
    skus = list(resolved.resolved_skus)
    start_s = resolved.resolved_period_start
    end_s = resolved.resolved_period_end

    records: list[ComponentCallResult] = []
    evidence: list[EvidenceItem] = []
    components: list[str] = []
    derived_ids: list[str] = []
    warnings: list[str] = []
    missing_skus: list[str] = []
    call_count = 0

    def can_call() -> bool:
        return call_count < MAX_TOOL_CALLS

    def call_fin(tool: str, args: dict[str, Any]) -> ComponentCallResult | None:
        nonlocal call_count
        if not can_call():
            return None
        call_count += 1
        res = run_finance_analyst(session, tool, args)
        _record_step(records, res, evidence, components, warnings)
        return res

    def call_inv(tool: str, args: dict[str, Any]) -> ComponentCallResult | None:
        nonlocal call_count
        if not can_call():
            return None
        call_count += 1
        res = run_inventory_analyst(session, tool, args)
        if res.status == "error" and "sku" in args:
            missing_skus.append(str(args["sku"]))
        _record_step(records, res, evidence, components, warnings)
        return res

    def call_fc(tool: str, args: dict[str, Any]) -> ComponentCallResult | None:
        nonlocal call_count
        if not can_call():
            return None
        call_count += 1
        res = run_forecast_analyst(session, tool, args)
        _record_step(records, res, evidence, components, warnings)
        return res

    def call_doc(tool: str, args: dict[str, Any]) -> ComponentCallResult | None:
        nonlocal call_count
        if not can_call():
            return None
        call_count += 1
        res = run_document_analyst(session, tool, args)
        if res.status == "empty" and args.get("doc_code"):
            unfiltered = {k: v for k, v in args.items() if k != "doc_code"}
            res = run_document_analyst(session, tool, unfiltered)
        _record_step(records, res, evidence, components, warnings)
        return res

    def call_kpi(tool: str, args: dict[str, Any]) -> ComponentCallResult | None:
        nonlocal call_count
        if not can_call():
            return None
        call_count += 1
        res = run_kpi_analyst(session, tool, args)
        _record_step(records, res, evidence, components, warnings)
        return res

    wants_low_stock = any(
        k in lower for k in ("low stock", "low in stock", "low-stock", "reorder", "reordering")
    )
    wants_forecast = resolved.intent == "forecast" or resolved.demand_mode == "forecast" or any(
        k in lower for k in ("forecast", "predict", "ets", "seasonal naive")
    )
    wants_missing_cost = any(
        k in lower for k in ("incomplete", "missing cost", "missing inventory cost", "unknown cost")
    )
    wants_valuation = any(
        k in lower for k in ("inventory value", "valuation", "known inventory")
    )
    wants_policy_doc = resolved.intent == "document" or resolved.doc_follow_up or any(
        k in lower
        for k in (
            "policy",
            "policies",
            "approval",
            "payment term",
            "credit term",
            "supplier",
            "returns",
            "refund",
            "handling",
            "document",
            "bank account",
            "ifsc",
        )
    )
    wants_finance = (
        resolved.intent == "finance"
        or any(
            k in lower
            for k in ("revenue", "profit", "expense", "cogs", "margin", "cash", "loss")
        )
    )

    is_coordinated = eval_label == "E3_COORDINATED"

    # --- Scenario A: Low-stock + forecast demand join ---
    if is_coordinated and wants_low_stock and wants_forecast:
        inv_res = call_inv("inventory.low_stock", {"as_of": as_of_str})
        target_skus = skus or (_extract_skus_from_evidence(inv_res.evidence) if inv_res else [])
        fc_evs: list[EvidenceItem] = []
        for sku in target_skus[:4]:
            fc_res = call_fc("forecast.demand", {"sku": sku, "horizon": resolved.forecast_horizon})
            if fc_res and fc_res.evidence:
                fc_evs.extend(fc_res.evidence)
        if inv_res and inv_res.evidence and fc_evs:
            join_ev = build_sku_forecast_join_evidence(
                inventory_evs=inv_res.evidence,
                forecast_evs=fc_evs,
                target_month=resolved.forecast_target_month,
                join_label="low_stock_forecast_demand",
            )
            evidence.append(join_ev)
            derived_ids.append(join_ev.evidence_id)

    # --- Scenario B: Forecast demand + missing/incomplete inventory cost ---
    elif is_coordinated and wants_forecast and wants_missing_cost:
        val_res = call_inv("inventory.valuation", {"as_of": as_of_str})
        missing_cost_skus = skus or (
            _extract_skus_from_evidence(val_res.evidence) if val_res else []
        )
        inv_evs: list[EvidenceItem] = list(val_res.evidence) if val_res else []
        fc_evs = []
        for sku in missing_cost_skus[:4]:
            prod_res = call_inv("inventory.product", {"sku": sku, "as_of": as_of_str})
            if prod_res and prod_res.evidence:
                inv_evs.extend(prod_res.evidence)
            fc_res = call_fc("forecast.demand", {"sku": sku, "horizon": resolved.forecast_horizon})
            if fc_res and fc_res.evidence:
                fc_evs.extend(fc_res.evidence)
        if inv_evs and fc_evs:
            join_ev = build_sku_forecast_join_evidence(
                inventory_evs=inv_evs,
                forecast_evs=fc_evs,
                target_month=resolved.forecast_target_month,
                join_label="incomplete_cost_forecast",
            )
            evidence.append(join_ev)
            derived_ids.append(join_ev.evidence_id)

    # --- Scenario D & E: Low-stock/reordering + purchasing policy or supplier payment terms ---
    elif is_coordinated and wants_low_stock and wants_policy_doc:
        inv_res = call_inv("inventory.low_stock", {"as_of": as_of_str})
        target_skus = skus or (_extract_skus_from_evidence(inv_res.evidence) if inv_res else [])
        for sku in target_skus[:3]:
            call_inv("inventory.product", {"sku": sku, "as_of": as_of_str})
        doc_args: dict[str, Any] = {"query": question, "mode": "hybrid", "top_k": 5}
        if resolved.doc_code_filter:
            doc_args["doc_code"] = resolved.doc_code_filter
        call_doc("documents.search", doc_args)

    else:
        # Standard single- or multi-component routing
        if wants_low_stock:
            call_inv("inventory.low_stock", {"as_of": as_of_str})
        if any(k in lower for k in ("stockout", "out of stock")):
            call_inv("inventory.stockouts", {"as_of": as_of_str})
        if "dead stock" in lower or "dead-stock" in lower:
            call_inv("inventory.dead_stock", {"as_of": as_of_str})
        if wants_valuation or wants_missing_cost:
            call_inv("inventory.valuation", {"as_of": as_of_str})
        if skus and (
            not wants_forecast
            or wants_valuation
            or wants_missing_cost
            or "inventory" in lower
            or "cost" in lower
        ):
            for sku in skus[:4]:
                call_inv("inventory.product", {"sku": sku, "as_of": as_of_str})
        if wants_forecast:
            horizon = resolved.forecast_horizon
            if skus:
                for sku in skus[:4]:
                    call_fc("forecast.demand", {"sku": sku, "horizon": horizon})
            else:
                call_fc("forecast.revenue", {"horizon": horizon})
        if "receivable" in lower:
            call_fin("finance.receivables", {"as_of": as_of_str})
        if "payable" in lower:
            call_fin("finance.payables", {"as_of": as_of_str})
        if wants_finance and start_s and end_s and (is_coordinated or not wants_forecast):
            cur_res = call_fin(
                "finance.summary", {"start": start_s, "end": end_s, "as_of": as_of_str}
            )
            if resolved.comparison_period_start and resolved.comparison_period_end:
                prev_res = call_fin(
                    "finance.summary",
                    {
                        "start": resolved.comparison_period_start,
                        "end": resolved.comparison_period_end,
                        "as_of": as_of_str,
                    },
                )
                # Deterministically compute period comparison evidence (fixes AI06 Seq B!).
                if (
                    cur_res
                    and prev_res
                    and cur_res.evidence
                    and prev_res.evidence
                ):
                    cmp_ev = build_period_comparison_evidence(
                        current_ev=cur_res.evidence[0],
                        previous_ev=prev_res.evidence[0],
                    )
                    evidence.append(cmp_ev)
                    derived_ids.append(cmp_ev.evidence_id)
        if resolved.intent == "neurobiz" and start_s and end_s:
            call_kpi("neurobiz.kpis", {"start": start_s, "end": end_s, "as_of": as_of_str})
            call_kpi("neurobiz.top_products", {"start": start_s, "end": end_s, "limit": 5})
        if wants_policy_doc and (is_coordinated or not (wants_low_stock or wants_finance)):
            doc_args = {"query": question, "mode": "hybrid", "top_k": 5}
            if resolved.doc_code_filter:
                doc_args["doc_code"] = resolved.doc_code_filter
            call_doc("documents.search", doc_args)

    total_ms = max(1, int((time.monotonic() - t0) * 1000))
    new_state = update_context_from_turn(
        prior_state=prior_state,
        resolved=resolved,
        evidence=evidence,
        conversation_id=conversation_id,
    )

    execution_trace: dict[str, Any] = {
        "coordinator_mode": coordinator_mode,
        "mode_label": eval_label,
        "components_run": components,
        "call_count": len(records),
        "derived_evidence_ids": derived_ids,
        "evidence_ids": [ev.evidence_id for ev in evidence],
        "total_latency_ms": total_ms,
        "partial_warnings": warnings,
        "steps": [
            {
                "component": r.component,
                "tool_name": r.tool_name,
                "arguments": r.arguments,
                "status": r.status,
                "latency_ms": r.latency_ms,
                "error_message": r.error_message,
            }
            for r in records
        ],
    }

    structured = {
        "stage": "ai07_coordinated",
        "mode_label": eval_label,
        "context_mode": resolved.context_mode,
        "intent": resolved.intent,
        "resolved_skus": resolved.resolved_skus,
        "resolved_notes": resolved.resolved_notes,
        "selected_tools": [{"tool": r.tool_name, "arguments": r.arguments} for r in records],
        "missing_skus": missing_skus,
        "derived_evidence_ids": derived_ids,
        "resolved_period": (
            {"start": start_s, "end_exclusive": end_s} if start_s and end_s else None
        ),
        "comparison_period": (
            {
                "start": resolved.comparison_period_start,
                "end_exclusive": resolved.comparison_period_end,
            }
            if resolved.comparison_period_start and resolved.comparison_period_end
            else None
        ),
        "forecast_target_month": resolved.forecast_target_month,
        "as_of": as_of_str,
    }

    return CoordinatedExecutionResult(
        evidence=evidence,
        components_invoked=components,
        updated_state=new_state,
        structured_query=structured,
        execution_trace=execution_trace,
        partial_warnings=warnings,
    )
