"""Typed conversation context state and deterministic turn resolver (`AI06`).

Resolves follow-up references (pronouns, plurals, ordinals, relative dates,
period comparisons, forecast targets, and document citations) using ONLY
persisted conversation state and the explicit synthetic reference date.

Never treats previous assistant prose as business truth — resolved entities
and dates always drive fresh retrieval from PostgreSQL / document RAG.
"""

from __future__ import annotations

import logging
import re
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.ai.evidence import EvidenceItem

_SKU_RE = re.compile(r"\b(BB-[A-Z]{3}-\d{3})\b", re.IGNORECASE)
_SUP_RE = re.compile(r"\b(SUP-\d{2})\b", re.IGNORECASE)
_DOC_CODE_RE = re.compile(r"\b(DOC-[A-Z]{3}-\d{3})\b", re.IGNORECASE)
_ISO_MONTH_RE = re.compile(r"\b(20\d{2})-(0[1-9]|1[0-2])\b")
_MONTH_NAMES: dict[str, int] = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}
_MONTH_YEAR_RE = re.compile(
    r"\b(" + "|".join(_MONTH_NAMES.keys()) + r")\s+(20\d{2})\b",
    re.IGNORECASE,
)

_ORDINAL_MAP: dict[str, int] = {
    "first": 0,
    "1st": 0,
    "second": 1,
    "2nd": 1,
    "third": 2,
    "3rd": 2,
    "fourth": 3,
    "4th": 3,
}


class ConversationContext(BaseModel):
    """Structured per-conversation context persisted inside `ai_conversations.state`."""

    conversation_id: str | None = None
    last_intent: str | None = None
    selected_skus: list[str] = Field(default_factory=list)
    selected_supplier_codes: list[str] = Field(default_factory=list)
    selected_period_start: str | None = None
    selected_period_end: str | None = None
    as_of_date: str | None = None
    forecast_target_month: str | None = None
    forecast_run_id: str | None = None
    selected_doc_code: str | None = None
    selected_doc_version: str | None = None
    selected_doc_locator: str | None = None
    last_evidence_ids: list[str] = Field(default_factory=list)
    previous_result_order: list[str] = Field(default_factory=list)
    source_message_ids: list[str] = Field(default_factory=list)
    last_demand_mode: Literal["historical", "forecast"] | None = None


class ResolvedTurn(BaseModel):
    """Outcome of deterministic context resolution for a single user turn."""

    intent: str
    context_enabled: bool = True
    context_mode: Literal["context_aware", "basic_retrieval_no_context"] = "context_aware"
    needs_clarification: bool = False
    clarifying_question: str | None = None
    clarification_options: list[str] = Field(default_factory=list)
    resolved_skus: list[str] = Field(default_factory=list)
    resolved_supplier_codes: list[str] = Field(default_factory=list)
    resolved_period_start: str | None = None
    resolved_period_end: str | None = None
    comparison_period_start: str | None = None
    comparison_period_end: str | None = None
    as_of_date: str
    forecast_target_month: str | None = None
    forecast_horizon: int = 6
    forecast_scope: Literal["single_month", "horizon", "full_horizon"] = "full_horizon"
    doc_follow_up: bool = False
    doc_code_filter: str | None = None
    topic_switched: bool = False
    demand_mode: Literal["historical", "forecast"] | None = None
    resolved_notes: list[str] = Field(default_factory=list)


def month_bounds(year: int, month: int) -> tuple[date, date]:
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return start, end


def shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    total = (year * 12 + (month - 1)) + delta
    return total // 12, (total % 12) + 1


def next_calendar_month_str(ref_date: date) -> str:
    ny, nm = shift_month(ref_date.year, ref_date.month, 1)
    return f"{ny:04d}-{nm:02d}"


def load_context(raw_state: dict[str, Any] | None) -> ConversationContext:
    if not raw_state:
        return ConversationContext()
    ctx_raw = raw_state.get("context_v1")
    if isinstance(ctx_raw, dict):
        try:
            return ConversationContext.model_validate(ctx_raw)
        except Exception:
            logging.getLogger(__name__).warning("Ignoring invalid stored context_v1 payload")
    # Back-compat with AI04 active_period / active_skus fields.
    active_period = raw_state.get("active_period")
    p_start = active_period.get("start") if isinstance(active_period, dict) else None
    p_end = active_period.get("end") if isinstance(active_period, dict) else None
    active_skus = raw_state.get("active_skus")
    skus = [s for s in active_skus if isinstance(s, str)] if isinstance(active_skus, list) else []
    as_of = raw_state.get("active_as_of")
    return ConversationContext(
        selected_skus=skus,
        selected_period_start=p_start if isinstance(p_start, str) else None,
        selected_period_end=p_end if isinstance(p_end, str) else None,
        as_of_date=as_of if isinstance(as_of, str) else None,
    )


def select_recent_history(
    history: list[tuple[str, str]],
    *,
    max_messages: int = 4,
    max_chars_per_message: int = 400,
) -> list[dict[str, str]]:
    """Bounded conversation window — never sends entire thread history to the LLM."""
    return [
        {"role": role, "content": content[:max_chars_per_message]}
        for role, content in history[-max_messages:]
    ]


def _detect_intent(lower: str) -> str:
    if any(
        p in lower
        for p in ("which document", "says that", "supports that", "source document", "that policy")
    ):
        return "document_followup"
    if any(k in lower for k in ("forecast", "predict", "ets", "seasonal naive")):
        return "forecast"
    if any(
        k in lower
        for k in (
            "policy",
            "policies",
            "agreement",
            "payment term",
            "credit term",
            "supplier",
            "approval",
            "returns",
            "refund",
            "handling",
            "document",
            "bank account",
            "ifsc",
            "three-way match",
            "damaged product",
        )
    ):
        return "document"
    if any(
        k in lower
        for k in (
            "low stock",
            "low in stock",
            "low-stock",
            "reorder",
            "stockout",
            "out of stock",
            "dead stock",
            "dead-stock",
            "inventory",
            "valuation",
            "weighted-average",
            "weighted average",
            "avg cost",
            "unit cost",
        )
    ):
        return "inventory"
    if any(
        k in lower
        for k in (
            "revenue",
            "profit",
            "expense",
            "cogs",
            "margin",
            "cash",
            "sales",
            "loss",
            "receivable",
            "payable",
            "compare",
        )
    ):
        return "finance"
    if any(k in lower for k in ("executive summary", "overview", "top product", "neurobiz", "kpi")):
        return "neurobiz"
    if "demand" in lower:
        return "demand_ambiguous"
    return "general"


def resolve_turn_context(
    *,
    question: str,
    prior_state: dict[str, Any] | None,
    ref_date: date,
    context_enabled: bool = True,
    conversation_id: str | None = None,
) -> ResolvedTurn:
    """Resolve entities, dates, forecast targets, and clarifications deterministically."""
    prior = load_context(prior_state) if context_enabled else ConversationContext()
    mode: Literal["context_aware", "basic_retrieval_no_context"] = (
        "context_aware" if context_enabled else "basic_retrieval_no_context"
    )
    as_of_str = ref_date.isoformat()
    lower = question.lower().strip()
    notes: list[str] = []

    explicit_skus = list(dict.fromkeys(m.group(1).upper() for m in _SKU_RE.finditer(question)))
    explicit_sups = list(dict.fromkeys(m.group(1).upper() for m in _SUP_RE.finditer(question)))
    explicit_docs = list(dict.fromkeys(m.group(1).upper() for m in _DOC_CODE_RE.finditer(question)))

    intent = _detect_intent(lower)
    topic_switched = (
        context_enabled
        and prior.last_intent is not None
        and intent not in ("general", "document_followup", "demand_ambiguous")
        and intent != prior.last_intent
    )
    if topic_switched:
        notes.append(f"topic_switch:{prior.last_intent}->{intent}")

    # 1. Ambiguous "demand" check (Sequence J)
    has_forecast_cue = any(
        k in lower for k in ("forecast", "predict", "next month", "ets", "seasonal naive")
    )
    has_historical_cue = any(
        k in lower for k in ("historical", "actual", "past", "sold", "billed", "previous")
    )
    demand_mode: Literal["historical", "forecast"] | None = None
    if has_forecast_cue:
        demand_mode = "forecast"
    elif has_historical_cue:
        demand_mode = "historical"
    elif "demand" in lower:
        if context_enabled and prior.last_demand_mode is not None:
            demand_mode = prior.last_demand_mode
            notes.append(f"inherited_demand_mode:{demand_mode}")
        else:
            next_m = next_calendar_month_str(ref_date)
            return ResolvedTurn(
                intent="demand_ambiguous",
                context_enabled=context_enabled,
                context_mode=mode,
                needs_clarification=True,
                clarifying_question=(
                    "When you ask about demand, do you mean historical sales demand "
                    f"or forecast demand for {next_m}?"
                ),
                clarification_options=[
                    "Historical sales demand",
                    f"Forecast demand for {next_m}",
                ],
                resolved_skus=explicit_skus or (prior.selected_skus if context_enabled else []),
                as_of_date=as_of_str,
                resolved_notes=["ambiguous_demand_metric"],
            )

    # 2. Entity resolution (SKUs): explicit > ordinal > plural > singular pronoun
    resolved_skus = list(explicit_skus)
    if not resolved_skus:
        ordinal_match = re.search(
            r"\b(?:the\s+)?(first|1st|second|2nd|third|3rd|fourth|4th)\s+(?:item|product|sku)\b",
            lower,
        )
        if ordinal_match:
            idx = _ORDINAL_MAP[ordinal_match.group(1)]
            ordered = prior.previous_result_order or prior.selected_skus
            if context_enabled and idx < len(ordered):
                resolved_skus = [ordered[idx]]
                notes.append(f"resolved_ordinal:{ordinal_match.group(1)}->{ordered[idx]}")
            else:
                return ResolvedTurn(
                    intent=intent,
                    context_enabled=context_enabled,
                    context_mode=mode,
                    needs_clarification=True,
                    clarifying_question=(
                        f"I don't have a {ordinal_match.group(1)} item in this conversation yet. "
                        "Which product SKU would you like me to check?"
                    ),
                    as_of_date=as_of_str,
                    resolved_notes=["ordinal_unresolved"],
                )
        elif any(
            p in lower
            for p in ("those products", "which of those", "of those", "those items", "compare them")
        ):
            if context_enabled and prior.selected_skus:
                resolved_skus = list(prior.selected_skus)
                notes.append(f"resolved_plural_skus:{','.join(resolved_skus)}")
            else:
                return ResolvedTurn(
                    intent=intent,
                    context_enabled=context_enabled,
                    context_mode=mode,
                    needs_clarification=True,
                    clarifying_question="Which products would you like me to compare?",
                    as_of_date=as_of_str,
                    resolved_notes=["plural_unresolved"],
                )
        elif re.search(r"\b(its|that product|this product|that sku|this sku|that item)\b", lower):
            candidates = prior.selected_skus if context_enabled else []
            if len(candidates) == 1:
                resolved_skus = [candidates[0]]
                notes.append(f"resolved_singular_sku:{candidates[0]}")
            elif len(candidates) > 1:
                return ResolvedTurn(
                    intent=intent,
                    context_enabled=context_enabled,
                    context_mode=mode,
                    needs_clarification=True,
                    clarifying_question=(
                        "Which product do you mean? Multiple products were mentioned: "
                        + ", ".join(candidates)
                        + "."
                    ),
                    clarification_options=list(candidates),
                    as_of_date=as_of_str,
                    resolved_notes=["ambiguous_singular_sku"],
                )
            else:
                return ResolvedTurn(
                    intent=intent,
                    context_enabled=context_enabled,
                    context_mode=mode,
                    needs_clarification=True,
                    clarifying_question=(
                        "Which product SKU would you like me to check (for example BB-PEN-001)?"
                    ),
                    as_of_date=as_of_str,
                    resolved_notes=["missing_singular_sku_context"],
                )

    # 3. Document follow-up resolution (Sequence E & damaged products follow-up)
    doc_follow_up = False
    doc_code_filter: str | None = explicit_docs[0] if explicit_docs else None
    if intent == "document_followup" or (
        context_enabled
        and prior.last_intent in ("document", "document_followup")
        and any(p in lower for p in ("damaged", "exception", "does that apply", "what about"))
    ):
        doc_follow_up = True
        intent = "document"
        if not doc_code_filter and context_enabled and prior.selected_doc_code:
            doc_code_filter = prior.selected_doc_code
            notes.append(f"resolved_doc_followup:{doc_code_filter}")

    # 4. Date & period resolution (preserve half-open [start, end_exclusive))
    period_start: str | None = None
    period_end: str | None = None
    comp_start: str | None = None
    comp_end: str | None = None

    def _extract_ordered_months(text: str, default_year: int) -> list[tuple[int, int]]:
        found: list[tuple[int, int]] = []
        seen_spans: list[tuple[int, int]] = []

        def _overlaps(s: int, e: int) -> bool:
            return any(not (e <= rs or s >= re_) for rs, re_ in seen_spans)

        # 1. Explicit YYYY-MM
        for m in _ISO_MONTH_RE.finditer(text):
            ym = (int(m.group(1)), int(m.group(2)))
            if ym not in found:
                found.append(ym)
            seen_spans.append(m.span())
        # 2. Explicit "Month YYYY"
        for m in _MONTH_YEAR_RE.finditer(text):
            if _overlaps(*m.span()):
                continue
            ym = (int(m.group(2)), _MONTH_NAMES[m.group(1).lower()])
            if ym not in found:
                found.append(ym)
            seen_spans.append(m.span())
        # 3. Bare month names (e.g. "Compare September and October 2026")
        bare_year = found[0][0] if found else default_year
        bare_re = re.compile(r"\b(" + "|".join(_MONTH_NAMES.keys()) + r")\b", re.IGNORECASE)
        for m in bare_re.finditer(text):
            if _overlaps(*m.span()):
                continue
            word = m.group(1).lower()
            # Avoid matching modal verb "may" as May unless capitalized or paired with year.
            if word == "may" and m.group(1) != "May":
                continue
            ym = (bare_year, _MONTH_NAMES[word])
            if ym not in found:
                found.append(ym)
            seen_spans.append(m.span())
        return found

    is_compare_cue = any(
        k in lower for k in ("compare", "difference between", " vs ", "vs.", "versus")
    )

    if any(
        p in lower
        for p in (
            "full dataset",
            "all time",
            "entire history",
            "entire dataset",
            "across the dataset",
        )
    ):
        period_start, period_end = "2025-01-01", "2026-11-01"
        notes.append("period:full_dataset")
    elif any(
        p in lower
        for p in ("outside the dataset", "outside dataset", "unavailable", "future month")
    ):
        period_start, period_end = "2026-12-01", "2027-01-01"
        notes.append("period:outside_dataset")
    elif intent != "forecast":
        all_months = _extract_ordered_months(question, ref_date.year)
        if len(all_months) >= 2 and is_compare_cue:
            # Always put the later month as current and the earlier month as comparison.
            m_older, m_newer = sorted(all_months[:2])
            s_cur, e_cur = month_bounds(*m_newer)
            s_prev, e_prev = month_bounds(*m_older)
            period_start, period_end = s_cur.isoformat(), e_cur.isoformat()
            comp_start, comp_end = s_prev.isoformat(), e_prev.isoformat()
            notes.append(f"explicit_dual_compare:{period_start}_vs_{comp_start}")
        elif len(all_months) >= 1:
            s, e = month_bounds(*all_months[0])
            period_start, period_end = s.isoformat(), e.isoformat()

    is_compare_prev = (
        is_compare_cue
        and comp_start is None
        and ("previous month" in lower or "last month" in lower or "prior month" in lower)
    )
    if is_compare_prev:
        if period_start is None:
            if "this month" in lower:
                s, e = month_bounds(ref_date.year, ref_date.month)
                period_start, period_end = s.isoformat(), e.isoformat()
            elif context_enabled and prior.selected_period_start and prior.selected_period_end:
                period_start, period_end = prior.selected_period_start, prior.selected_period_end
                notes.append(f"inherited_period_for_compare:{period_start}..{period_end}")
            else:
                s, e = month_bounds(ref_date.year, ref_date.month)
                period_start, period_end = s.isoformat(), e.isoformat()
        p_date = date.fromisoformat(period_start)
        py, pm = shift_month(p_date.year, p_date.month, -1)
        cs, ce = month_bounds(py, pm)
        comp_start, comp_end = cs.isoformat(), ce.isoformat()
        notes.append(f"comparison_period:{comp_start}..{comp_end}")
    elif period_start is None and intent == "finance":
        if "same period" in lower and context_enabled and prior.selected_period_start:
            period_start, period_end = prior.selected_period_start, prior.selected_period_end
            notes.append("inherited_same_period")
        elif ("previous month" in lower or "last month" in lower):
            anchor = (
                date.fromisoformat(prior.selected_period_start)
                if context_enabled and prior.selected_period_start
                else ref_date
            )
            py, pm = shift_month(anchor.year, anchor.month, -1)
            s, e = month_bounds(py, pm)
            period_start, period_end = s.isoformat(), e.isoformat()
        elif not topic_switched and context_enabled and prior.selected_period_start:
            period_start, period_end = prior.selected_period_start, prior.selected_period_end
            notes.append("inherited_active_period")
        else:
            s, e = month_bounds(ref_date.year, ref_date.month)
            period_start, period_end = s.isoformat(), e.isoformat()

    # 5. Explicit forecast target resolution (fixes AI05 2027-04 vs 2026-11 bug!)
    forecast_target_month: str | None = None
    forecast_horizon = 6
    forecast_scope: Literal["single_month", "horizon", "full_horizon"] = "full_horizon"
    if intent == "forecast" or demand_mode == "forecast":
        if "3 month" in lower or "3-month" in lower:
            forecast_horizon = 3
            forecast_scope = "horizon"
        elif any(
            p in lower
            for p in (
                "next month",
                "next calendar month",
                "next available month",
                "coming month",
            )
        ):
            forecast_target_month = next_calendar_month_str(ref_date)
            forecast_scope = "single_month"
            notes.append(f"forecast_target:next_month->{forecast_target_month}")
        else:
            m_iso = _ISO_MONTH_RE.search(question)
            m_name = _MONTH_YEAR_RE.search(question)
            if m_iso:
                forecast_target_month = f"{m_iso.group(1)}-{m_iso.group(2)}"
                forecast_scope = "single_month"
                notes.append(f"forecast_target:explicit->{forecast_target_month}")
            elif m_name:
                mm = _MONTH_NAMES[m_name.group(1).lower()]
                forecast_target_month = f"{int(m_name.group(2)):04d}-{mm:02d}"
                forecast_scope = "single_month"
                notes.append(f"forecast_target:named->{forecast_target_month}")
            elif (
                context_enabled
                and prior.forecast_target_month
                and not topic_switched
                and "full" not in lower
                and "horizon" not in lower
            ):
                forecast_target_month = prior.forecast_target_month
                forecast_scope = "single_month"
                notes.append(f"forecast_target:inherited->{forecast_target_month}")

    # Topic switch hygiene: do not carry financial period into inventory snapshot intent.
    if intent == "inventory":
        period_start, period_end = None, None

    return ResolvedTurn(
        intent=intent,
        context_enabled=context_enabled,
        context_mode=mode,
        resolved_skus=resolved_skus,
        resolved_supplier_codes=explicit_sups
        or (prior.selected_supplier_codes if context_enabled and doc_follow_up else []),
        resolved_period_start=period_start,
        resolved_period_end=period_end,
        comparison_period_start=comp_start,
        comparison_period_end=comp_end,
        as_of_date=as_of_str,
        forecast_target_month=forecast_target_month,
        forecast_horizon=forecast_horizon,
        forecast_scope=forecast_scope,
        doc_follow_up=doc_follow_up,
        doc_code_filter=doc_code_filter,
        topic_switched=topic_switched,
        demand_mode=demand_mode,
        resolved_notes=notes,
    )


def update_context_from_turn(
    *,
    prior_state: dict[str, Any] | None,
    resolved: ResolvedTurn,
    evidence: list[EvidenceItem],
    conversation_id: str | None = None,
    source_message_id: str | None = None,
) -> dict[str, Any]:
    """Update `ai_conversations.state` strictly from verified retrieved evidence & turn."""
    prior = load_context(prior_state)
    new_skus: list[str] = list(resolved.resolved_skus)
    result_order: list[str] = []
    run_id = prior.forecast_run_id
    doc_code = prior.selected_doc_code
    doc_version = prior.selected_doc_version
    doc_locator = prior.selected_doc_locator

    for ev in evidence:
        if ev.source_module == "supplyiq":
            if isinstance(ev.facts.get("sku"), str):
                sku = str(ev.facts["sku"]).upper()
                if sku not in result_order:
                    result_order.append(sku)
            items = ev.facts.get("items")
            if isinstance(items, list):
                for item in items:
                    if isinstance(item, dict) and isinstance(item.get("sku"), str):
                        sku = str(item["sku"]).upper()
                        if sku not in result_order:
                            result_order.append(sku)
        if ev.source_module == "pulse" and isinstance(ev.facts.get("run_id"), str):
            run_id = str(ev.facts["run_id"])
        if ev.source_module == "documents" and isinstance(ev.facts.get("doc_code"), str):
            doc_code = str(ev.facts["doc_code"])
            if isinstance(ev.facts.get("version"), str):
                doc_version = str(ev.facts["version"])
            if isinstance(ev.facts.get("locator"), str):
                doc_locator = str(ev.facts["locator"])

    if result_order:
        final_skus = result_order
    elif new_skus:
        final_skus = new_skus
    elif not resolved.topic_switched:
        final_skus = prior.selected_skus
    else:
        final_skus = []

    src_msgs = list(prior.source_message_ids)
    if source_message_id:
        src_msgs.append(source_message_id)
    src_msgs = src_msgs[-10:]

    updated = ConversationContext(
        conversation_id=conversation_id or prior.conversation_id,
        last_intent=resolved.intent,
        selected_skus=final_skus,
        selected_supplier_codes=resolved.resolved_supplier_codes or prior.selected_supplier_codes,
        selected_period_start=resolved.resolved_period_start or (
            None if resolved.topic_switched else prior.selected_period_start
        ),
        selected_period_end=resolved.resolved_period_end or (
            None if resolved.topic_switched else prior.selected_period_end
        ),
        as_of_date=resolved.as_of_date,
        forecast_target_month=resolved.forecast_target_month or (
            None if resolved.topic_switched else prior.forecast_target_month
        ),
        forecast_run_id=run_id,
        selected_doc_code=(
            doc_code
            if resolved.intent in ("document", "document_followup")
            else prior.selected_doc_code
        ),
        selected_doc_version=(
            doc_version
            if resolved.intent in ("document", "document_followup")
            else prior.selected_doc_version
        ),
        selected_doc_locator=(
            doc_locator
            if resolved.intent in ("document", "document_followup")
            else prior.selected_doc_locator
        ),
        last_evidence_ids=[ev.evidence_id for ev in evidence][:10],
        previous_result_order=result_order
        or (prior.previous_result_order if not resolved.topic_switched else []),
        source_message_ids=src_msgs,
        last_demand_mode=resolved.demand_mode or (
            None if resolved.topic_switched else prior.last_demand_mode
        ),
    )

    return {
        "context_v1": updated.model_dump(mode="json"),
        "active_period": (
            {"start": updated.selected_period_start, "end": updated.selected_period_end}
            if updated.selected_period_start and updated.selected_period_end
            else None
        ),
        "active_as_of": updated.as_of_date,
        "active_skus": updated.selected_skus,
    }
