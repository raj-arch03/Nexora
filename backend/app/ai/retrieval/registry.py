"""Allowlisted typed retrieval tool registry for Nexora AI (`AI03`).

No arbitrary SQL or free-form queries are permitted. Every tool validates inputs
with `ConfigDict(extra="forbid")` Pydantic schemas and delegates to P06–P09 services.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from app.ai.evidence import (
    EvidenceItem,
    EvidenceKind,
    RetrievalResult,
    RetrievalToolSpec,
    SourceModule,
)
from app.ai.retrieval import finance, forecasts, inventory, neurobiz
from app.core.exceptions import ValidationFailedError
from app.modules.documents.retrieval import RetrievalMode, search_documents_as_evidence


class PeriodArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: date
    end: date
    as_of: date | None = None


class AsOfArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    as_of: date | None = None


class ProductArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sku: str = Field(min_length=1, max_length=60)
    as_of: date | None = None
    history_limit: int = Field(default=15, ge=1, le=20)


class RevenueForecastArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    horizon: int = Field(default=6, ge=1, le=12)
    run_id: str | None = None


class DemandForecastArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sku: str = Field(min_length=1, max_length=60)
    horizon: int = Field(default=6, ge=1, le=12)
    run_id: str | None = None


class TopProductsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: date
    end: date
    limit: int = Field(default=5, ge=1, le=13)


class DocumentSearchArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=500)
    mode: RetrievalMode = "hybrid"
    top_k: int = Field(default=5, ge=1, le=15)
    doc_type: str | None = None
    doc_code: str | None = None


@dataclass(frozen=True)
class _ToolDef:
    name: str
    source_module: SourceModule
    evidence_kind: EvidenceKind
    permission: str
    description: str
    args_model: type[BaseModel]
    runner: Callable[[Session, Any], list[EvidenceItem]]


_TOOLS: dict[str, _ToolDef] = {
    "finance.summary": _ToolDef(
        name="finance.summary",
        source_module="profitpilot",
        evidence_kind="period_metric",
        permission="finance:read",
        description="Revenue, COGS, gross/net profit, margins, and cash movement for [start, end).",
        args_model=PeriodArgs,
        runner=lambda s, a: [finance.retrieve_finance_summary(s, a.start, a.end, a.as_of)],
    ),
    "finance.cash_movement": _ToolDef(
        name="finance.cash_movement",
        source_module="profitpilot",
        evidence_kind="period_metric",
        permission="finance:read",
        description=(
            "Cash inflows, outflows, net cash movement, and monthly series for [start, end)."
        ),
        args_model=PeriodArgs,
        runner=lambda s, a: [finance.retrieve_cash_movement(s, a.start, a.end, a.as_of)],
    ),
    "finance.receivables": _ToolDef(
        name="finance.receivables",
        source_module="profitpilot",
        evidence_kind="point_in_time_snapshot",
        permission="finance:read",
        description="Open sales invoice receivables and ageing buckets as of a date.",
        args_model=AsOfArgs,
        runner=lambda s, a: [finance.retrieve_receivables(s, a.as_of)],
    ),
    "finance.payables": _ToolDef(
        name="finance.payables",
        source_module="profitpilot",
        evidence_kind="point_in_time_snapshot",
        permission="finance:read",
        description="Open purchase invoice payables and ageing buckets as of a date.",
        args_model=AsOfArgs,
        runner=lambda s, a: [finance.retrieve_payables(s, a.as_of)],
    ),
    "inventory.valuation": _ToolDef(
        name="inventory.valuation",
        source_module="supplyiq",
        evidence_kind="point_in_time_snapshot",
        permission="inventory:read",
        description=(
            "Known vs complete weighted-average inventory valuation & alert counts as of date."
        ),
        args_model=AsOfArgs,
        runner=lambda s, a: [inventory.retrieve_inventory_valuation(s, a.as_of)],
    ),
    "inventory.product": _ToolDef(
        name="inventory.product",
        source_module="supplyiq",
        evidence_kind="point_in_time_snapshot",
        permission="inventory:read",
        description=(
            "SKU stock quantity, weighted-avg cost, value, flags, and recent movement history."
        ),
        args_model=ProductArgs,
        runner=lambda s, a: [
            inventory.retrieve_product_inventory(s, a.sku, a.as_of, a.history_limit)
        ],
    ),
    "inventory.low_stock": _ToolDef(
        name="inventory.low_stock",
        source_module="supplyiq",
        evidence_kind="point_in_time_snapshot",
        permission="inventory:read",
        description="Products strictly below their reorder level as of a date.",
        args_model=AsOfArgs,
        runner=lambda s, a: [inventory.retrieve_low_stock(s, a.as_of)],
    ),
    "inventory.stockouts": _ToolDef(
        name="inventory.stockouts",
        source_module="supplyiq",
        evidence_kind="point_in_time_snapshot",
        permission="inventory:read",
        description="Products with zero stock on hand as of a date.",
        args_model=AsOfArgs,
        runner=lambda s, a: [inventory.retrieve_stockouts(s, a.as_of)],
    ),
    "inventory.dead_stock": _ToolDef(
        name="inventory.dead_stock",
        source_module="supplyiq",
        evidence_kind="point_in_time_snapshot",
        permission="inventory:read",
        description=(
            "Dead-stock products (90-day inactivity rule, excluding new items) as of a date."
        ),
        args_model=AsOfArgs,
        runner=lambda s, a: [inventory.retrieve_dead_stock(s, a.as_of)],
    ),
    "forecast.revenue": _ToolDef(
        name="forecast.revenue",
        source_module="pulse",
        evidence_kind="forecast_estimate",
        permission="forecast:read",
        description=(
            "Persisted seasonal naive vs Statsmodels ETS revenue forecasts, intervals & metrics."
        ),
        args_model=RevenueForecastArgs,
        runner=lambda s, a: [forecasts.retrieve_revenue_forecast(s, a.horizon, a.run_id)],
    ),
    "forecast.demand": _ToolDef(
        name="forecast.demand",
        source_module="pulse",
        evidence_kind="forecast_estimate",
        permission="forecast:read",
        description=(
            "Persisted product demand forecast, intervals, metrics, or insufficient_data status."
        ),
        args_model=DemandForecastArgs,
        runner=lambda s, a: [forecasts.retrieve_demand_forecast(s, a.sku, a.horizon, a.run_id)],
    ),
    "neurobiz.kpis": _ToolDef(
        name="neurobiz.kpis",
        source_module="neurobiz",
        evidence_kind="period_metric",
        permission="finance:read",
        description="Consolidated financial period KPIs plus separate inventory snapshot KPIs.",
        args_model=PeriodArgs,
        runner=lambda s, a: neurobiz.retrieve_neurobiz_kpis(s, a.start, a.end, a.as_of),
    ),
    "neurobiz.trends": _ToolDef(
        name="neurobiz.trends",
        source_module="neurobiz",
        evidence_kind="period_metric",
        permission="finance:read",
        description="Monthly revenue, expense, profit, and cash trends for [start, end).",
        args_model=PeriodArgs,
        runner=lambda s, a: [neurobiz.retrieve_neurobiz_trends(s, a.start, a.end, a.as_of)],
    ),
    "neurobiz.top_products": _ToolDef(
        name="neurobiz.top_products",
        source_module="neurobiz",
        evidence_kind="period_metric",
        permission="finance:read",
        description="Top SKUs ranked by net billed sales revenue in [start, end).",
        args_model=TopProductsArgs,
        runner=lambda s, a: [neurobiz.retrieve_top_products(s, a.start, a.end, a.limit)],
    ),
    "documents.search": _ToolDef(
        name="documents.search",
        source_module="documents",
        evidence_kind="document_passage",
        permission="documents:read",
        description=(
            "Hybrid (pgvector + BM25 RRF) search over indexed Bluebird Stationers policy and "
            "report documents."
        ),
        args_model=DocumentSearchArgs,
        runner=lambda s, a: search_documents_as_evidence(
            s,
            query=a.query,
            mode=a.mode,
            top_k=a.top_k,
            doc_type=a.doc_type,
            doc_code=a.doc_code,
        ),
    ),
}


def list_retrieval_tools() -> list[RetrievalToolSpec]:
    return [
        RetrievalToolSpec(
            name=t.name,
            source_module=t.source_module,
            evidence_kind=t.evidence_kind,
            permission=t.permission,
            description=t.description,
            parameters_schema=t.args_model.model_json_schema(),
        )
        for t in _TOOLS.values()
    ]


def execute_retrieval_tool(
    session: Session,
    tool_name: str,
    arguments: dict[str, Any],
) -> RetrievalResult:
    tool = _TOOLS.get(tool_name)
    if tool is None:
        raise ValidationFailedError(
            f"Unknown retrieval tool `{tool_name}`.",
            details={"allowed_tools": sorted(_TOOLS.keys())},
        )
    try:
        validated = tool.args_model.model_validate(arguments)
    except ValidationError as exc:
        raise ValidationFailedError(
            f"Invalid arguments for `{tool_name}`.",
            details={"errors": exc.errors(include_url=False)},
        ) from exc

    evidence = tool.runner(session, validated)
    return RetrievalResult(
        tool_name=tool.name,
        source_module=tool.source_module,
        evidence=evidence,
    )
