"""Specialized typed read-only analyst components for Nexora AI (`AI07`).

Each component wraps existing `AI03`/`AI03b` allowlisted retrieval tools without
duplicating business formulas or exposing SQL. All outputs use `EvidenceItem`
compatible with the `AI05` deterministic verifier.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Literal

from sqlalchemy.orm import Session

from app.ai.evidence import EvidenceItem, EvidencePeriod, build_evidence
from app.ai.retrieval.registry import execute_retrieval_tool
from app.core.exceptions import NexoraError

ComponentName = Literal[
    "finance_analyst",
    "inventory_analyst",
    "forecast_analyst",
    "document_analyst",
    "kpi_analyst",
]


@dataclass(frozen=True)
class ComponentCallResult:
    component: ComponentName
    tool_name: str
    arguments: dict[str, Any]
    status: Literal["ok", "empty", "error"]
    latency_ms: int
    evidence: list[EvidenceItem] = field(default_factory=list)
    error_message: str | None = None


def _run_tool(
    session: Session,
    component: ComponentName,
    tool_name: str,
    arguments: dict[str, Any],
) -> ComponentCallResult:
    t0 = time.monotonic()
    try:
        res = execute_retrieval_tool(session, tool_name, arguments)
        dt = max(1, int((time.monotonic() - t0) * 1000))
        status: Literal["ok", "empty"] = "ok" if res.evidence else "empty"
        return ComponentCallResult(
            component=component,
            tool_name=tool_name,
            arguments=arguments,
            status=status,
            latency_ms=dt,
            evidence=res.evidence,
        )
    except NexoraError as exc:
        dt = max(1, int((time.monotonic() - t0) * 1000))
        return ComponentCallResult(
            component=component,
            tool_name=tool_name,
            arguments=arguments,
            status="error",
            latency_ms=dt,
            error_message=exc.message,
        )


def _to_dec(val: Any) -> Decimal | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        return Decimal(str(val))
    except (InvalidOperation, ValueError):
        return None


def build_period_comparison_evidence(
    *,
    current_ev: EvidenceItem,
    previous_ev: EvidenceItem,
    metrics: tuple[str, ...] = ("revenue", "operating_expenses", "net_profit_pre_tax"),
) -> EvidenceItem:
    """Deterministically compare two ProfitPilot `finance.summary` periods using `Decimal`.

    Fixes the AI06 defect where the LLM attempted its own arithmetic difference.
    """
    comparisons: dict[str, dict[str, Any]] = {}
    limitations: list[str] = [
        "Derived deterministically in Python using Decimal arithmetic from ProfitPilot evidence."
    ]
    data_status: Literal["complete", "incomplete", "empty"] = "complete"

    if current_ev.currency != previous_ev.currency and (
        current_ev.currency is not None and previous_ev.currency is not None
    ):
        data_status = "incomplete"
        limitations.append("Currency mismatch between compared periods; differences omitted.")
        return build_evidence(
            source_module="profitpilot",
            evidence_kind="period_metric",
            source_ref=f"finance.comparison:{current_ev.evidence_id}_vs_{previous_ev.evidence_id}",
            period=current_ev.period,
            as_of=current_ev.as_of,
            units="currency",
            currency=current_ev.currency,
            definition_version="fin-defs-v1+cmp-v1",
            data_status=data_status,
            facts={
                "calculation_method": "deterministic_decimal_diff",
                "source_evidence_ids": [current_ev.evidence_id, previous_ev.evidence_id],
                "comparisons": {},
            },
            limitations=limitations,
            navigation_url="/profitpilot",
        )

    for metric in metrics:
        cur_dec = _to_dec(current_ev.facts.get(metric))
        prev_dec = _to_dec(previous_ev.facts.get(metric))
        if cur_dec is None or prev_dec is None:
            data_status = "incomplete"
            comparisons[metric] = {
                "current_value": str(cur_dec) if cur_dec is not None else None,
                "previous_value": str(prev_dec) if prev_dec is not None else None,
                "absolute_difference": None,
                "percent_change": None,
                "note": "Missing value in one or both periods.",
            }
            continue
        diff = (cur_dec - prev_dec).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if prev_dec == Decimal("0"):
            pct_str: str | None = None
            note = "Percentage change undefined because previous period value is 0.00."
        else:
            pct = ((diff / abs(prev_dec)) * Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            pct_str = str(pct)
            note = None
        comparisons[metric] = {
            "current_value": str(cur_dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            "previous_value": str(prev_dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            "absolute_difference": str(diff),
            "percent_change": pct_str,
            **({"note": note} if note else {}),
        }

    # Surface top-level keys for the primary revenue metric so verifier & UI find them directly.
    rev_cmp = comparisons.get("revenue", {})
    cur_p = current_ev.period.model_dump(mode="json") if current_ev.period else None
    prev_p = previous_ev.period.model_dump(mode="json") if previous_ev.period else None

    return build_evidence(
        source_module="profitpilot",
        evidence_kind="period_metric",
        source_ref=f"finance.comparison:{current_ev.evidence_id}_vs_{previous_ev.evidence_id}",
        period=current_ev.period or EvidencePeriod(
            start=date(2026, 10, 1), end_exclusive=date(2026, 11, 1)
        ),
        as_of=current_ev.as_of,
        units="currency",
        currency=current_ev.currency or "INR",
        definition_version="fin-defs-v1+cmp-v1",
        data_status=data_status,
        facts={
            "calculation_method": "deterministic_decimal_diff",
            "source_evidence_ids": [current_ev.evidence_id, previous_ev.evidence_id],
            "current_period": cur_p,
            "previous_period": prev_p,
            "revenue_current": rev_cmp.get("current_value"),
            "revenue_previous": rev_cmp.get("previous_value"),
            "revenue_difference": rev_cmp.get("absolute_difference"),
            "revenue_percent_change": rev_cmp.get("percent_change"),
            "comparisons": comparisons,
        },
        limitations=limitations,
        navigation_url="/profitpilot",
    )


def build_sku_forecast_join_evidence(
    *,
    inventory_evs: list[EvidenceItem],
    forecast_evs: list[EvidenceItem],
    target_month: str | None,
    join_label: str,
) -> EvidenceItem:
    """Deterministically join SupplyIQ SKU records with Pulse forecasts by SKU & target month."""
    inv_by_sku: dict[str, dict[str, Any]] = {}
    src_ids: list[str] = []

    for ev in inventory_evs:
        src_ids.append(ev.evidence_id)
        if isinstance(ev.facts.get("sku"), str):
            sku = str(ev.facts["sku"]).upper()
            inv_by_sku[sku] = {
                "sku": sku,
                "on_hand": ev.facts.get("on_hand"),
                "avg_cost": ev.facts.get("avg_cost"),
                "inventory_value": ev.facts.get("inventory_value"),
                "stock_status": ev.facts.get("stock_status"),
            }
        incomplete_skus = ev.facts.get("incomplete_skus")
        if isinstance(incomplete_skus, list):
            for raw_sku in incomplete_skus:
                if isinstance(raw_sku, str):
                    sku = raw_sku.upper()
                    inv_by_sku.setdefault(
                        sku,
                        {
                            "sku": sku,
                            "on_hand": None,
                            "avg_cost": None,
                            "inventory_value": None,
                            "stock_status": "incomplete_cost",
                        },
                    )
        items = ev.facts.get("items") or ev.facts.get("incomplete_items")
        if isinstance(items, list):
            for it in items:
                if isinstance(it, dict) and isinstance(it.get("sku"), str):
                    sku = str(it["sku"]).upper()
                    inv_by_sku.setdefault(sku, {}).update(
                        {
                            "sku": sku,
                            "on_hand": it.get("on_hand", it.get("quantity")),
                            "avg_cost": it.get("avg_cost"),
                            "inventory_value": it.get("inventory_value"),
                            "stock_status": it.get("stock_status", it.get("status")),
                        }
                    )

    joined_rows: list[dict[str, Any]] = []
    highest_sku: str | None = None
    highest_val: Decimal | None = None
    has_insufficient = False

    for ev in forecast_evs:
        src_ids.append(ev.evidence_id)
        sku = str(ev.facts.get("sku") or "").upper()
        if not sku:
            continue
        inv_info = inv_by_sku.get(sku, {})
        point_val: str | None = None
        matched_month: str | None = target_month
        model_used: str | None = None
        if ev.data_status == "insufficient_data":
            has_insufficient = True
        else:
            models = ev.facts.get("models")
            if isinstance(models, list):
                # Prefer statsmodels_ets when available, otherwise first ok model.
                chosen = next(
                    (
                        m
                        for m in models
                        if isinstance(m, dict)
                        and m.get("method") == "statsmodels_ets"
                        and m.get("status") == "ok"
                    ),
                    next(
                        (m for m in models if isinstance(m, dict) and m.get("status") == "ok"),
                        None,
                    ),
                )
                if chosen is not None:
                    model_used = str(chosen.get("method") or "")
                    pts = chosen.get("points")
                    if isinstance(pts, list) and pts:
                        picked = None
                        if target_month:
                            picked = next(
                                (
                                    pt
                                    for pt in pts
                                    if isinstance(pt, dict)
                                    and str(pt.get("period", "")).startswith(target_month)
                                ),
                                None,
                            )
                        else:
                            picked = pts[0] if isinstance(pts[0], dict) else None
                        if picked is not None:
                            matched_month = str(picked.get("period") or target_month)
                            point_val = (
                                str(picked.get("point"))
                                if picked.get("point") is not None
                                else None
                            )
                            dec_pt = _to_dec(point_val)
                            if dec_pt is not None and (
                                highest_val is None or dec_pt > highest_val
                            ):
                                highest_val = dec_pt
                                highest_sku = sku

        joined_rows.append(
            {
                "sku": sku,
                "forecast_status": ev.data_status,
                "forecast_target_month": matched_month,
                "forecast_model": model_used,
                "forecast_point_units": point_val,
                "on_hand": inv_info.get("on_hand"),
                "avg_cost": inv_info.get("avg_cost"),
                "inventory_value": inv_info.get("inventory_value"),
                "stock_status": inv_info.get("stock_status"),
            }
        )

    return build_evidence(
        source_module="neurobiz",
        evidence_kind="point_in_time_snapshot",
        source_ref=f"join:{join_label}:{target_month or 'horizon'}",
        as_of=inventory_evs[0].as_of if inventory_evs else None,
        units="units",
        currency=None,
        definition_version="ai07-join-v1",
        data_status="incomplete" if has_insufficient else "complete",
        facts={
            "calculation_method": "deterministic_sku_join",
            "join_label": join_label,
            "target_month": target_month,
            "source_evidence_ids": list(dict.fromkeys(src_ids)),
            "highest_forecast_sku": highest_sku,
            "highest_forecast_units": str(highest_val) if highest_val is not None else None,
            "rows": joined_rows,
        },
        limitations=[
            "Derived deterministically by joining SupplyIQ and Pulse evidence on SKU + month."
        ],
        navigation_url="/neurobiz",
    )


def run_finance_analyst(
    session: Session, tool_name: str, arguments: dict[str, Any]
) -> ComponentCallResult:
    return _run_tool(session, "finance_analyst", tool_name, arguments)


def run_inventory_analyst(
    session: Session, tool_name: str, arguments: dict[str, Any]
) -> ComponentCallResult:
    return _run_tool(session, "inventory_analyst", tool_name, arguments)


def run_forecast_analyst(
    session: Session, tool_name: str, arguments: dict[str, Any]
) -> ComponentCallResult:
    return _run_tool(session, "forecast_analyst", tool_name, arguments)


def run_document_analyst(
    session: Session, tool_name: str, arguments: dict[str, Any]
) -> ComponentCallResult:
    return _run_tool(session, "document_analyst", tool_name, arguments)


def run_kpi_analyst(
    session: Session, tool_name: str, arguments: dict[str, Any]
) -> ComponentCallResult:
    return _run_tool(session, "kpi_analyst", tool_name, arguments)
