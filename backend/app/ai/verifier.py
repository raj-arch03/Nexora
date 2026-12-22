"""Deterministic evidence-preserving answer verification engine (`AI05`).

Verifies candidate Nexora AI answers against retrieved `EvidenceItem` objects without
relying on LLM self-assessment for arithmetic, dates, currencies, forecast metadata,
or citation validity.

What is verified deterministically:
- Evidence ID resolution (unknown citation IDs are rejected).
- Decimal currency amounts, quantities, and percentages (documented display rounding only).
- Non-INR currency mentions when evidence is INR.
- Reporting period / month alignment (e.g., October 2026 vs full 22-month dataset).
- Missing/null values never asserted as zero (e.g., BB-SPC-021 incomplete cost).
- Forecast target month, model name, units, prediction interval, and `insufficient_data`.
- Document version mentions and exact quoted substrings (>= 12 chars).

Known limitation (documented honestly):
- Paraphrased document claims cannot be proven entailed by deterministic rules alone; they
  are marked with a limitation note stating only identifiers, versions, and exact quotes
  were deterministically verified.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from app.ai.evidence import (
    ClaimCategory,
    ClaimSupport,
    EvidenceItem,
    VerificationReport,
    VerificationStatus,
    VerifiedClaim,
)

VERIFIER_VERSION = "verifier-v1.0.0"

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\[₹\"'])|\n+")
_EV_ID_RE = re.compile(r"\bev_[0-9a-f]{12}\b")
_INR_AMOUNT_RE = re.compile(
    r"(?<!\w)(-?\s*(?:INR|Rs\.?|₹)\s*-?\s*\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|"
    r"-?\s*(?:INR|Rs\.?|₹)\s*-?\s*\d+(?:\.\d+)?)",
    re.IGNORECASE,
)
_FOREIGN_CURRENCY_RE = re.compile(r"(?:\$|€|£|\b(?:USD|EUR|GBP|YEN|JPY)\b)", re.IGNORECASE)
_PERCENT_RE = re.compile(r"(-?\d+(?:\.\d+)?)\s*%")
_QTY_RE = re.compile(r"\b(\d+(?:\.\d{1,3})?)\s*(?:units?|pcs?|boxes?|packs?)\b", re.IGNORECASE)
_ISO_MONTH_RE = re.compile(r"\b(20\d{2})-(0[1-9]|1[0-2])\b")
_VERSION_RE = re.compile(r"\bv(\d+\.\d+(?:\.\d+)?)\b", re.IGNORECASE)
_QUOTE_RE = re.compile(r"\"([^\"]{12,240})\"")
_SKU_RE = re.compile(r"\b(BB-[A-Z]{3}-\d{3})\b", re.IGNORECASE)

_MONTH_NAMES: dict[str, str] = {
    "january": "01",
    "jan": "01",
    "february": "02",
    "feb": "02",
    "march": "03",
    "mar": "03",
    "april": "04",
    "apr": "04",
    "may": "05",
    "june": "06",
    "jun": "06",
    "july": "07",
    "jul": "07",
    "august": "08",
    "aug": "08",
    "september": "09",
    "sep": "09",
    "sept": "09",
    "october": "10",
    "oct": "10",
    "november": "11",
    "nov": "11",
    "december": "12",
    "dec": "12",
}
_MONTH_YEAR_RE = re.compile(
    r"\b(" + "|".join(_MONTH_NAMES.keys()) + r")\s+(20\d{2})\b",
    re.IGNORECASE,
)

MONEY_TOLERANCE = Decimal("0.01")
QTY_TOLERANCE = Decimal("0.001")
PCT_TOLERANCE = Decimal("0.1")


def _to_decimal(val: Any) -> Decimal | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int | float | Decimal):
        try:
            return Decimal(str(val))
        except InvalidOperation:
            return None
    if isinstance(val, str):
        cleaned = (
            val.strip()
            .replace(",", "")
            .replace("₹", "")
            .replace("INR", "")
            .replace("inr", "")
            .replace("Rs.", "")
            .replace("rs.", "")
            .replace(" ", "")
        )
        if not cleaned or not re.fullmatch(r"-?\d+(?:\.\d+)?", cleaned):
            return None
        try:
            return Decimal(cleaned)
        except InvalidOperation:
            return None
    return None


def _collect_decimals(obj: Any, out: list[Decimal]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            # Record interval level (e.g. lower_80 / upper_80 -> 80) when present.
            if isinstance(k, str):
                m_lvl = re.search(r"(?:lower|upper)_(\d{2})$", k)
                if m_lvl:
                    out.append(Decimal(m_lvl.group(1)))
            _collect_decimals(v, out)
    elif isinstance(obj, list):
        for item in obj:
            _collect_decimals(item, out)
    else:
        d = _to_decimal(obj)
        if d is not None:
            out.append(d)


def _extract_decimals_from_text_numbers(text: str) -> list[Decimal]:
    vals: list[Decimal] = []
    for raw in re.findall(r"-?\d[\d,]*(?:\.\d+)?", text):
        d = _to_decimal(raw)
        if d is not None:
            vals.append(d)
    return vals


def _has_matching_decimal(target: Decimal, pool: list[Decimal], tol: Decimal) -> bool:
    for candidate in pool:
        if abs(target - candidate) <= tol:
            return True
    return False


def _extract_months(text: str) -> set[str]:
    months: set[str] = set()
    for m in _ISO_MONTH_RE.finditer(text):
        months.add(f"{m.group(1)}-{m.group(2)}")
    for m in _MONTH_YEAR_RE.finditer(text):
        mm = _MONTH_NAMES[m.group(1).lower()]
        months.add(f"{m.group(2)}-{mm}")
    return months


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _split_claims(answer: str) -> list[str]:
    parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(answer.strip()) if p.strip()]
    return parts if parts else ([answer.strip()] if answer.strip() else [])


def _classify_claim(text: str, linked_ev: list[EvidenceItem]) -> ClaimCategory:
    lower = text.lower()
    if any(
        p in lower
        for p in (
            "insufficient",
            "not recorded",
            "not available",
            "no data",
            "cannot determine",
            "cannot answer",
            "missing",
            "unavailable",
        )
    ):
        return "missing_information"
    if any(ev.evidence_kind == "forecast_estimate" for ev in linked_ev) or any(
        k in lower
        for k in ("forecast", "predicted", "prediction interval", "ets", "seasonal naive")
    ):
        return "forecast"
    if any(ev.evidence_kind == "document_passage" for ev in linked_ev) or any(
        k in lower
        for k in ("policy", "agreement", "payment term", "approval", "doc-", "returns policy")
    ):
        return "document_fact"
    if any(ev.source_module == "supplyiq" for ev in linked_ev) or any(
        k in lower for k in ("stock", "valuation", "reorder", "stockout", "dead stock", "avg cost")
    ):
        return "inventory_fact"
    if any(
        ev.source_module in ("profitpilot", "neurobiz") for ev in linked_ev
    ) or any(
        k in lower
        for k in ("revenue", "profit", "expense", "cogs", "margin", "receivable", "payable", "cash")
    ):
        return "financial_fact"
    return "interpretation"


def _collect_months_from_obj(obj: Any, months: set[str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and k in (
                "target_month",
                "period",
                "ds",
                "month",
                "date",
                "forecast_month",
                "data_from",
                "data_through",
            ):
                months.update(_extract_months(v))
            else:
                _collect_months_from_obj(v, months)
    elif isinstance(obj, list):
        for item in obj:
            _collect_months_from_obj(item, months)


def _allowed_months_for_evidence(ev: EvidenceItem) -> set[str]:
    months: set[str] = set()
    if ev.period is not None:
        cur_y, cur_m = ev.period.start.year, ev.period.start.month
        end_y, end_m = ev.period.end_exclusive.year, ev.period.end_exclusive.month
        guard = 0
        while (cur_y, cur_m) < (end_y, end_m) and guard < 60:
            months.add(f"{cur_y:04d}-{cur_m:02d}")
            if cur_m == 12:
                cur_y += 1
                cur_m = 1
            else:
                cur_m += 1
            guard += 1
    if ev.as_of is not None:
        months.add(f"{ev.as_of.year:04d}-{ev.as_of.month:02d}")
    _collect_months_from_obj(ev.facts, months)
    return months


def _collect_null_fields(ev: EvidenceItem) -> set[str]:
    nulls: set[str] = set()
    for k, v in ev.facts.items():
        if v is None:
            nulls.add(k)
    return nulls


def _verify_single_claim(
    *,
    idx: int,
    text: str,
    evidence_by_id: dict[str, EvidenceItem],
    all_evidence: list[EvidenceItem],
    declared_cited_ids: list[str],
) -> tuple[VerifiedClaim, int, int, int, list[str]]:
    """Verify one extracted claim sentence. Returns (claim, run, passed, failed, warnings)."""
    runs = 0
    passed = 0
    failed = 0
    warnings: list[str] = []
    reasons: list[str] = []

    inline_ids = _EV_ID_RE.findall(text)
    unknown_ids = [cid for cid in inline_ids if cid not in evidence_by_id]
    if unknown_ids:
        runs += 1
        failed += 1
        reasons.append(f"unknown_citation_id:{','.join(sorted(set(unknown_ids)))}")

    resolved_ids = [cid for cid in inline_ids if cid in evidence_by_id]
    if not resolved_ids:
        # Fall back to message-level valid cited IDs if sentence omitted inline brackets.
        resolved_ids = [cid for cid in declared_cited_ids if cid in evidence_by_id]

    linked_ev = [evidence_by_id[cid] for cid in resolved_ids] if resolved_ids else all_evidence
    category = _classify_claim(text, linked_ev)

    # Check if there is NO evidence at all for a factual claim.
    if not linked_ev and category in (
        "financial_fact",
        "inventory_fact",
        "forecast",
        "document_fact",
    ):
        runs += 1
        failed += 1
        reasons.append("no_supporting_evidence")
        return (
            VerifiedClaim(
                claim_index=idx,
                claim_text=text,
                category=category,
                support="no_support",
                verification_status="unsupported",
                evidence_ids=[],
                numeric_check_passed=False,
                reason="; ".join(reasons),
                verifier_version=VERIFIER_VERSION,
            ),
            runs,
            passed,
            failed,
            warnings,
        )

    # Build numeric & passage pools from linked evidence.
    num_pool: list[Decimal] = []
    passage_blobs: list[str] = []
    doc_versions: set[str] = set()
    allowed_months: set[str] = set()
    has_inr_evidence = False
    for ev in linked_ev:
        _collect_decimals(ev.facts, num_pool)
        allowed_months.update(_allowed_months_for_evidence(ev))
        if ev.currency == "INR":
            has_inr_evidence = True
        if ev.evidence_kind == "document_passage":
            passage = str(ev.facts.get("passage") or "")
            passage_blobs.append(_normalize_ws(passage))
            num_pool.extend(_extract_decimals_from_text_numbers(passage))
            allowed_months.update(_extract_months(passage))
            ver = ev.facts.get("version")
            if isinstance(ver, str) and ver.strip():
                doc_versions.add(ver.strip())

    # 1. Foreign currency check when evidence is INR.
    if has_inr_evidence and _FOREIGN_CURRENCY_RE.search(text):
        runs += 1
        failed += 1
        reasons.append("unexpected_currency_symbol_or_code")

    # 2. INR monetary amount verification (Decimal, display rounding tolerance 0.01).
    numeric_ok: bool | None = None
    for m in _INR_AMOUNT_RE.finditer(text):
        amt = _to_decimal(m.group(1))
        if amt is None:
            continue
        runs += 1
        numeric_ok = True if numeric_ok is None else numeric_ok
        # Also detect negative sign placed before currency symbol e.g. "-₹49,158.01".
        if _has_matching_decimal(amt, num_pool, MONEY_TOLERANCE):
            passed += 1
        else:
            # Also check exact magnitude if evidence stores positive loss vs negative net profit.
            failed += 1
            numeric_ok = False
            reasons.append(f"unverified_amount:{amt}")

    # 3. Quantity verification.
    if category == "inventory_fact":
        for m in _QTY_RE.finditer(text):
            qty = _to_decimal(m.group(1))
            if qty is None:
                continue
            runs += 1
            if _has_matching_decimal(qty, num_pool, QTY_TOLERANCE):
                passed += 1
                numeric_ok = True if numeric_ok is None else numeric_ok
            else:
                failed += 1
                numeric_ok = False
                reasons.append(f"unverified_quantity:{qty}")

    # 4. Percentage verification (only when numeric facts exist).
    if num_pool:
        for m in _PERCENT_RE.finditer(text):
            pct = _to_decimal(m.group(1))
            if pct is None:
                continue
            runs += 1
            # Match either percentage points (28.1) or ratio (0.281 * 100).
            pct_matched = _has_matching_decimal(
                pct, num_pool, PCT_TOLERANCE
            ) or _has_matching_decimal(pct / Decimal("100"), num_pool, Decimal("0.001"))
            if pct_matched:
                passed += 1
                numeric_ok = True if numeric_ok is None else numeric_ok
            else:
                failed += 1
                numeric_ok = False
                reasons.append(f"unverified_percentage:{pct}%")

    # 5. Missing/null cost guard: never treat null valuation/cost as zero.
    lower = text.lower()
    if category == "inventory_fact":
        for ev in linked_ev:
            null_keys = _collect_null_fields(ev)
            if (
                (
                    "avg_cost" in null_keys
                    or "inventory_value" in null_keys
                    or "complete_valuation" in null_keys
                )
                and any(
                    p in lower
                    for p in ("is 0", "is ₹0", "is inr 0", "equals 0", "= 0", "zero value")
                )
                and "not zero" not in lower
                and "never" not in lower
            ):
                runs += 1
                failed += 1
                numeric_ok = False
                reasons.append("missing_value_treated_as_zero")

    # 6. Period / target month alignment.
    mentioned_months = _extract_months(text)
    if mentioned_months and allowed_months and category in ("financial_fact", "forecast"):
        runs += 1
        disallowed = sorted(mentioned_months - allowed_months)
        if disallowed:
            failed += 1
            reasons.append(f"period_or_month_mismatch:{','.join(disallowed)}")
        else:
            passed += 1

    # 7. Document checks: version & exact quotations.
    if category == "document_fact" and passage_blobs:
        for m in _VERSION_RE.finditer(text):
            cited_ver = m.group(1)
            runs += 1
            if doc_versions and cited_ver not in doc_versions:
                # Normalize "1.0" vs "1.0.0" only if exact match fails? Keep strict!
                failed += 1
                reasons.append(f"document_version_mismatch:v{cited_ver}")
            else:
                passed += 1

        joined_passages = " ".join(passage_blobs)
        for m in _QUOTE_RE.finditer(text):
            quote = _normalize_ws(m.group(1))
            runs += 1
            if quote in joined_passages:
                passed += 1
            else:
                failed += 1
                reasons.append("unsupported_quotation")

        warnings.append(
            "Document paraphrasing cannot be fully verified by deterministic rules; "
            "only IDs, versions, numbers, and exact quotes are checked."
        )

    # 8. Forecast checks: insufficient_data & metadata completeness.
    if category == "forecast":
        for ev in linked_ev:
            if ev.evidence_kind != "forecast_estimate":
                continue
            if ev.data_status == "insufficient_data":
                # Must not invent numeric forecast predictions.
                has_pred_amt = bool(_INR_AMOUNT_RE.search(text) or _QTY_RE.search(text))
                if has_pred_amt and "insufficient" not in lower:
                    runs += 1
                    failed += 1
                    reasons.append("forecast_value_claimed_for_insufficient_data")
            elif ev.data_status == "ok":
                if _INR_AMOUNT_RE.search(text) or _QTY_RE.search(text):
                    if not mentioned_months:
                        runs += 1
                        failed += 1
                        reasons.append("forecast_missing_target_month")

    # Determine claim support & verification status.
    support: ClaimSupport
    v_status: VerificationStatus
    if failed > 0:
        support = "no_support"
        v_status = "unsupported"
    elif category == "missing_information":
        support = "direct"
        v_status = "abstained"
    elif category == "interpretation":
        support = "direct" if resolved_ids else "no_support"
        v_status = "not_verifiable"
    elif category == "document_fact":
        support = "direct"
        v_status = "verified" if passed > 0 else "partially_supported"
    else:
        support = "computed" if numeric_ok else "direct"
        v_status = "verified"

    return (
        VerifiedClaim(
            claim_index=idx,
            claim_text=text,
            category=category,
            support=support,
            verification_status=v_status,
            evidence_ids=sorted(set(resolved_ids)),
            numeric_check_passed=numeric_ok,
            reason="; ".join(reasons) if reasons else None,
            verifier_version=VERIFIER_VERSION,
        ),
        runs,
        passed,
        failed,
        warnings,
    )


def verify_answer(
    *,
    answer: str,
    status: Literal["answered", "abstained", "needs_clarification"],
    evidence: list[EvidenceItem],
    cited_evidence_ids: list[str],
    repair_attempted: bool = False,
    expected_forecast_target_month: str | None = None,
) -> VerificationReport:
    """Verify a candidate answer and all extracted claims against retrieved evidence."""
    evidence_by_id = {ev.evidence_id: ev for ev in evidence}
    sentences = _split_claims(answer)

    claims: list[VerifiedClaim] = []
    rejected: list[str] = []
    warnings: list[str] = []
    total_run = 0
    total_passed = 0
    total_failed = 0

    for idx, sentence in enumerate(sentences):
        claim, r_cnt, p_cnt, f_cnt, w_list = _verify_single_claim(
            idx=idx,
            text=sentence,
            evidence_by_id=evidence_by_id,
            all_evidence=evidence,
            declared_cited_ids=cited_evidence_ids,
        )
        claims.append(claim)
        total_run += r_cnt
        total_passed += p_cnt
        total_failed += f_cnt
        for w in w_list:
            if w not in warnings:
                warnings.append(w)
        if claim.verification_status == "unsupported":
            rejected.append(f"Claim #{idx} ({claim.reason or 'unsupported'}): {sentence[:120]}")

    # Check message-level unknown cited IDs.
    unknown_top = [cid for cid in cited_evidence_ids if cid not in evidence_by_id]
    if unknown_top:
        total_run += 1
        total_failed += 1
        rejected.append(f"Unknown cited evidence ID(s): {', '.join(sorted(set(unknown_top)))}")

    # Check forecast metadata presence across the whole answer when status == "answered".
    if status == "answered":
        ok_forecasts = [
            ev
            for ev in evidence
            if ev.evidence_kind == "forecast_estimate" and ev.data_status == "ok"
        ]
        if ok_forecasts:
            lower = answer.lower()
            answer_months = _extract_months(answer)
            if not answer_months:
                total_run += 1
                total_failed += 1
                warnings.append("Forecast answer omitted target month (YYYY-MM).")
                rejected.append("forecast_missing_target_month")
            elif (
                expected_forecast_target_month
                and expected_forecast_target_month not in answer_months
            ):
                total_run += 1
                total_failed += 1
                rejected.append(
                    f"forecast_target_month_mismatch:expected={expected_forecast_target_month},"
                    f"got={','.join(sorted(answer_months))}"
                )
            else:
                total_run += 1
                total_passed += 1
            if not any(
                m in lower
                for m in ("ets", "seasonal naive", "exponential smoothing", "statsmodels")
            ):
                warnings.append("Forecast answer omitted model name.")

    # Compute overall verification status & answer status.
    critical_failure = any(
        tag in " ".join(rejected)
        for tag in (
            "unverified_amount",
            "unverified_quantity",
            "unexpected_currency",
            "missing_value_treated_as_zero",
            "forecast_value_claimed_for_insufficient_data",
            "period_or_month_mismatch",
            "forecast_target_month_mismatch",
            "unsupported_quotation",
            "unknown_citation_id",
        )
    )
    if status == "abstained":
        overall: VerificationStatus = "abstained"
        ans_status: Literal["answered", "abstained", "needs_clarification", "partial"] = "abstained"
    elif status == "needs_clarification":
        overall = "not_verifiable"
        ans_status = "needs_clarification"
    elif not evidence or critical_failure:
        overall = "unsupported"
        ans_status = "abstained"
    elif total_failed > 0 and total_passed > 0:
        overall = "partially_supported"
        ans_status = "partial"
    elif total_failed > 0:
        overall = "unsupported"
        ans_status = "abstained"
    elif any(c.verification_status == "partially_supported" for c in claims):
        overall = "partially_supported"
        ans_status = "partial"
    elif total_run == 0:
        # Never mark a response "verified" when zero numeric/document checks ran!
        overall = "not_verifiable"
        ans_status = "answered"
        warnings.append(
            "No deterministic numeric or exact-quote checks ran for this response; "
            "marked as unverified interpretation."
        )
    else:
        overall = "verified"
        ans_status = "answered"

    return VerificationReport(
        verifier_version=VERIFIER_VERSION,
        overall_status=overall,
        answer_status=ans_status,
        checks_run=total_run,
        checks_passed=total_passed,
        checks_failed=total_failed,
        rejected_claims=rejected,
        warnings=warnings,
        repair_attempted=repair_attempted,
        claims=claims,
    )
