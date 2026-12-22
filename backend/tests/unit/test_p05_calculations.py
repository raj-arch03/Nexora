"""Unit tests for P05 deterministic finance & inventory rules (no DB required)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.services.finance import classify_aging_bucket
from app.services.inventory import (
    LedgerMovementInput,
    classify_product_status,
    inventory_aging_bucket,
    replay_product_ledger,
)


def test_weighted_average_worked_example_bb_pen_001() -> None:
    """Matches docs/BUSINESS_CALCULATIONS.md §1.4: 30@75 + 40@80 - 20 - 8 = 42, ₹3,270.00."""
    movements = [
        LedgerMovementInput("MV-1", "opening", date(2026, 10, 1), Decimal("30"), Decimal("75")),
        LedgerMovementInput(
            "MV-2", "purchase_receipt", date(2026, 10, 5), Decimal("40"), Decimal("80")
        ),
        LedgerMovementInput("MV-3", "sale", date(2026, 10, 12), Decimal("-20"), None),
        LedgerMovementInput("MV-4", "sale", date(2026, 10, 20), Decimal("-8"), None),
    ]
    res = replay_product_ledger(movements)
    assert res.cost_incomplete is False
    assert res.quantity == Decimal("42.000")
    assert res.avg_cost == Decimal("77.8571")
    assert res.value == Decimal("3270.00")
    assert res.first_stocked_date == date(2026, 10, 1)
    assert res.last_sale_date == date(2026, 10, 20)


def test_missing_cost_inflow_marks_valuation_incomplete() -> None:
    movements = [
        LedgerMovementInput("MV-1", "opening", date(2025, 3, 1), Decimal("12"), None),
    ]
    res = replay_product_ledger(movements)
    assert res.cost_incomplete is True
    assert res.quantity == Decimal("12.000")
    assert res.avg_cost is None
    assert res.value is None


def test_stockout_has_zero_value_and_null_avg_cost() -> None:
    movements = [
        LedgerMovementInput("MV-1", "opening", date(2026, 10, 1), Decimal("12"), Decimal("175")),
        LedgerMovementInput("MV-2", "sale", date(2026, 10, 14), Decimal("-10"), None),
        LedgerMovementInput("MV-3", "write_off", date(2026, 10, 25), Decimal("-2"), None),
    ]
    res = replay_product_ledger(movements)
    assert res.cost_incomplete is False
    assert res.quantity == Decimal("0.000")
    assert res.avg_cost is None
    assert res.value == Decimal("0.00")


def test_negative_stock_raises_value_error() -> None:
    movements = [
        LedgerMovementInput("MV-1", "opening", date(2026, 10, 1), Decimal("5"), Decimal("50")),
        LedgerMovementInput("MV-2", "sale", date(2026, 10, 2), Decimal("-6"), None),
    ]
    with pytest.raises(ValueError, match="Negative stock"):
        replay_product_ledger(movements)


def test_same_day_inflow_precedes_outflow() -> None:
    movements = [
        LedgerMovementInput("MV-2", "sale", date(2026, 10, 1), Decimal("-5"), None),
        LedgerMovementInput(
            "MV-1", "purchase_receipt", date(2026, 10, 1), Decimal("10"), Decimal("100")
        ),
    ]
    res = replay_product_ledger(movements)
    assert res.quantity == Decimal("5.000")
    assert res.value == Decimal("500.00")


def test_dead_stock_and_new_item_grace_rules_o9() -> None:
    as_of = date(2026, 10, 31)
    # 172 days since last sale -> dead stock, 91_to_180 bucket
    idle, bucket, flags = classify_product_status(
        quantity=Decimal("18"),
        reorder_level=Decimal("10"),
        cost_incomplete=False,
        first_stocked_date=date(2025, 1, 1),
        last_sale_date=date(2026, 5, 12),
        as_of=as_of,
        dead_stock_days=90,
    )
    assert idle == 172
    assert bucket == "91_to_180"
    assert "dead_stock" in flags

    # Stocked 21 days ago with 0 sales -> new_item grace period, NOT dead_stock
    idle_new, bucket_new, flags_new = classify_product_status(
        quantity=Decimal("20"),
        reorder_level=Decimal("10"),
        cost_incomplete=False,
        first_stocked_date=date(2026, 10, 10),
        last_sale_date=None,
        as_of=as_of,
        dead_stock_days=90,
    )
    assert idle_new == 21
    assert bucket_new == "new_item"
    assert "new_item" in flags_new
    assert "dead_stock" not in flags_new

    # Unset reorder level -> no_reorder (never treated as 0)
    _, _, flags_no_ro = classify_product_status(
        quantity=Decimal("12"),
        reorder_level=None,
        cost_incomplete=True,
        first_stocked_date=date(2025, 3, 1),
        last_sale_date=None,
        as_of=as_of,
        dead_stock_days=90,
    )
    assert "no_reorder" in flags_no_ro
    assert "incomplete_cost" in flags_no_ro


@pytest.mark.parametrize(
    ("due", "expected_dpd", "expected_bucket"),
    [
        (None, None, "no_due_date"),
        (date(2026, 11, 11), 0, "not_yet_due"),
        (date(2026, 10, 31), 0, "not_yet_due"),
        (date(2026, 10, 18), 13, "1_to_30"),
        (date(2026, 9, 4), 57, "31_to_60"),
        (date(2026, 8, 15), 77, "61_to_90"),
        (date(2026, 6, 9), 144, "over_90"),
    ],
)
def test_ar_ap_aging_buckets_o9(
    due: date | None, expected_dpd: int | None, expected_bucket: str
) -> None:
    dpd, bucket = classify_aging_bucket(due, date(2026, 10, 31))
    assert dpd == expected_dpd
    assert bucket == expected_bucket


@pytest.mark.parametrize(
    ("days_idle", "bucket"),
    [
        (0, "0_to_30"),
        (30, "0_to_30"),
        (31, "31_to_60"),
        (60, "31_to_60"),
        (61, "61_to_90"),
        (90, "61_to_90"),
        (91, "91_to_180"),
        (180, "91_to_180"),
        (181, "over_180"),
    ],
)
def test_inventory_aging_buckets_o9(days_idle: int, bucket: str) -> None:
    assert inventory_aging_bucket(days_idle) == bucket
