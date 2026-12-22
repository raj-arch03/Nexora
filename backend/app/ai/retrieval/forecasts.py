"""Forecast structured retrieval wrapping `Nexora Pulse` (`forecasting.py`).

Explicitly tags outputs as `forecast_estimate` so callers never conflate
model estimates or backtest metrics with actual recorded business transactions.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.ai.evidence import EvidenceItem, build_evidence
from app.core.exceptions import ValidationFailedError
from app.intelligence import forecasting
from app.schemas.forecasts import SeriesForecastResponse


def _parse_optional_run_id(run_id: str | None) -> uuid.UUID | None:
    if run_id is None:
        return None
    try:
        return uuid.UUID(run_id)
    except ValueError as exc:
        raise ValidationFailedError(
            "Invalid UUID for `run_id`.",
            details={"run_id": run_id},
        ) from exc


def _to_forecast_evidence(res: SeriesForecastResponse, source_ref: str) -> EvidenceItem:
    models_payload = [
        {
            "method": m.method,
            "label": m.label,
            "model_version": m.model_version,
            "status": m.status,
            "parameters": m.parameters,
            "training_period": m.training_period,
            "evaluation_period": m.evaluation_period,
            "metrics": m.metrics.model_dump(mode="json"),
            "points": [pt.model_dump(mode="json") for pt in m.points],
        }
        for m in res.models
    ]
    limitations = [
        "Forecast outputs are statistical ESTIMATES on synthetic data, not guarantees.",
        *res.limitations,
    ]
    if res.status == "insufficient_data":
        limitations.append(
            "Series has insufficient history or sparse non-zero sales; "
            "no forecast points or accuracy metrics were fabricated."
        )
    return build_evidence(
        source_module="pulse",
        evidence_kind="forecast_estimate",
        source_ref=source_ref,
        as_of=res.data_through,
        facts={
            "run_id": res.run_id,
            "target_metric": res.target_metric,
            "sku": res.sku,
            "label": res.label,
            "horizon": res.horizon,
            "observation_count": res.observation_count,
            "data_from": res.data_from.isoformat() if res.data_from else None,
            "data_through": res.data_through.isoformat(),
            "status": res.status,
            "models": models_payload,
        },
        units=res.unit,
        currency="INR" if res.unit == "INR" else None,
        definition_version=res.definition_version,
        dataset_version=res.dataset_version,
        data_status=res.status,
        limitations=limitations,
        navigation_url="/pulse",
    )


def retrieve_revenue_forecast(
    session: Session,
    horizon: int = 6,
    run_id: str | None = None,
) -> EvidenceItem:
    rid = _parse_optional_run_id(run_id)
    res = forecasting.get_revenue_forecast(session, horizon=horizon, run_id=rid)
    return _to_forecast_evidence(res, f"forecast:{res.run_id}:revenue")


def retrieve_demand_forecast(
    session: Session,
    sku: str,
    horizon: int = 6,
    run_id: str | None = None,
) -> EvidenceItem:
    rid = _parse_optional_run_id(run_id)
    res = forecasting.get_demand_forecast(session, sku=sku, horizon=horizon, run_id=rid)
    return _to_forecast_evidence(res, f"forecast:{res.run_id}:demand:{res.sku}")
