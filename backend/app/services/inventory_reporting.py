"""Application service orchestration for SupplyIQ API endpoints (`inv-defs-v1`, P07).

Reuses deterministic P05 calculation functions from `app.services.inventory` and
SQLAlchemy queries from `app.repositories.inventory`. Never duplicates formulas.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationFailedError
from app.repositories import finance as finance_repo
from app.repositories import inventory as repo
from app.schemas.inventory import (
    AgingBucketSummary,
    InventoryAgingResponse,
    InventoryAlertItem,
    InventoryAlertsResponse,
    InventorySummaryResponse,
    InventoryValuationResponse,
    MovementBreakdown,
    PrimaryStockStatus,
    ProductCatalogItem,
    ProductDetailResponse,
    ProductListResponse,
    PurchaseOrderItemRow,
    PurchaseOrderListResponse,
    StockBalanceComparisonRow,
    StockBalancesResponse,
    StockMovementItem,
    StockMovementListResponse,
    ValuationSkuItem,
)
from app.services.finance_reporting import get_reference_date, resolve_workspace
from app.services.inventory import (
    INV_DEFS_VERSION,
    ProductBalanceResult,
    calculate_inventory_valuation,
    calculate_stock_balances,
)

TWO_DP = Decimal("0.01")
THREE_DP = Decimal("0.001")
FOUR_DP = Decimal("0.0001")
ZERO = Decimal("0")

AGING_BUCKET_ORDER: tuple[tuple[str, str], ...] = (
    ("new_item", "New item (within 90d grace)"),
    ("0_to_30", "0–30 days"),
    ("31_to_60", "31–60 days"),
    ("61_to_90", "61–90 days"),
    ("91_to_180", "91–180 days"),
    ("over_180", "Over 180 days"),
)


def _q2(val: Decimal) -> Decimal:
    return val.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _q3(val: Decimal) -> Decimal:
    return val.quantize(THREE_DP, rounding=ROUND_HALF_UP)


def _q4(val: Decimal) -> Decimal:
    return val.quantize(FOUR_DP, rounding=ROUND_HALF_UP)


def _fmt2(val: Decimal | None) -> str | None:
    return None if val is None else str(_q2(val))


def _fmt3(val: Decimal | None) -> str | None:
    return None if val is None else str(_q3(val))


def _fmt4(val: Decimal | None) -> str | None:
    return None if val is None else str(_q4(val))


def _primary_status(flags: tuple[str, ...]) -> PrimaryStockStatus:
    """Choose the single highest-priority badge for table display (all flags remain in `flags`)."""
    if "stockout" in flags:
        return "stockout"
    if "incomplete_cost" in flags:
        return "incomplete_cost"
    if "dead_stock" in flags:
        return "dead_stock"
    if "low_stock" in flags:
        return "low_stock"
    if "new_item" in flags:
        return "new_item"
    if "no_reorder" in flags:
        return "no_reorder"
    return "healthy"


def _compute_on_order(
    session: Session,
    org_id: object,
    as_of: date,
) -> tuple[dict[str, Decimal], Decimal]:
    """Compute pending PO quantities by SKU and total open PO value as of `as_of`."""
    import uuid

    assert isinstance(org_id, uuid.UUID)
    rows = repo.get_purchase_order_lines(session, org_id, as_of=as_of)
    on_order_by_sku: dict[str, Decimal] = defaultdict(lambda: ZERO)
    open_po_value = ZERO
    for po, item, _scode, _sname, sku, _pname in rows:
        if po.status in ("ordered", "partially_received"):
            pending = max(ZERO, Decimal(item.quantity_ordered) - Decimal(item.quantity_received))
            on_order_by_sku[sku] += pending
            open_po_value += _q2(pending * Decimal(item.unit_cost))
    return on_order_by_sku, _q2(open_po_value)


def _compute_movement_breakdown(
    movements: list[tuple[object, str, str]],
) -> MovementBreakdown:
    from app.models.business import StockMovement

    opening = ZERO
    receipts = ZERO
    issues = ZERO
    returns = ZERO
    adjustments = ZERO
    for mv_obj, _sku, _name in movements:
        assert isinstance(mv_obj, StockMovement)
        q = Decimal(mv_obj.quantity_signed)
        if mv_obj.movement_type == "opening":
            opening += q
        elif mv_obj.movement_type == "purchase_receipt":
            receipts += q
        elif mv_obj.movement_type in ("customer_return", "supplier_return"):
            returns += q
        elif mv_obj.movement_type in ("sale", "write_off"):
            issues += q
        elif mv_obj.movement_type == "adjustment":
            adjustments += q
    closing = opening + receipts + returns + issues + adjustments
    return MovementBreakdown(
        opening_qty=str(_q3(opening)),
        receipts_qty=str(_q3(receipts)),
        issues_qty=str(_q3(issues)),
        returns_qty=str(_q3(returns)),
        adjustments_qty=str(_q3(adjustments)),
        closing_qty=str(_q3(closing)),
    )


def _build_catalog_item(
    prod: object,
    cat_name: str,
    sup_code: str | None,
    sup_name: str | None,
    bal: ProductBalanceResult,
    on_order_qty: Decimal,
) -> ProductCatalogItem:
    from app.models.business import Product

    assert isinstance(prod, Product)
    return ProductCatalogItem(
        product_id=str(prod.id),
        sku=prod.sku,
        name=prod.name,
        category=cat_name,
        supplier_code=sup_code,
        supplier_name=sup_name,
        unit=prod.unit,
        unit_price=_fmt2(Decimal(prod.unit_price)) if prod.unit_price is not None else None,
        reorder_level=_fmt3(bal.reorder_level),
        launched_date=prod.launched_date,
        is_active=prod.is_active,
        on_hand=str(bal.quantity),
        available_stock=str(bal.quantity),  # No reservation holds in prototype schema.
        on_order=str(_q3(on_order_qty)),
        avg_cost=_fmt4(bal.avg_cost),
        inventory_value=_fmt2(bal.value),
        cost_status=bal.cost_status,
        primary_status=_primary_status(bal.flags),
        flags=list(bal.flags),
        first_stocked_date=bal.first_stocked_date,
        last_sale_date=bal.last_sale_date,
        last_movement_date=bal.last_movement_date,
        days_idle=bal.days_idle,
        inventory_aging_bucket=bal.inventory_aging_bucket,
        source_type=prod.source_type,
        source_ref=prod.source_ref,
    )


def _check_cache_sync(
    session: Session,
    org_id: object,
    balances: list[ProductBalanceResult],
) -> tuple[bool, list[StockBalanceComparisonRow]]:
    import uuid

    assert isinstance(org_id, uuid.UUID)
    cached = repo.get_stock_balances_cache(session, org_id)
    all_match = True
    rows: list[StockBalanceComparisonRow] = []
    for b in balances:
        c = cached.get(b.product_id)
        if c is None:
            matches = False
        else:
            matches = (
                Decimal(c.quantity) == b.quantity
                and (
                    (c.avg_cost is None and b.avg_cost is None)
                    or (
                        c.avg_cost is not None
                        and b.avg_cost is not None
                        and Decimal(c.avg_cost) == b.avg_cost
                    )
                )
                and (
                    (c.value is None and b.value is None)
                    or (c.value is not None and b.value is not None and Decimal(c.value) == b.value)
                )
            )
        if not matches:
            all_match = False
        rows.append(
            StockBalanceComparisonRow(
                product_id=str(b.product_id),
                sku=b.sku,
                name=b.name,
                ledger_quantity=str(b.quantity),
                ledger_avg_cost=_fmt4(b.avg_cost),
                ledger_value=_fmt2(b.value),
                cost_status=b.cost_status,
                cached_quantity=str(_q3(Decimal(c.quantity))) if c is not None else None,
                cached_avg_cost=(
                    _fmt4(Decimal(c.avg_cost))
                    if c is not None and c.avg_cost is not None
                    else None
                ),
                cached_value=(
                    _fmt2(Decimal(c.value)) if c is not None and c.value is not None else None
                ),
                cache_matches_ledger=matches,
            )
        )
    return all_match, rows


def get_inventory_summary(session: Session, as_of: date | None = None) -> InventorySummaryResponse:
    org = resolve_workspace(session)
    effective_as_of = as_of or get_reference_date()
    ref_date = get_reference_date()
    db_today = finance_repo.get_db_current_date(session)

    summary = calculate_inventory_valuation(session, org.id, effective_as_of)
    on_order_map, open_po_value = _compute_on_order(session, org.id, effective_as_of)
    total_on_hand = sum((item.quantity for item in summary.items), ZERO)
    total_on_order = sum(on_order_map.values(), ZERO)
    mvs = repo.get_stock_movements_filtered(session, org.id, as_of=effective_as_of)
    breakdown = _compute_movement_breakdown(mvs)  # type: ignore[arg-type]

    cache_in_sync: bool | None = None
    if effective_as_of == ref_date:
        cache_in_sync, _ = _check_cache_sync(session, org.id, list(summary.items))

    complete_val: str | None = (
        str(summary.known_stock_value) if summary.status == "complete" else None
    )
    incomplete_reason: str | None = None
    if summary.incomplete_skus:
        incomplete_reason = (
            f"Missing unit cost on {len(summary.incomplete_skus)} SKU(s): "
            f"{', '.join(summary.incomplete_skus)}. Known value excludes these items."
        )

    return InventorySummaryResponse(
        as_of=effective_as_of,
        reference_date=ref_date,
        system_current_date=db_today,
        workspace_name=org.name,
        is_synthetic=org.is_synthetic,
        definition_version=summary.definition_version,
        dead_stock_days=summary.dead_stock_days,
        status=summary.status,
        total_skus=len(summary.items),
        total_units_on_hand=str(_q3(total_on_hand)),
        total_units_available=str(_q3(total_on_hand)),
        total_units_on_order=str(_q3(total_on_order)),
        known_valuation=str(summary.known_stock_value),
        complete_valuation=complete_val,
        incomplete_valuation_count=len(summary.incomplete_skus),
        incomplete_skus=list(summary.incomplete_skus),
        stockout_count=len(summary.stockout_skus),
        low_stock_count=len(summary.low_stock_skus),
        dead_stock_count=len(summary.dead_stock_skus),
        new_item_count=len(summary.new_item_skus),
        no_reorder_count=len(summary.no_reorder_skus),
        open_purchase_order_value=str(open_po_value),
        movement_totals=breakdown,
        cache_in_sync=cache_in_sync,
        incomplete_reason=incomplete_reason,
    )


def list_products(
    session: Session,
    *,
    as_of: date | None = None,
    search: str | None = None,
    category: str | None = None,
    status_filter: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> ProductListResponse:
    org = resolve_workspace(session)
    effective_as_of = as_of or get_reference_date()
    ref_date = get_reference_date()
    db_today = finance_repo.get_db_current_date(session)

    prod_refs = repo.get_products_with_refs(session, org.id)
    balances = calculate_stock_balances(session, org.id, effective_as_of)
    bal_by_id = {b.product_id: b for b in balances}
    on_order_map, _ = _compute_on_order(session, org.id, effective_as_of)

    categories = sorted({cat_name for _, cat_name, _, _ in prod_refs})
    items: list[ProductCatalogItem] = []

    for prod, cat_name, sup_code, sup_name in prod_refs:
        bal = bal_by_id[prod.id]
        item = _build_catalog_item(
            prod, cat_name, sup_code, sup_name, bal, on_order_map.get(prod.sku, ZERO)
        )
        if category and category != "all" and item.category != category:
            continue
        if status_filter and status_filter != "all":
            if status_filter == "healthy":
                if item.flags:
                    continue
            elif status_filter not in item.flags:
                continue
        if search and search.strip():
            q = search.strip().lower()
            hay = f"{item.sku} {item.name} {item.category} {item.supplier_name or ''}".lower()
            if q not in hay:
                continue
        items.append(item)

    total = len(items)
    offset = (page - 1) * page_size
    return ProductListResponse(
        as_of=effective_as_of,
        reference_date=ref_date,
        system_current_date=db_today,
        definition_version=INV_DEFS_VERSION,
        categories=categories,
        page=page,
        page_size=page_size,
        total=total,
        items=items[offset : offset + page_size],
    )


def get_product_detail(
    session: Session,
    identifier: str,
    as_of: date | None = None,
) -> ProductDetailResponse:
    org = resolve_workspace(session)
    found = repo.get_product_by_sku_or_id(session, org.id, identifier)
    if found is None:
        raise NotFoundError("Product not found.", details={"identifier": identifier})
    prod, cat_name, sup_code, sup_name = found

    effective_as_of = as_of or get_reference_date()
    ref_date = get_reference_date()
    db_today = finance_repo.get_db_current_date(session)

    balances = calculate_stock_balances(session, org.id, effective_as_of)
    bal_by_id = {b.product_id: b for b in balances}
    on_order_map, _ = _compute_on_order(session, org.id, effective_as_of)
    item = _build_catalog_item(
        prod, cat_name, sup_code, sup_name, bal_by_id[prod.id], on_order_map.get(prod.sku, ZERO)
    )

    mv_rows = repo.get_stock_movements_filtered(
        session, org.id, as_of=effective_as_of, sku=prod.sku
    )
    breakdown = _compute_movement_breakdown(mv_rows)  # type: ignore[arg-type]
    po_rows = repo.get_purchase_order_lines(
        session, org.id, as_of=effective_as_of, sku=prod.sku
    )

    return ProductDetailResponse(
        as_of=effective_as_of,
        reference_date=ref_date,
        system_current_date=db_today,
        definition_version=INV_DEFS_VERSION,
        product=item,
        movement_breakdown=breakdown,
        movements=[
            StockMovementItem(
                id=str(mv.id),
                sku=psku,
                product_name=pname,
                movement_ref=mv.movement_ref,
                movement_date=mv.movement_date,
                movement_type=mv.movement_type,
                quantity_signed=str(_q3(Decimal(mv.quantity_signed))),
                unit_cost=_fmt4(Decimal(mv.unit_cost)) if mv.unit_cost is not None else None,
                reason=mv.reason,
                reference_type=mv.reference_type,
                reference_id=mv.reference_id,
                source_type=mv.source_type,
                source_ref=mv.source_ref,
            )
            for mv, psku, pname in mv_rows
        ],
        purchase_orders=[
            _map_po_row(po, po_item, scode, sname, psku, pname)
            for po, po_item, scode, sname, psku, pname in po_rows
        ],
    )


def get_stock_balances_report(
    session: Session,
    as_of: date | None = None,
) -> StockBalancesResponse:
    org = resolve_workspace(session)
    effective_as_of = as_of or get_reference_date()
    ref_date = get_reference_date()
    db_today = finance_repo.get_db_current_date(session)

    balances = calculate_stock_balances(session, org.id, effective_as_of)
    cache_checked = effective_as_of == ref_date
    if cache_checked:
        in_sync, rows = _check_cache_sync(session, org.id, balances)
        cache_in_sync: bool | None = in_sync
    else:
        cache_in_sync = None
        rows = [
            StockBalanceComparisonRow(
                product_id=str(b.product_id),
                sku=b.sku,
                name=b.name,
                ledger_quantity=str(b.quantity),
                ledger_avg_cost=_fmt4(b.avg_cost),
                ledger_value=_fmt2(b.value),
                cost_status=b.cost_status,
                cached_quantity=None,
                cached_avg_cost=None,
                cached_value=None,
                cache_matches_ledger=None,
            )
            for b in balances
        ]

    return StockBalancesResponse(
        as_of=effective_as_of,
        reference_date=ref_date,
        system_current_date=db_today,
        definition_version=INV_DEFS_VERSION,
        cache_checked=cache_checked,
        cache_in_sync=cache_in_sync,
        items=rows,
    )


def list_stock_movements(
    session: Session,
    *,
    as_of: date | None = None,
    sku: str | None = None,
    movement_type: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> StockMovementListResponse:
    if start_date is not None and end_date is not None and end_date <= start_date:
        raise ValidationFailedError(
            "Invalid date range: `end` (exclusive) must be after `start` (inclusive).",
            details={"start": start_date.isoformat(), "end": end_date.isoformat()},
        )
    org = resolve_workspace(session)
    effective_as_of = as_of or get_reference_date()
    ref_date = get_reference_date()
    db_today = finance_repo.get_db_current_date(session)

    mv_rows = repo.get_stock_movements_filtered(
        session,
        org.id,
        as_of=effective_as_of,
        sku=sku,
        movement_type=movement_type,
        start_date=start_date,
        end_date=end_date,
        search=search,
    )
    total = len(mv_rows)
    offset = (page - 1) * page_size
    page_rows = mv_rows[offset : offset + page_size]

    return StockMovementListResponse(
        as_of=effective_as_of,
        reference_date=ref_date,
        system_current_date=db_today,
        definition_version=INV_DEFS_VERSION,
        page=page,
        page_size=page_size,
        total=total,
        items=[
            StockMovementItem(
                id=str(mv.id),
                sku=psku,
                product_name=pname,
                movement_ref=mv.movement_ref,
                movement_date=mv.movement_date,
                movement_type=mv.movement_type,
                quantity_signed=str(_q3(Decimal(mv.quantity_signed))),
                unit_cost=_fmt4(Decimal(mv.unit_cost)) if mv.unit_cost is not None else None,
                reason=mv.reason,
                reference_type=mv.reference_type,
                reference_id=mv.reference_id,
                source_type=mv.source_type,
                source_ref=mv.source_ref,
            )
            for mv, psku, pname in page_rows
        ],
    )


def _map_po_row(
    po: object,
    item: object,
    sup_code: str,
    sup_name: str,
    sku: str,
    prod_name: str,
) -> PurchaseOrderItemRow:
    from app.models.business import PurchaseOrder, PurchaseOrderItem

    assert isinstance(po, PurchaseOrder) and isinstance(item, PurchaseOrderItem)
    ordered = Decimal(item.quantity_ordered)
    received = Decimal(item.quantity_received)
    pending = max(ZERO, ordered - received)
    unit_cost = Decimal(item.unit_cost)
    return PurchaseOrderItemRow(
        id=str(item.id),
        po_number=po.po_number,
        supplier_code=sup_code,
        supplier_name=sup_name,
        order_date=po.order_date,
        expected_date=po.expected_date,
        status=po.status,
        sku=sku,
        product_name=prod_name,
        quantity_ordered=str(_q3(ordered)),
        quantity_received=str(_q3(received)),
        quantity_pending=str(_q3(pending)),
        unit_cost=str(_q4(unit_cost)),
        total_amount=str(_q2(ordered * unit_cost)),
        source_type=po.source_type,
        source_ref=po.source_ref,
    )


def list_purchase_orders(
    session: Session,
    *,
    as_of: date | None = None,
    sku: str | None = None,
    supplier_code: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> PurchaseOrderListResponse:
    org = resolve_workspace(session)
    effective_as_of = as_of or get_reference_date()
    ref_date = get_reference_date()
    db_today = finance_repo.get_db_current_date(session)

    rows = repo.get_purchase_order_lines(
        session,
        org.id,
        as_of=effective_as_of,
        sku=sku,
        supplier_code=supplier_code,
        status=status,
    )
    open_po_value = ZERO
    for po, item, _, _, _, _ in rows:
        if po.status in ("ordered", "partially_received"):
            pending = max(ZERO, Decimal(item.quantity_ordered) - Decimal(item.quantity_received))
            open_po_value += _q2(pending * Decimal(item.unit_cost))

    total = len(rows)
    offset = (page - 1) * page_size
    page_rows = rows[offset : offset + page_size]

    return PurchaseOrderListResponse(
        as_of=effective_as_of,
        reference_date=ref_date,
        system_current_date=db_today,
        definition_version=INV_DEFS_VERSION,
        page=page,
        page_size=page_size,
        total=total,
        open_po_value=str(_q2(open_po_value)),
        items=[
            _map_po_row(po, item, scode, sname, psku, pname)
            for po, item, scode, sname, psku, pname in page_rows
        ],
    )


def get_inventory_alerts(session: Session, as_of: date | None = None) -> InventoryAlertsResponse:
    org = resolve_workspace(session)
    effective_as_of = as_of or get_reference_date()
    ref_date = get_reference_date()
    db_today = finance_repo.get_db_current_date(session)

    summary = calculate_inventory_valuation(session, org.id, effective_as_of)
    on_order_map, _ = _compute_on_order(session, org.id, effective_as_of)
    alerts: list[InventoryAlertItem] = []

    def add_alert(
        item: ProductBalanceResult,
        alert_type: Literal["stockout", "low_stock", "dead_stock", "incomplete_cost", "no_reorder"],
        severity: Literal["critical", "warning", "info"],
        message: str,
    ) -> None:
        alerts.append(
            InventoryAlertItem(
                sku=item.sku,
                name=item.name,
                alert_type=alert_type,
                severity=severity,
                on_hand=str(item.quantity),
                reorder_level=_fmt3(item.reorder_level),
                on_order=str(_q3(on_order_map.get(item.sku, ZERO))),
                days_idle=item.days_idle,
                message=message,
            )
        )

    for item in summary.items:
        if "stockout" in item.flags:
            add_alert(
                item,
                "stockout",
                "critical",
                f"Out of stock (0 on hand as of {effective_as_of}).",
            )
        elif "low_stock" in item.flags:
            add_alert(
                item,
                "low_stock",
                "warning",
                f"On hand ({item.quantity}) is at or below reorder level ({item.reorder_level}).",
            )
        if "dead_stock" in item.flags:
            add_alert(
                item,
                "dead_stock",
                "warning",
                f"No sale in {item.days_idle} day(s) (>{summary.dead_stock_days}-day threshold).",
            )
        if "incomplete_cost" in item.flags:
            add_alert(
                item,
                "incomplete_cost",
                "warning",
                "Missing unit cost on inflow movement; valuation is incomplete (not zero).",
            )
        if "no_reorder" in item.flags:
            add_alert(
                item,
                "no_reorder",
                "info",
                "Reorder level is unset (not treated as zero).",
            )

    counts = {
        "stockout": len(summary.stockout_skus),
        "low_stock": len(summary.low_stock_skus),
        "dead_stock": len(summary.dead_stock_skus),
        "incomplete_cost": len(summary.incomplete_skus),
        "no_reorder": len(summary.no_reorder_skus),
    }

    return InventoryAlertsResponse(
        as_of=effective_as_of,
        reference_date=ref_date,
        system_current_date=db_today,
        dead_stock_days=summary.dead_stock_days,
        definition_version=summary.definition_version,
        counts=counts,
        new_item_grace_skus=list(summary.new_item_skus),
        items=alerts,
    )


def get_inventory_valuation_report(
    session: Session,
    as_of: date | None = None,
) -> InventoryValuationResponse:
    org = resolve_workspace(session)
    effective_as_of = as_of or get_reference_date()
    ref_date = get_reference_date()
    db_today = finance_repo.get_db_current_date(session)

    prod_cats = {
        prod.id: cat_name for prod, cat_name, _, _ in repo.get_products_with_refs(session, org.id)
    }
    summary = calculate_inventory_valuation(session, org.id, effective_as_of)

    if summary.incomplete_skus:
        explanation = (
            f"Known inventory value (₹{summary.known_stock_value}) covers "
            f"{len(summary.items) - len(summary.incomplete_skus)} costed SKU(s). "
            f"Complete total value is null/incomplete because {len(summary.incomplete_skus)} "
            f"SKU(s) ({', '.join(summary.incomplete_skus)}) lack unit cost records."
        )
    else:
        explanation = "All stocked SKUs have recorded weighted-average costs."

    return InventoryValuationResponse(
        as_of=effective_as_of,
        reference_date=ref_date,
        system_current_date=db_today,
        definition_version=summary.definition_version,
        status=summary.status,
        known_stock_value=str(summary.known_stock_value),
        complete_stock_value=(
            str(summary.known_stock_value) if summary.status == "complete" else None
        ),
        valued_sku_count=len(summary.items) - len(summary.incomplete_skus),
        incomplete_sku_count=len(summary.incomplete_skus),
        incomplete_skus=list(summary.incomplete_skus),
        explanation=explanation,
        items=[
            ValuationSkuItem(
                sku=b.sku,
                name=b.name,
                category=prod_cats.get(b.product_id, "Uncategorised"),
                on_hand=str(b.quantity),
                avg_cost=_fmt4(b.avg_cost),
                inventory_value=_fmt2(b.value),
                cost_status=b.cost_status,
            )
            for b in summary.items
        ],
    )


def get_inventory_aging_report(
    session: Session, as_of: date | None = None
) -> InventoryAgingResponse:
    org = resolve_workspace(session)
    effective_as_of = as_of or get_reference_date()
    ref_date = get_reference_date()
    db_today = finance_repo.get_db_current_date(session)

    summary = calculate_inventory_valuation(session, org.id, effective_as_of)
    bucket_items: dict[str, list[ProductBalanceResult]] = defaultdict(list)
    for b in summary.items:
        if b.inventory_aging_bucket is not None:
            bucket_items[b.inventory_aging_bucket].append(b)

    buckets: list[AgingBucketSummary] = []
    for key, label in AGING_BUCKET_ORDER:
        grp = bucket_items.get(key, [])
        units = sum((x.quantity for x in grp), ZERO)
        val = sum((x.value for x in grp if x.value is not None), ZERO)
        buckets.append(
            AgingBucketSummary(
                bucket=key,
                label=label,
                sku_count=len(grp),
                units_on_hand=str(_q3(units)),
                known_value=str(_q2(val)),
                skus=sorted(x.sku for x in grp),
            )
        )

    return InventoryAgingResponse(
        as_of=effective_as_of,
        reference_date=ref_date,
        system_current_date=db_today,
        dead_stock_days=summary.dead_stock_days,
        definition_version=summary.definition_version,
        dead_stock_skus=list(summary.dead_stock_skus),
        new_item_grace_skus=list(summary.new_item_skus),
        buckets=buckets,
    )
