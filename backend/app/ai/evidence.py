"""Structured evidence contract and deterministic provenance builder (`AI03`).

Every fact retrieved from ProfitPilot, SupplyIQ, Nexora Pulse, or NeuroBiz is wrapped
in `EvidenceItem` with a stable deterministic ID, canonical SHA-256 hash, explicit
temporal semantics (`period_metric` vs `point_in_time_snapshot` vs `forecast_estimate`),
units/currency, limitations, and a source navigation link.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

SourceModule = Literal["profitpilot", "supplyiq", "pulse", "neurobiz", "documents"]
EvidenceKind = Literal[
    "period_metric", "point_in_time_snapshot", "forecast_estimate", "document_passage"
]
DataStatus = Literal["complete", "incomplete", "ok", "insufficient_data", "empty"]
ClaimCategory = Literal[
    "financial_fact",
    "inventory_fact",
    "forecast",
    "document_fact",
    "interpretation",
    "missing_information",
]
ClaimSupport = Literal["direct", "computed", "contradiction", "no_support"]
VerificationStatus = Literal[
    "verified",
    "partially_supported",
    "unsupported",
    "abstained",
    "not_verifiable",
]


class VerifiedClaim(BaseModel):
    """Structured claim with deterministic verification outcome (`AI05`)."""

    claim_index: int
    claim_text: str
    category: ClaimCategory
    support: ClaimSupport
    verification_status: VerificationStatus
    evidence_ids: list[str] = Field(default_factory=list)
    numeric_check_passed: bool | None = None
    reason: str | None = None
    verifier_version: str = "verifier-v1.0.0"


class VerificationReport(BaseModel):
    """Summary of deterministic claim, numeric, forecast, and citation checks (`AI05`)."""

    verifier_version: str = "verifier-v1.0.0"
    overall_status: VerificationStatus
    answer_status: Literal["answered", "abstained", "needs_clarification", "partial"]
    checks_run: int = 0
    checks_passed: int = 0
    checks_failed: int = 0
    rejected_claims: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    repair_attempted: bool = False
    claims: list[VerifiedClaim] = Field(default_factory=list)


class EvidencePeriod(BaseModel):
    start: date
    end_exclusive: date
    timezone: str = "Asia/Kolkata"


class EvidenceItem(BaseModel):
    evidence_id: str
    source_module: SourceModule
    evidence_kind: EvidenceKind
    source_ref: str
    period: EvidencePeriod | None = None
    as_of: date | None = None
    facts: dict[str, Any]
    units: str
    currency: Literal["INR"] | None = None
    definition_version: str
    dataset_version: str = "bluebird-v1.0.0"
    data_status: DataStatus
    limitations: list[str] = Field(default_factory=list)
    navigation_url: str | None = None
    content_sha256: str
    retrieved_at: datetime


class RetrievalToolSpec(BaseModel):
    name: str
    source_module: SourceModule
    evidence_kind: EvidenceKind
    permission: str
    description: str
    parameters_schema: dict[str, Any]


class RetrievalResult(BaseModel):
    tool_name: str
    source_module: SourceModule
    is_synthetic: bool = True
    evidence: list[EvidenceItem]


def _canonical_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def build_evidence(
    *,
    source_module: SourceModule,
    evidence_kind: EvidenceKind,
    source_ref: str,
    facts: dict[str, Any],
    units: str,
    currency: Literal["INR"] | None,
    definition_version: str,
    data_status: DataStatus,
    period: EvidencePeriod | None = None,
    as_of: date | None = None,
    limitations: list[str] | None = None,
    navigation_url: str | None = None,
    dataset_version: str = "bluebird-v1.0.0",
) -> EvidenceItem:
    """Create a deterministic, content-hashed `EvidenceItem`."""
    hash_input = {
        "source_module": source_module,
        "evidence_kind": evidence_kind,
        "source_ref": source_ref,
        "period": period.model_dump(mode="json") if period else None,
        "as_of": as_of.isoformat() if as_of else None,
        "definition_version": definition_version,
        "dataset_version": dataset_version,
        "facts": facts,
    }
    digest = hashlib.sha256(_canonical_json(hash_input).encode("utf-8")).hexdigest()
    return EvidenceItem(
        evidence_id=f"ev_{digest[:12]}",
        source_module=source_module,
        evidence_kind=evidence_kind,
        source_ref=source_ref,
        period=period,
        as_of=as_of,
        facts=facts,
        units=units,
        currency=currency,
        definition_version=definition_version,
        dataset_version=dataset_version,
        data_status=data_status,
        limitations=limitations or [],
        navigation_url=navigation_url,
        content_sha256=digest,
        retrieved_at=datetime.now(UTC),
    )
