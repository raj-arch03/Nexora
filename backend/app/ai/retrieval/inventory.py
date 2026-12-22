"""Inventory structured retrieval wrapping `SupplyIQ` (`inventory_reporting.py`).

Reuses `inv-defs-v1` directly — zero SQL, zero duplicated formulas.
All results are explicitly typed as `point_in_time_snapshot`.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.ai.evidence import EvidenceItem, build_evidence
from app.services import inventory_reporting

_MAX_HISTORY_ROWS = 20


def retrieve_inventory_valuation(session: Session, as_of: date | None = None) -> EvidenceItem:
    summary = inventory_reporting.get_inventory_summary(session, as_of=as_of)
    val = inventory_reporting.get_inventory_valuation_report(session, as_of=as_of)
    limitations = [
        f"Point-in-time ledger replay snapshot as of {summary.as_of} (inv-defs-v1).",
        "Weighted-average costing used; unknown unit costs remain null (never zero).",
    ]
    if val.status == "incomplete":
        limitations.append(val.explanation)
    return build_evidence(
        source_module="supplyiq",
        evidence_kind="point_in_time_snapshot",
        source_ref="inventory.valuation",
        as_of=summary.as_of,
        facts={
            "total_skus": summary.total_skus,
            "total_units_on_hand": summary.total_units_on_hand,
            "total_units_on_order": summary.total_units_on_order,
            "known_valuation": val.known_stock_value,
            "complete_valuation": val.complete_stock_value,
            "valued_sku_count": val.valued_sku_count,
            "incomplete_sku_count": val.incomplete_sku_count,
            "incomplete_skus": val.incomplete_skus,
            "low_stock_count": summary.low_stock_count,
            "stockout_count": summary.stockout_count,
            "dead_stock_count": summary.dead_stock_count,
            "new_item_count": summary.new_item_count,
            "cache_in_sync": summary.cache_in_sync,
        },
        units="INR",
        currency="INR",
        definition_version=val.definition_version,
        data_status=val.status,
        limitations=limitations,
        navigation_url="/supplyiq",
    )


def retrieve_product_inventory(
    session: Session,
    sku: str,
    as_of: date | None = None,
    history_limit: int = 15,
) -> EvidenceItem:
    capped = max(1, min(history_limit, _MAX_HISTORY_ROWS))
    detail = inventory_reporting.get_product_detail(session, sku, as_of=as_of)
    p = detail.product
    limitations = [
        f"Point-in-time snapshot replayed from append-only stock_movements <= {detail.as_of}.",
        "Incoming purchase-order quantities (`on_order`) are never added to `on_hand`.",
    ]
    if p.cost_status == "incomplete":
        limitations.append(
            f"Unit cost missing for {p.sku}: avg_cost and inventory_value remain null (never zero)."
        )
    if p.unit_price is None:
        limitations.append(f"Selling price missing for {p.sku}: unit_price remains null.")
    if len(detail.movements) > capped:
        limitations.append(
            f"Movement history capped to latest {capped} of {len(detail.movements)} rows."
        )
    return build_evidence(
        source_module="supplyiq",
        evidence_kind="point_in_time_snapshot",
        source_ref=f"product:{p.sku}",
        as_of=detail.as_of,
        facts={
            "sku": p.sku,
            "name": p.name,
            "category": p.category,
            "supplier_code": p.supplier_code,
            "supplier_name": p.supplier_name,
            "on_hand": p.on_hand,
            "available_stock": p.available_stock,
            "on_order": p.on_order,
            "reorder_level": p.reorder_level,
            "unit_price": p.unit_price,
            "avg_cost": p.avg_cost,
            "inventory_value": p.inventory_value,
            "cost_status": p.cost_status,
            "primary_status": p.primary_status,
            "flags": p.flags,
            "days_idle": p.days_idle,
            "inventory_aging_bucket": p.inventory_aging_bucket,
            "movement_breakdown": detail.movement_breakdown.model_dump(mode="json"),
            "recent_movements": [
                m.model_dump(mode="json") for m in detail.movements[-capped:]
            ],
            "purchase_orders": [
                po.model_dump(mode="json") for po in detail.purchase_orders[-capped:]
            ],
        },
        units="mixed",
        currency="INR",
        definition_version=detail.definition_version,
        data_status=p.cost_status,
        limitations=limitations,
        navigation_url="/supplyiq",
    )


def _retrieve_alert_subset(
    session: Session,
    alert_type: str,
    source_ref: str,
    as_of: date | None = None,
) -> EvidenceItem:
    alerts = inventory_reporting.get_inventory_alerts(session, as_of=as_of)
    matched = [it.model_dump(mode="json") for it in alerts.items if it.alert_type == alert_type]
    limitations = [
        f"Point-in-time alert snapshot as of {alerts.as_of} (inv-defs-v1).",
    ]
    if alert_type == "dead_stock":
        limitations.append(
            f"Dead-stock threshold is {alerts.dead_stock_days} days; "
            f"new-item grace SKUs excluded: {alerts.new_item_grace_skus}."
        )
    if not matched:
        limitations.append(f"No `{alert_type}` items found as of {alerts.as_of}.")
    return build_evidence(
        source_module="supplyiq",
        evidence_kind="point_in_time_snapshot",
        source_ref=source_ref,
        as_of=alerts.as_of,
        facts={
            "alert_type": alert_type,
            "count": len(matched),
            "dead_stock_days": alerts.dead_stock_days,
            "new_item_grace_skus": alerts.new_item_grace_skus,
            "items": matched,
        },
        units="count",
        currency=None,
        definition_version=alerts.definition_version,
        data_status="complete" if matched else "empty",
        limitations=limitations,
        navigation_url="/supplyiq",
    )


def retrieve_low_stock(session: Session, as_of: date | None = None) -> EvidenceItem:
    return _retrieve_alert_subset(session, "low_stock", "inventory.alerts.low_stock", as_of)


def retrieve_stockouts(session: Session, as_of: date | None = None) -> EvidenceItem:
    return _retrieve_alert_subset(session, "stockout", "inventory.alerts.stockout", as_of)


def retrieve_dead_stock(session: Session, as_of: date | None = None) -> EvidenceItem:
    return _retrieve_alert_subset(session, "dead_stock", "inventory.alerts.dead_stock", as_of)
