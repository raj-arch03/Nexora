"""Deterministic inventory calculations implementing inv-defs-v1 (O-2, O-9, D7, D9).

Rules enforced:
- `stock_movements` is the append-only source of truth; `stock_balances` is a rebuildable cache.
- Weighted-average costing (D9): exact high-precision pool tracking (`pool_value / qty`),
  rounded only on output (`avg_cost` to 4 decimals, `value` to 2 decimals).
- Deterministic same-day tie-break order:
  `(movement_date, MOVEMENT_TYPE_RANK[movement_type], movement_ref)`.
- Missing unit cost on any inflow marks the SKU and total valuation `incomplete` (`None`).
- Dead-stock threshold `N` defaults to `organisation.dead_stock_days` (90 days per O-9).
- Newly stocked products (`(as_of - first_stocked_date).days < N`) are classified `new_item`,
  never `dead_stock` (O-9 grace period).
- Unset `reorder_level` (`None`) is flagged `no_reorder`, never treated as 0.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.business import Organisation, Product, StockBalance, StockMovement

INV_DEFS_VERSION = "inv-defs-v1"
TWO_DP = Decimal("0.01")
THREE_DP = Decimal("0.001")
FOUR_DP = Decimal("0.0001")
ZERO = Decimal("0")

MOVEMENT_TYPE_RANK: dict[str, int] = {
    "opening": 0,
    "purchase_receipt": 1,
    "customer_return": 2,
    "adjustment": 3,
    "sale": 4,
    "supplier_return": 5,
    "write_off": 6,
}

InventoryStatus = Literal["complete", "incomplete"]


def _q2(value: Decimal) -> Decimal:
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _q3(value: Decimal) -> Decimal:
    return value.quantize(THREE_DP, rounding=ROUND_HALF_UP)


def _q4(value: Decimal) -> Decimal:
    return value.quantize(FOUR_DP, rounding=ROUND_HALF_UP)


def inventory_aging_bucket(days_idle: int) -> str:
    """Return O-9 inventory ageing bucket label."""
    if days_idle <= 30:
        return "0_to_30"
    if days_idle <= 60:
        return "31_to_60"
    if days_idle <= 90:
        return "61_to_90"
    if days_idle <= 180:
        return "91_to_180"
    return "over_180"


@dataclass(frozen=True)
class LedgerMovementInput:
    movement_ref: str
    movement_type: str
    movement_date: date
    quantity_signed: Decimal
    unit_cost: Decimal | None


@dataclass(frozen=True)
class LedgerReplayResult:
    quantity: Decimal
    avg_cost: Decimal | None
    value: Decimal | None
    cost_incomplete: bool
    first_stocked_date: date | None
    last_sale_date: date | None
    last_movement_date: date | None


@dataclass(frozen=True)
class ProductBalanceResult:
    product_id: uuid.UUID
    sku: str
    name: str
    quantity: Decimal
    avg_cost: Decimal | None
    value: Decimal | None
    cost_status: InventoryStatus
    reorder_level: Decimal | None
    first_stocked_date: date | None
    last_sale_date: date | None
    last_movement_date: date | None
    days_idle: int | None
    inventory_aging_bucket: str | None
    flags: tuple[str, ...]


@dataclass(frozen=True)
class InventorySummary:
    as_of: date
    dead_stock_days: int
    status: InventoryStatus
    known_stock_value: Decimal
    incomplete_skus: tuple[str, ...]
    stockout_skus: tuple[str, ...]
    low_stock_skus: tuple[str, ...]
    dead_stock_skus: tuple[str, ...]
    new_item_skus: tuple[str, ...]
    no_reorder_skus: tuple[str, ...]
    items: tuple[ProductBalanceResult, ...]
    currency: str = "INR"
    definition_version: str = INV_DEFS_VERSION


def replay_product_ledger(movements: Sequence[LedgerMovementInput]) -> LedgerReplayResult:
    """Replay movements for a single SKU using exact weighted-average costing (D9)."""
    ordered = sorted(
        movements,
        key=lambda m: (
            m.movement_date,
            MOVEMENT_TYPE_RANK.get(m.movement_type, 99),
            m.movement_ref,
        ),
    )
    qty = ZERO
    pool_val = ZERO
    cost_incomplete = False
    first_stocked: date | None = None
    last_sale: date | None = None
    last_mv: date | None = None

    for m in ordered:
        last_mv = m.movement_date
        if m.movement_type in ("opening", "purchase_receipt") and first_stocked is None:
            first_stocked = m.movement_date
        if m.movement_type == "sale":
            last_sale = m.movement_date

        if m.movement_type in ("opening", "purchase_receipt", "customer_return") or (
            m.movement_type == "adjustment" and m.quantity_signed > ZERO
        ):
            if m.unit_cost is None:
                cost_incomplete = True
            else:
                pool_val += m.quantity_signed * m.unit_cost
            qty += m.quantity_signed
        else:
            out_qty = -m.quantity_signed
            if out_qty > qty:
                raise ValueError(
                    f"Negative stock detected at movement {m.movement_ref}: "
                    f"requested out {out_qty} exceeds on-hand {qty}."
                )
            if not cost_incomplete and qty > ZERO:
                avg = pool_val / qty
                pool_val -= out_qty * avg
            qty -= out_qty

    qty_out = _q3(qty)
    if cost_incomplete:
        return LedgerReplayResult(
            quantity=qty_out,
            avg_cost=None,
            value=None,
            cost_incomplete=True,
            first_stocked_date=first_stocked,
            last_sale_date=last_sale,
            last_movement_date=last_mv,
        )
    if qty_out == ZERO:
        return LedgerReplayResult(
            quantity=qty_out,
            avg_cost=None,
            value=Decimal("0.00"),
            cost_incomplete=False,
            first_stocked_date=first_stocked,
            last_sale_date=last_sale,
            last_movement_date=last_mv,
        )
    return LedgerReplayResult(
        quantity=qty_out,
        avg_cost=_q4(pool_val / qty),
        value=_q2(pool_val),
        cost_incomplete=False,
        first_stocked_date=first_stocked,
        last_sale_date=last_sale,
        last_movement_date=last_mv,
    )


def classify_product_status(
    *,
    quantity: Decimal,
    reorder_level: Decimal | None,
    cost_incomplete: bool,
    first_stocked_date: date | None,
    last_sale_date: date | None,
    as_of: date,
    dead_stock_days: int = 90,
) -> tuple[int | None, str | None, tuple[str, ...]]:
    """Return (days_idle, inventory_aging_bucket, flags) under O-9 rules."""
    flags: list[str] = []
    if cost_incomplete:
        flags.append("incomplete_cost")
    if quantity == ZERO:
        flags.append("stockout")
    elif reorder_level is not None and quantity <= reorder_level:
        flags.append("low_stock")
    if reorder_level is None:
        flags.append("no_reorder")

    is_new = first_stocked_date is not None and (as_of - first_stocked_date).days < dead_stock_days
    if quantity > ZERO and is_new:
        flags.append("new_item")
    elif quantity > ZERO and not is_new:
        idle_ref = last_sale_date or first_stocked_date
        if idle_ref is not None and (as_of - idle_ref).days > dead_stock_days:
            flags.append("dead_stock")

    days_idle: int | None = None
    bucket: str | None = None
    if last_sale_date is not None:
        days_idle = (as_of - last_sale_date).days
        bucket = inventory_aging_bucket(days_idle)
    elif first_stocked_date is not None:
        days_idle = (as_of - first_stocked_date).days
        bucket = "new_item" if is_new else inventory_aging_bucket(days_idle)

    return days_idle, bucket, tuple(flags)


def calculate_stock_balances(
    session: Session,
    organisation_id: uuid.UUID,
    as_of: date,
    dead_stock_days: int | None = None,
) -> list[ProductBalanceResult]:
    """Compute per-product balances and O-9 status flags from `stock_movements`."""
    if dead_stock_days is None:
        org_days = session.execute(
            select(Organisation.dead_stock_days).where(Organisation.id == organisation_id)
        ).scalar_one_or_none()
        threshold = int(org_days) if org_days is not None else 90
    else:
        threshold = dead_stock_days

    products = session.execute(
        select(Product)
        .where(Product.organisation_id == organisation_id)
        .order_by(Product.sku.asc())
    ).scalars().all()

    mv_rows = session.execute(
        select(
            StockMovement.product_id,
            StockMovement.movement_ref,
            StockMovement.movement_type,
            StockMovement.movement_date,
            StockMovement.quantity_signed,
            StockMovement.unit_cost,
        ).where(
            StockMovement.organisation_id == organisation_id,
            StockMovement.movement_date <= as_of,
        )
    ).all()

    mv_by_prod: dict[uuid.UUID, list[LedgerMovementInput]] = defaultdict(list)
    for pid, mref, mtype, mdate, qty_signed, unit_cost in mv_rows:
        mv_by_prod[pid].append(
            LedgerMovementInput(
                movement_ref=mref,
                movement_type=mtype,
                movement_date=mdate,
                quantity_signed=Decimal(qty_signed),
                unit_cost=Decimal(unit_cost) if unit_cost is not None else None,
            )
        )

    results: list[ProductBalanceResult] = []
    for prod in products:
        replay = replay_product_ledger(mv_by_prod.get(prod.id, []))
        reorder = Decimal(prod.reorder_level) if prod.reorder_level is not None else None
        days_idle, bucket, flags = classify_product_status(
            quantity=replay.quantity,
            reorder_level=reorder,
            cost_incomplete=replay.cost_incomplete,
            first_stocked_date=replay.first_stocked_date,
            last_sale_date=replay.last_sale_date,
            as_of=as_of,
            dead_stock_days=threshold,
        )
        results.append(
            ProductBalanceResult(
                product_id=prod.id,
                sku=prod.sku,
                name=prod.name,
                quantity=replay.quantity,
                avg_cost=replay.avg_cost,
                value=replay.value,
                cost_status="incomplete" if replay.cost_incomplete else "complete",
                reorder_level=_q3(reorder) if reorder is not None else None,
                first_stocked_date=replay.first_stocked_date,
                last_sale_date=replay.last_sale_date,
                last_movement_date=replay.last_movement_date,
                days_idle=days_idle,
                inventory_aging_bucket=bucket,
                flags=flags,
            )
        )
    return results


def calculate_inventory_valuation(
    session: Session,
    organisation_id: uuid.UUID,
    as_of: date,
    dead_stock_days: int | None = None,
) -> InventorySummary:
    """Summarize total known stock value and honest incomplete/status SKU lists."""
    org_days = dead_stock_days
    if org_days is None:
        val = session.execute(
            select(Organisation.dead_stock_days).where(Organisation.id == organisation_id)
        ).scalar_one_or_none()
        org_days = int(val) if val is not None else 90

    items = calculate_stock_balances(session, organisation_id, as_of, dead_stock_days=org_days)
    known_total = Decimal("0.00")
    incomplete: list[str] = []
    stockout: list[str] = []
    low_stock: list[str] = []
    dead_stock: list[str] = []
    new_items: list[str] = []
    no_reorder: list[str] = []

    for item in items:
        if item.cost_status == "incomplete" or item.value is None:
            incomplete.append(item.sku)
        else:
            known_total += item.value
        if "stockout" in item.flags:
            stockout.append(item.sku)
        if "low_stock" in item.flags:
            low_stock.append(item.sku)
        if "dead_stock" in item.flags:
            dead_stock.append(item.sku)
        if "new_item" in item.flags:
            new_items.append(item.sku)
        if "no_reorder" in item.flags:
            no_reorder.append(item.sku)

    return InventorySummary(
        as_of=as_of,
        dead_stock_days=org_days,
        status="incomplete" if incomplete else "complete",
        known_stock_value=_q2(known_total),
        incomplete_skus=tuple(sorted(incomplete)),
        stockout_skus=tuple(sorted(stockout)),
        low_stock_skus=tuple(sorted(low_stock)),
        dead_stock_skus=tuple(sorted(dead_stock)),
        new_item_skus=tuple(sorted(new_items)),
        no_reorder_skus=tuple(sorted(no_reorder)),
        items=tuple(items),
    )


def rebuild_stock_balances(
    session: Session,
    organisation_id: uuid.UUID,
    as_of: date,
) -> int:
    """Rebuild the `stock_balances` cache table strictly from append-only `stock_movements`."""
    balances = calculate_stock_balances(session, organisation_id, as_of)
    session.execute(
        delete(StockBalance).where(StockBalance.organisation_id == organisation_id)
    )
    now_utc = datetime.now(UTC)
    for b in balances:
        session.add(
            StockBalance(
                product_id=b.product_id,
                organisation_id=organisation_id,
                quantity=b.quantity,
                avg_cost=b.avg_cost,
                value=b.value,
                last_movement_date=b.last_movement_date,
                status=b.cost_status,
                updated_at=now_utc,
            )
        )
    session.flush()
    return len(balances)
