"""NeuroBiz consolidated analytics endpoints (`/api/v1/neurobiz/*`, P08).

Layer rule: thin routers only — delegate all logic to `app.intelligence.kpi_engine`.
Single-workspace synthetic prototype mode (auth/RBAC/RLS deferred to long-term M2).
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config.database import get_db
from app.intelligence import kpi_engine
from app.schemas.neurobiz import (
    NeuroBizActivityResponse,
    NeuroBizSummaryResponse,
    NeuroBizTopProductsResponse,
    NeuroBizTrendsResponse,
)

router = APIRouter(prefix="/neurobiz", tags=["neurobiz"])

DbSession = Annotated[Session, Depends(get_db)]
StartParam = Annotated[date, Query(description="Period start date (inclusive, YYYY-MM-DD).")]
EndParam = Annotated[date, Query(description="Period end date (exclusive, YYYY-MM-DD).")]
AsOfParam = Annotated[
    date | None,
    Query(
        description=(
            "Point-in-time snapshot date for inventory and AR/AP balances. "
            "Defaults to synthetic reference date (2026-10-31)."
        )
    ),
]


@router.get("/summary", response_model=NeuroBizSummaryResponse)
def get_summary(
    start: StartParam,
    end: EndParam,
    db: DbSession,
    as_of: AsOfParam = None,
) -> NeuroBizSummaryResponse:
    return kpi_engine.get_neurobiz_summary(db, start, end, as_of=as_of)


@router.get("/trends", response_model=NeuroBizTrendsResponse)
def get_trends(
    start: StartParam,
    end: EndParam,
    db: DbSession,
    as_of: AsOfParam = None,
) -> NeuroBizTrendsResponse:
    return kpi_engine.get_neurobiz_trends(db, start, end, as_of=as_of)


@router.get("/top-products", response_model=NeuroBizTopProductsResponse)
def get_top_products(
    start: StartParam,
    end: EndParam,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=20)] = 6,
) -> NeuroBizTopProductsResponse:
    return kpi_engine.get_top_products(db, start, end, limit=limit)


@router.get("/activity", response_model=NeuroBizActivityResponse)
def get_activity(
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=50)] = 8,
    as_of: AsOfParam = None,
) -> NeuroBizActivityResponse:
    return kpi_engine.get_recent_activity(db, limit=limit, as_of=as_of)
