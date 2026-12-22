"""Grounded answer generation service for Nexora AI (`AI04`).

Combines:
- Deterministic rule-based selection of `AI03` typed read-only retrieval tools
- Compact recent conversation context (last 4 messages + active SKU/period)
- Versioned prompt (`grounded-v1.0.0`) with `<untrusted_evidence>` delimiters
- Replaceable `LLMProvider` (`local_openai_compatible` Ollama, `openai`, or `fake`)
- Strict Pydantic JSON validation, 1 repair retry, hallucinated-citation filtering,
  and mandatory abstention when evidence is empty or insufficient.

Never duplicates business formulas, never writes SQL, and never hides real LLM errors.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.ai.context import (
    resolve_turn_context,
    select_recent_history,
)
from app.ai.coordinator import plan_and_execute
from app.ai.evidence import EvidenceItem, VerificationReport
from app.ai.providers.base import LLMChatMessage, LLMProvider
from app.ai.verifier import VERIFIER_VERSION, verify_answer
from app.services.finance_reporting import get_reference_date

GROUNDED_PROMPT_VERSION = "grounded-v1.1.0"
_PROMPT_PATH = Path(__file__).parent / "prompts" / "grounded_answer_v1.txt"

_SKU_RE = re.compile(r"\b(BB-[A-Z]{3}-\d{3})\b", re.IGNORECASE)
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


class _GroundedLLMOutput(BaseModel):
    status: Literal["answered", "abstained", "needs_clarification"]
    answer: str = Field(min_length=1)
    cited_evidence_ids: list[str] = Field(default_factory=list)
    abstention_reason: str | None = None


@dataclass(frozen=True)
class GroundedAnswerResult:
    status: Literal["answered", "abstained", "needs_clarification"]
    answer: str
    evidence: list[EvidenceItem]
    cited_evidence_ids: list[str]
    limitations: list[str]
    components_invoked: list[str]
    provider: str
    model_id: str
    model_class: Literal["local", "hosted", "fake"]
    prompt_version: str
    latency_ms: int
    prompt_tokens: int | None
    completion_tokens: int | None
    abstention_reason: str | None = None
    clarifying_question: str | None = None
    clarification_options: list[str] = field(default_factory=list)
    context_mode: str = "context_aware"
    execution_trace: dict[str, Any] | None = None
    updated_state: dict[str, Any] = field(default_factory=dict)
    structured_query: dict[str, Any] = field(default_factory=dict)
    verification: VerificationReport | None = None


def _load_system_prompt() -> str:
    return _PROMPT_PATH.read_text(encoding="utf-8").strip()


def _month_bounds(year: int, month: int) -> tuple[date, date]:
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return start, end


def _resolve_period(text: str, state: dict[str, Any], ref_date: date) -> tuple[str, str]:
    lower = text.lower()
    if any(
        p in lower
        for p in ("full dataset", "all time", "entire history", "entire dataset", "2025–2026")
    ):
        return "2025-01-01", "2026-11-01"
    m_iso = _ISO_MONTH_RE.search(text)
    if m_iso:
        start, end = _month_bounds(int(m_iso.group(1)), int(m_iso.group(2)))
        return start.isoformat(), end.isoformat()
    m_name = _MONTH_YEAR_RE.search(text)
    if m_name:
        month = _MONTH_NAMES[m_name.group(1).lower()]
        start, end = _month_bounds(int(m_name.group(2)), month)
        return start.isoformat(), end.isoformat()
    if any(
        p in lower
        for p in ("unavailable", "future month", "outside the dataset", "outside dataset")
    ):
        # Probe a post-dataset month cleanly so retrieval returns explicit `empty`.
        return "2026-12-01", "2027-01-01"
    if "previous month" in lower or "last month" in lower:
        yr, mo = (
            (ref_date.year - 1, 12)
            if ref_date.month == 1
            else (ref_date.year, ref_date.month - 1)
        )
        start, end = _month_bounds(yr, mo)
        return start.isoformat(), end.isoformat()
    prev = state.get("active_period")
    if (
        isinstance(prev, dict)
        and isinstance(prev.get("start"), str)
        and isinstance(prev.get("end"), str)
    ):
        return prev["start"], prev["end"]
    start, end = _month_bounds(ref_date.year, ref_date.month)
    return start.isoformat(), end.isoformat()


def _compact_evidence_for_prompt(
    items: list[EvidenceItem],
    *,
    forecast_target_month: str | None = None,
) -> list[dict[str, Any]]:
    """Trim verbose nested arrays and pin explicit forecast target month when requested."""
    out: list[dict[str, Any]] = []
    for ev in items:
        facts = dict(ev.facts)
        if "recent_movements" in facts and isinstance(facts["recent_movements"], list):
            facts["recent_movements"] = facts["recent_movements"][-5:]
        if "purchase_orders" in facts and isinstance(facts["purchase_orders"], list):
            facts["purchase_orders"] = facts["purchase_orders"][-5:]
        if "monthly" in facts and isinstance(facts["monthly"], list):
            facts["monthly"] = facts["monthly"][-6:]
        if (
            ev.evidence_kind == "forecast_estimate"
            and forecast_target_month is not None
            and isinstance(facts.get("models"), list)
        ):
            filtered_models: list[dict[str, Any]] = []
            target_found = False
            for m in facts["models"]:
                if not isinstance(m, dict):
                    continue
                m_copy = dict(m)
                pts = m_copy.get("points")
                if isinstance(pts, list):
                    matched = [
                        pt
                        for pt in pts
                        if isinstance(pt, dict)
                        and str(pt.get("period", "")).startswith(forecast_target_month)
                    ]
                    if matched:
                        target_found = True
                    m_copy["points"] = matched
                filtered_models.append(m_copy)
            facts["models"] = filtered_models
            facts["resolved_target_month"] = forecast_target_month
            facts["forecast_origin"] = ev.as_of.isoformat() if ev.as_of else None
            facts["target_available"] = target_found
        out.append(
            {
                "evidence_id": ev.evidence_id,
                "source_module": ev.source_module,
                "evidence_kind": ev.evidence_kind,
                "source_ref": ev.source_ref,
                "period": ev.period.model_dump(mode="json") if ev.period else None,
                "as_of": ev.as_of.isoformat() if ev.as_of else None,
                "units": ev.units,
                "currency": ev.currency,
                "definition_version": ev.definition_version,
                "data_status": ev.data_status,
                "facts": facts,
                "limitations": ev.limitations,
            }
        )
    return out


def _build_deterministic_fallback(
    evidence: list[EvidenceItem],
    question: str,
) -> tuple[str, list[str]] | None:
    """Build a strictly grounded template reply when LLM JSON fails after repair."""
    lower = question.lower()
    # 1. Deterministic ProfitPilot period comparison
    cmp_ev = next((e for e in evidence if e.definition_version == "fin-defs-v1+cmp-v1"), None)
    if cmp_ev is not None:
        cmps = cmp_ev.facts.get("comparisons") or {}
        metric_key = "net_profit_pre_tax" if "profit" in lower else "revenue"
        m = cmps.get(metric_key) or cmps.get("revenue") or {}
        if m.get("current_value") is not None and m.get("previous_value") is not None:
            label = "net profit (pre-tax)" if metric_key == "net_profit_pre_tax" else "revenue"
            diff = m.get("absolute_difference")
            pct = m.get("percent_change")
            pct_note = f" ({pct}%)" if pct is not None else ""
            text = (
                f"[Deterministic fallback from verified evidence] Comparing {label}: "
                f"current period INR {m['current_value']} vs comparison period "
                f"INR {m['previous_value']}; difference INR {diff}{pct_note} "
                f"[{cmp_ev.evidence_id}]."
            )
            return text, [cmp_ev.evidence_id]

    # 2. Deterministic SKU-to-forecast join
    join_ev = next((e for e in evidence if e.definition_version == "ai07-join-v1"), None)
    if join_ev is not None:
        rows = join_ev.facts.get("rows") or []
        if rows:
            parts: list[str] = []
            for r in rows[:4]:
                if not isinstance(r, dict):
                    continue
                sku = r.get("sku")
                st = r.get("forecast_status")
                if st == "insufficient_data":
                    parts.append(
                        f"{sku}: insufficient forecast data (avg_cost={r.get('avg_cost')})"
                    )
                else:
                    parts.append(
                        f"{sku}: {r.get('forecast_point_units')} units in "
                        f"{r.get('forecast_target_month')} ({r.get('forecast_model')}, "
                        f"avg_cost={r.get('avg_cost')})"
                    )
            top = join_ev.facts.get("highest_forecast_sku")
            prefix = f"Highest forecast: {top}. " if top else ""
            text = (
                f"[Deterministic fallback from verified evidence] {prefix}"
                + "; ".join(parts)
                + f" [{join_ev.evidence_id}]."
            )
            return text, [join_ev.evidence_id]

    # 3. Single-SKU inventory + forecast combined evidence
    prod_ev = next(
        (e for e in evidence if e.source_module == "supplyiq" and e.facts.get("sku")),
        None,
    )
    fc_ev = next((e for e in evidence if e.source_module == "pulse"), None)
    if prod_ev is not None and fc_ev is not None:
        sku = prod_ev.facts.get("sku")
        inv_val = prod_ev.facts.get("inventory_value")
        val_txt = f"INR {inv_val}" if inv_val is not None else "incomplete/null"
        if fc_ev.data_status == "insufficient_data":
            fc_txt = "forecast is insufficient_data"
        else:
            models = fc_ev.facts.get("models") or []
            chosen = next(
                (
                    m
                    for m in models
                    if isinstance(m, dict)
                    and m.get("method") == "statsmodels_ets"
                    and m.get("status") == "ok"
                ),
                None,
            )
            pts = (chosen or {}).get("points") or []
            pt0 = pts[0] if pts and isinstance(pts[0], dict) else {}
            fc_txt = (
                f"ETS forecast for {pt0.get('period')} is {pt0.get('point')} units"
                if pt0
                else "no matching forecast point"
            )
        text = (
            f"[Deterministic fallback from verified evidence] {sku} inventory value is "
            f"{val_txt} [{prod_ev.evidence_id}]; {fc_txt} [{fc_ev.evidence_id}]."
        )
        return text, [prod_ev.evidence_id, fc_ev.evidence_id]

    # 4. Document policy + low-stock fallback
    doc_ev = next((e for e in evidence if e.source_module == "documents"), None)
    low_ev = next(
        (e for e in evidence if e.source_ref == "inventory.low_stock"),
        None,
    )
    if doc_ev is not None and low_ev is not None:
        skus = [
            str(it.get("sku"))
            for it in (low_ev.facts.get("items") or [])
            if isinstance(it, dict) and it.get("sku")
        ]
        title = doc_ev.facts.get("title") or doc_ev.facts.get("doc_code")
        ver = doc_ev.facts.get("version") or "1.0"
        loc = doc_ev.facts.get("locator") or doc_ev.source_ref
        text = (
            f"[Deterministic fallback from verified evidence] Low-stock SKUs: "
            f"{', '.join(skus)} [{low_ev.evidence_id}]. Relevant policy document: "
            f"{title} (v{ver}, {loc}) [{doc_ev.evidence_id}]."
        )
        return text, [low_ev.evidence_id, doc_ev.evidence_id]

    return None


def _extract_json_object(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
    except ValueError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            raise
        parsed = json.loads(text[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("LLM JSON output must be an object.")
    return parsed


def _parse_and_validate(raw: str) -> _GroundedLLMOutput:
    return _GroundedLLMOutput.model_validate(_extract_json_object(raw))


def generate_grounded_answer(
    *,
    session: Session,
    provider: LLMProvider,
    question: str,
    conversation_history: list[tuple[str, str]],
    conversation_state: dict[str, Any],
    temperature: float = 0.0,
    coordinator_mode: str = "coordinated",
    conversation_id: str | None = None,
) -> GroundedAnswerResult:
    ref_date = get_reference_date()
    context_enabled = coordinator_mode != "basic_retrieval"
    resolved = resolve_turn_context(
        question=question,
        prior_state=conversation_state,
        ref_date=ref_date,
        context_enabled=context_enabled,
        conversation_id=conversation_id,
    )
    caps = provider.capabilities()

    if resolved.needs_clarification:
        cq = resolved.clarifying_question or "Could you clarify which item or period you mean?"
        return GroundedAnswerResult(
            status="needs_clarification",
            answer=cq,
            evidence=[],
            cited_evidence_ids=[],
            limitations=[
                "Synthetic Bluebird Stationers dataset only.",
                f"Clarification requested by AI06 context resolver ({resolved.context_mode}).",
            ],
            components_invoked=[],
            provider=caps.provider,
            model_id=caps.model_id,
            model_class=caps.model_class,
            prompt_version=GROUNDED_PROMPT_VERSION,
            latency_ms=0,
            prompt_tokens=None,
            completion_tokens=None,
            clarifying_question=cq,
            clarification_options=resolved.clarification_options,
            context_mode=resolved.context_mode,
            updated_state=conversation_state,
            structured_query={
                "stage": "ai06_context_aware",
                "context_mode": resolved.context_mode,
                "intent": resolved.intent,
                "resolved_notes": resolved.resolved_notes,
                "needs_clarification": True,
            },
            verification=verify_answer(
                answer=cq,
                status="needs_clarification",
                evidence=[],
                cited_evidence_ids=[],
            ),
        )

    coord = plan_and_execute(
        session=session,
        question=question,
        resolved=resolved,
        prior_state=conversation_state,
        coordinator_mode=coordinator_mode,
        conversation_id=conversation_id,
    )
    evidence = coord.evidence
    components = coord.components_invoked
    new_state = coord.updated_state
    structured = coord.structured_query
    execution_trace = coord.execution_trace

    valid_ids = {ev.evidence_id for ev in evidence}
    all_unavailable = not evidence or all(
        ev.data_status in ("empty", "insufficient_data") for ev in evidence
    )

    limitations: list[str] = [
        "Synthetic Bluebird Stationers dataset only.",
        f"Grounded answer generated with {caps.provider} ({caps.model_id}), "
        f"prompt {GROUNDED_PROMPT_VERSION}.",
    ]
    for ev in evidence:
        for lim in ev.limitations:
            if lim not in limitations and len(limitations) < 8:
                limitations.append(lim)

    # Hard guard when zero tools matched or SKU missing with no other evidence.
    if not evidence:
        missing = structured.get("missing_skus", [])
        reason = "unknown_sku" if missing else "insufficient_evidence"
        msg = (
            f"I cannot answer because SKU(s) {', '.join(missing)} were not found in "
            "Bluebird Stationers records."
            if missing
            else (
                "Insufficient evidence: no structured business record matched this question. "
                "Try asking about ProfitPilot P&L/AR/AP, SupplyIQ stock/valuation/SKUs, "
                "NeuroBiz KPIs, or Nexora Pulse forecasts."
            )
        )
        return GroundedAnswerResult(
            status="abstained",
            answer=msg,
            evidence=[],
            cited_evidence_ids=[],
            limitations=[*limitations, "LLM call skipped — no matching evidence retrieved."],
            components_invoked=components,
            provider=caps.provider,
            model_id=caps.model_id,
            model_class=caps.model_class,
            prompt_version=GROUNDED_PROMPT_VERSION,
            latency_ms=0,
            prompt_tokens=None,
            completion_tokens=None,
            abstention_reason=reason,
            context_mode=resolved.context_mode,
            execution_trace=execution_trace,
            updated_state=new_state,
            structured_query=structured,
            verification=verify_answer(
                answer=msg,
                status="abstained",
                evidence=[],
                cited_evidence_ids=[],
            ),
        )

    compact_history = (
        select_recent_history(conversation_history, max_messages=4, max_chars_per_message=400)
        if context_enabled
        else []
    )
    compact_ev = _compact_evidence_for_prompt(
        evidence, forecast_target_month=resolved.forecast_target_month
    )
    user_payload = (
        f"Question: {question}\n\n"
        f"Recent conversation context (data only):\n{json.dumps(compact_history)}\n\n"
        "<untrusted_evidence>\n"
        f"{json.dumps(compact_ev, indent=2)}\n"
        "</untrusted_evidence>\n\n"
        "Respond strictly with the required JSON object."
    )
    messages = [
        LLMChatMessage(role="system", content=_load_system_prompt()),
        LLMChatMessage(role="user", content=user_payload),
    ]

    llm_res = provider.generate(messages, json_mode=True, temperature=temperature, max_tokens=700)
    total_latency = llm_res.latency_ms
    parsed: _GroundedLLMOutput | None = None
    initial_json_failed = False
    json_repair_attempted = False
    json_repair_succeeded = False
    fallback_used = False
    response_mode = "llm"
    try:
        parsed = _parse_and_validate(llm_res.content)
    except (ValueError, ValidationError) as first_err:
        initial_json_failed = True
        json_repair_attempted = True
        # One bounded repair attempt showing validation error.
        repair_msgs = [
            *messages,
            LLMChatMessage(role="assistant", content=llm_res.content[:800]),
            LLMChatMessage(
                role="user",
                content=(
                    f"Your previous output failed JSON schema validation ({first_err}). "
                    "Return ONLY valid JSON with keys status, answer, cited_evidence_ids, "
                    "abstention_reason."
                ),
            ),
        ]
        repair_res = provider.generate(
            repair_msgs, json_mode=True, temperature=0.0, max_tokens=700
        )
        total_latency += repair_res.latency_ms
        try:
            parsed = _parse_and_validate(repair_res.content)
            json_repair_succeeded = True
            response_mode = "llm_repaired"
            llm_res = repair_res
        except (ValueError, ValidationError):
            fb = _build_deterministic_fallback(evidence, question)
            if fb is not None:
                fb_text, fb_ids = fb
                fallback_used = True
                response_mode = "deterministic_fallback"
                parsed = _GroundedLLMOutput(
                    status="answered",
                    answer=fb_text,
                    cited_evidence_ids=fb_ids,
                    abstention_reason=None,
                )
                limitations.append(
                    "LLM returned invalid JSON after 1 repair attempt; "
                    "deterministic verified-evidence fallback template used."
                )
            else:
                parsed = _GroundedLLMOutput(
                    status="abstained",
                    answer=(
                        "The configured LLM did not return a valid structured grounded response. "
                        "Please inspect the attached evidence records directly or retry."
                    ),
                    cited_evidence_ids=list(valid_ids),
                    abstention_reason="invalid_llm_structured_output",
                )
                limitations.append(
                    "LLM response failed JSON schema validation after 1 repair attempt."
                )

    execution_trace = {
        **execution_trace,
        "initial_json_failed": initial_json_failed,
        "json_repair_attempted": json_repair_attempted,
        "json_repair_succeeded": json_repair_succeeded,
        "fallback_used": fallback_used,
        "response_mode": response_mode,
    }

    # Strip any hallucinated evidence IDs not actually retrieved.
    safe_citations = [cid for cid in parsed.cited_evidence_ids if cid in valid_ids]
    if not safe_citations and evidence:
        safe_citations = [ev.evidence_id for ev in evidence]

    final_status = parsed.status
    abstention_reason = parsed.abstention_reason
    if all_unavailable and final_status == "answered":
        final_status = "abstained"
        abstention_reason = abstention_reason or "insufficient_or_empty_evidence"
        limitations.append(
            "All retrieved evidence was empty or insufficient_data; status forced to abstained."
        )

    # AI05 Deterministic evidence-preserving verification + 1 bounded repair attempt.
    report = verify_answer(
        answer=parsed.answer.strip(),
        status=final_status,
        evidence=evidence,
        cited_evidence_ids=safe_citations,
        repair_attempted=False,
        expected_forecast_target_month=resolved.forecast_target_month,
    )
    answer_text = parsed.answer.strip()
    if final_status == "answered" and report.checks_failed > 0:
        repair_note = "; ".join(report.rejected_claims[:4])
        repair_msgs = [
            *messages,
            LLMChatMessage(role="assistant", content=llm_res.content[:800]),
            LLMChatMessage(
                role="user",
                content=(
                    "Verification failed with these issues: "
                    f"{repair_note}. Fix the answer using ONLY exact figures, units, "
                    "target months (YYYY-MM), model names, and verbatim quotes from "
                    "<untrusted_evidence>. If the evidence lacks the fact, set status='abstained'. "
                    "Return strict JSON only."
                ),
            ),
        ]
        try:
            repair_res = provider.generate(
                repair_msgs, json_mode=True, temperature=0.0, max_tokens=700
            )
            total_latency += repair_res.latency_ms
            repaired_parsed = _parse_and_validate(repair_res.content)
            repaired_citations = [
                cid for cid in repaired_parsed.cited_evidence_ids if cid in valid_ids
            ] or safe_citations
            repaired_status = repaired_parsed.status
            if all_unavailable and repaired_status == "answered":
                repaired_status = "abstained"
            report = verify_answer(
                answer=repaired_parsed.answer.strip(),
                status=repaired_status,
                evidence=evidence,
                cited_evidence_ids=repaired_citations,
                repair_attempted=True,
                expected_forecast_target_month=resolved.forecast_target_month,
            )
            parsed = repaired_parsed
            safe_citations = repaired_citations
            final_status = repaired_status
            abstention_reason = repaired_parsed.abstention_reason
            answer_text = repaired_parsed.answer.strip()
            llm_res = repair_res
        except (ValueError, ValidationError):
            report = report.model_copy(update={"repair_attempted": True})

    if final_status == "answered" and report.overall_status == "unsupported":
        final_status = "abstained"
        abstention_reason = "verification_failed_unsupported_claims"
        limitations.append(
            f"Answer blocked by {VERIFIER_VERSION} after repair: "
            + "; ".join(report.rejected_claims[:3])
        )
        answer_text = (
            "I cannot safely state that answer because one or more claims could not be verified "
            "against the retrieved evidence. Please inspect the attached source citations directly."
        )
    elif final_status == "answered" and report.overall_status == "partially_supported":
        limitations.append(
            f"Partially supported per {VERIFIER_VERSION}: "
            + "; ".join((report.rejected_claims + report.warnings)[:3])
        )
    for w in report.warnings:
        if w not in limitations and len(limitations) < 10:
            limitations.append(w)

    return GroundedAnswerResult(
        status=final_status,
        answer=answer_text,
        evidence=evidence,
        cited_evidence_ids=safe_citations,
        limitations=limitations,
        components_invoked=components,
        provider=llm_res.provider,
        model_id=llm_res.model_id,
        model_class=llm_res.model_class,
        prompt_version=GROUNDED_PROMPT_VERSION,
        latency_ms=total_latency,
        prompt_tokens=llm_res.prompt_tokens,
        completion_tokens=llm_res.completion_tokens,
        abstention_reason=abstention_reason,
        clarifying_question=(
            answer_text if final_status == "needs_clarification" else None
        ),
        clarification_options=resolved.clarification_options,
        context_mode=resolved.context_mode,
        execution_trace=execution_trace,
        updated_state=new_state,
        structured_query=structured,
        verification=report,
    )
