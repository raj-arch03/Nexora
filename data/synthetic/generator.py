"""Reproducible synthetic data generator for Bluebird Stationers (P05).

Generates ~22 months (2025-01 through 2026-10) of fictional, internally
consistent business records using Python stdlib only and a fixed seed.

Zero real business or personal data. All money/quantity math uses exact Decimal.

Outputs (written to data/synthetic/generated/ which is gitignored):
- bluebird_v1_dataset.json       (rows for all P05 tables except derived stock_balances/forecasts)
- bluebird_v1_ground_truth.json  (checksum, counts, expected KPIs, worked examples, planted cases)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import uuid
from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

DATASET_VERSION = "bluebird-v1.0.0"
DEFAULT_SEED = 20261031
AS_OF_DATE = date(2026, 10, 31)
PERIOD_START = date(2025, 1, 1)
PERIOD_END_EXCLUSIVE = date(2026, 11, 1)
DEAD_STOCK_DAYS = 90
SOURCE_REF = f"{DATASET_VERSION}:seed={DEFAULT_SEED}"

NAMESPACE = uuid.UUID("7f3d9a12-6e4c-4b88-9d21-51a4c0f8b201")

TWO_DP = Decimal("0.01")
THREE_DP = Decimal("0.001")
FOUR_DP = Decimal("0.0001")
ZERO = Decimal("0")

SEASONALITY: dict[str, Decimal] = {
    "01": Decimal("0.92"),
    "02": Decimal("0.89"),
    "03": Decimal("1.04"),
    "04": Decimal("0.96"),
    "05": Decimal("0.84"),
    "06": Decimal("1.08"),
    "07": Decimal("1.24"),
    "08": Decimal("1.18"),
    "09": Decimal("1.22"),
    "10": Decimal("1.32"),
    "11": Decimal("1.05"),
    "12": Decimal("0.90"),
}

MONTHS: list[str] = [
    f"{year}-{month:02d}"
    for year, month in (
        [(2025, m) for m in range(1, 13)] + [(2026, m) for m in range(1, 11)]
    )
]

MOVEMENT_TYPE_RANK: dict[str, int] = {
    "opening": 0,
    "purchase_receipt": 1,
    "customer_return": 2,
    "adjustment": 3,
    "sale": 4,
    "supplier_return": 5,
    "write_off": 6,
}


def q2(value: Decimal) -> Decimal:
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def q3(value: Decimal) -> Decimal:
    return value.quantize(THREE_DP, rounding=ROUND_HALF_UP)


def q4(value: Decimal) -> Decimal:
    return value.quantize(FOUR_DP, rounding=ROUND_HALF_UP)


def det_uuid(kind: str, key: str, seed: int) -> str:
    return str(uuid.uuid5(NAMESPACE, f"{DATASET_VERSION}:{seed}:{kind}:{key}"))


def fmt_dec(value: Decimal | None, places: int = 2) -> str | None:
    if value is None:
        return None
    if places == 2:
        return str(q2(value))
    if places == 3:
        return str(q3(value))
    return str(q4(value))


def aging_bucket(due_date_str: str | None, as_of: date) -> tuple[int | None, str]:
    if due_date_str is None:
        return None, "no_due_date"
    due = date.fromisoformat(due_date_str)
    delta = (as_of - due).days
    if delta <= 0:
        return 0, "not_yet_due"
    if delta <= 30:
        return delta, "1_to_30"
    if delta <= 60:
        return delta, "31_to_60"
    if delta <= 90:
        return delta, "61_to_90"
    return delta, "over_90"


def inventory_aging_bucket(days_idle: int) -> str:
    if days_idle <= 30:
        return "0_to_30"
    if days_idle <= 60:
        return "31_to_60"
    if days_idle <= 90:
        return "61_to_90"
    if days_idle <= 180:
        return "91_to_180"
    return "over_180"


def generate_dataset(seed: int = DEFAULT_SEED) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build the complete Bluebird Stationers dataset and its ground truth."""
    rng = random.Random(seed)
    source_ref = f"{DATASET_VERSION}:seed={seed}"

    def uid(kind: str, key: str) -> str:
        return det_uuid(kind, key, seed)

    org_id = uid("org", "bluebird-stationers")
    organisations = [
        {
            "id": org_id,
            "slug": "bluebird-stationers",
            "name": "Bluebird Stationers (Synthetic Demo)",
            "business_type": "Wholesale & Retail Stationery SME",
            "industry": "Stationery & Office Supplies",
            "city": "Bhubaneswar, Odisha",
            "timezone": "Asia/Kolkata",
            "currency": "INR",
            "dead_stock_days": DEAD_STOCK_DAYS,
            "is_synthetic": True,
            "source_type": "system",
            "source_ref": source_ref,
        }
    ]

    branches = [
        {
            "id": uid("branch", "BR-BBSR"),
            "organisation_id": org_id,
            "code": "BR-BBSR",
            "name": "Bhubaneswar HQ & Store",
            "city": "Bhubaneswar",
            "operating_hours": "Mon-Sat, 09:30-20:00 IST",
            "is_active": True,
            "source_type": "system",
            "source_ref": source_ref,
        },
        {
            "id": uid("branch", "BR-CTC"),
            "organisation_id": org_id,
            "code": "BR-CTC",
            "name": "Cuttack Distribution Outlet",
            "city": "Cuttack",
            "operating_hours": "Mon-Sat, 10:00-19:30 IST",
            "is_active": True,
            "source_type": "system",
            "source_ref": source_ref,
        },
    ]
    branch_by_code = {b["code"]: b["id"] for b in branches}

    cat_names = ["Writing", "Paper", "Desk Tools", "Filing", "Packaging"]
    product_categories = [
        {
            "id": uid("prod_cat", name),
            "organisation_id": org_id,
            "name": name,
            "source_type": "system",
            "source_ref": source_ref,
        }
        for name in cat_names
    ]
    cat_by_name = {c["name"]: c["id"] for c in product_categories}

    supplier_specs = [
        ("SUP-01", "PaperWorld", "Kolkata", "Paper & Notebooks", 5),
        ("SUP-02", "InkCraft India", "Pune", "Writing Instruments", 7),
        ("SUP-03", "DeskPro Goods", "Ahmedabad", "Desk Tools", 6),
        ("SUP-04", "BindMate Supplies", "Hyderabad", "Filing & Folders", 8),
        ("SUP-05", "PackFast Logistics", "Cuttack", "Packaging", 3),
        ("SUP-06", "PaperWorld Distributors", "Kolkata", "Paper (Possible duplicate review)", 5),
    ]
    suppliers = [
        {
            "id": uid("supplier", code),
            "organisation_id": org_id,
            "code": code,
            "name": name,
            "city": city,
            "category_focus": focus,
            "lead_time_days": lead,
            "is_active": True,
            "source_type": "system",
            "source_ref": source_ref,
        }
        for code, name, city, focus, lead in supplier_specs
    ]
    sup_by_code = {s["code"]: s["id"] for s in suppliers}

    # (sku, name, category, sup_code, unit_price, unit_cost_base, reorder_level, unit, launched)
    product_specs: list[
        tuple[str, str, str, str, Decimal | None, Decimal | None, Decimal | None, str, str]
    ] = [
        (
            "BB-PEN-001",
            "Blue Gel Pen (Box of 10)",
            "Writing",
            "SUP-02",
            Decimal("120.00"),
            Decimal("75.0000"),
            Decimal("50.000"),
            "box",
            "2024-06-01",
        ),
        (
            "BB-NBK-014",
            "A5 Ruled Notebook",
            "Paper",
            "SUP-01",
            Decimal("65.00"),
            Decimal("42.0000"),
            Decimal("60.000"),
            "pcs",
            "2024-06-01",
        ),
        (
            "BB-PAP-100",
            "A4 Copier Paper Ream (500 sheets)",
            "Paper",
            "SUP-01",
            Decimal("310.00"),
            Decimal("240.0000"),
            Decimal("40.000"),
            "ream",
            "2024-06-01",
        ),
        (
            "BB-STP-007",
            "Heavy-Duty Stapler",
            "Desk Tools",
            "SUP-03",
            Decimal("180.00"),
            Decimal("118.0000"),
            Decimal("20.000"),
            "pcs",
            "2024-06-01",
        ),
        (
            "BB-MRK-022",
            "Whiteboard Marker Set (4 colours)",
            "Writing",
            "SUP-02",
            Decimal("145.00"),
            Decimal("92.0000"),
            Decimal("35.000"),
            "set",
            "2024-06-01",
        ),
        (
            "BB-FIL-019",
            "Box Lever Arch File",
            "Filing",
            "SUP-04",
            Decimal("210.00"),
            Decimal("140.0000"),
            Decimal("25.000"),
            "pcs",
            "2024-06-01",
        ),
        (
            "BB-HLT-011",
            "Pastel Highlighter Pack",
            "Writing",
            "SUP-02",
            Decimal("95.00"),
            Decimal("58.0000"),
            Decimal("30.000"),
            "pack",
            "2024-06-01",
        ),
        (
            "BB-PCK-031",
            "Corrugated Dispatch Box (Medium)",
            "Packaging",
            "SUP-05",
            Decimal("48.00"),
            Decimal("31.0000"),
            Decimal("80.000"),
            "pcs",
            "2024-06-01",
        ),
        (
            "BB-STK-009",
            "Sticky Note Cube (400 sheets)",
            "Paper",
            "SUP-01",
            Decimal("85.00"),
            Decimal("51.0000"),
            Decimal("25.000"),
            "cube",
            "2024-06-01",
        ),
        (
            "BB-INK-030",
            "Refill Ink Cartridge (Black)",
            "Writing",
            "SUP-02",
            Decimal("260.00"),
            Decimal("175.0000"),
            Decimal("15.000"),
            "pcs",
            "2024-06-01",
        ),
        (
            "BB-CRT-088",
            "Archival Ledger Binder (Legacy)",
            "Filing",
            "SUP-04",
            Decimal("420.00"),
            Decimal("280.0000"),
            Decimal("10.000"),
            "pcs",
            "2024-06-01",
        ),
        (
            "BB-NEW-050",
            "Neon Gel Highlighter (New Launch)",
            "Writing",
            "SUP-02",
            Decimal("110.00"),
            Decimal("68.0000"),
            Decimal("10.000"),
            "pack",
            "2026-10-10",
        ),
        (
            "BB-SPC-021",
            "Specialty Embossed Folder",
            "Filing",
            "SUP-04",
            None,  # Deliberately missing price
            None,  # Deliberately missing cost (incomplete valuation)
            None,  # Deliberately unset reorder level (no_reorder)
            "pcs",
            "2025-03-01",
        ),
    ]

    products = [
        {
            "id": uid("product", sku),
            "organisation_id": org_id,
            "category_id": cat_by_name[cat],
            "supplier_id": sup_by_code[sup_code],
            "sku": sku,
            "name": name,
            "unit_price": fmt_dec(price, 2),
            "reorder_level": fmt_dec(reorder, 3),
            "unit": unit,
            "launched_date": launched,
            "is_active": True,
            "source_type": "system",
            "source_ref": source_ref,
        }
        for sku, name, cat, sup_code, price, _cost, reorder, unit, launched in product_specs
    ]
    prod_by_sku = {p["sku"]: p for p in products}
    prod_spec_by_sku = {s[0]: s for s in product_specs}

    customer_specs = [
        ("C-001", "Kalinga Academy Trust", "Champions", "School", "Bhubaneswar", "2024-04-12", "BR-BBSR"),
        ("C-002", "Utkal Tech Parks Pvt", "Champions", "Office", "Bhubaneswar", "2024-06-03", "BR-BBSR"),
        ("C-003", "Mahanadi Print House", "Loyal", "Wholesale", "Cuttack", "2024-08-19", "BR-CTC"),
        ("C-004", "BrightSteps Public School", "Loyal", "School", "Cuttack", "2025-01-10", "BR-CTC"),
        ("C-005", "EastCoast Advisory LLP", "Loyal", "Office", "Bhubaneswar", "2025-02-21", "BR-BBSR"),
        ("C-006", "Corner Book Depot", "At Risk", "Retail", "Cuttack", "2024-11-05", "BR-CTC"),
        ("C-007", "Surya Civic Offices", "Champions", "Office", "Bhubaneswar", "2025-03-14", "BR-BBSR"),
        ("C-008", "PixelCraft Co-Working", "New", "Office", "Bhubaneswar", "2026-08-08", "BR-BBSR"),
        ("C-009", "Harbour Retail Mart", "Lapsed", "Retail", "Puri", "2024-05-25", "BR-CTC"),
        ("C-010", "Nandan Coaching Centre", "At Risk", "School", "Bhubaneswar", "2025-05-11", "BR-BBSR"),
    ]
    customers = [
        {
            "id": uid("customer", ref),
            "organisation_id": org_id,
            "branch_id": branch_by_code[bcode],
            "customer_ref": ref,
            "name": name,
            "segment": segment,
            "customer_type": ctype,
            "city": city,
            "joined_date": joined,
            "source_type": "system",
            "source_ref": source_ref,
        }
        for ref, name, segment, ctype, city, joined, bcode in customer_specs
    ]
    cust_by_ref = {c["customer_ref"]: c for c in customers}

    accounts = [
        {
            "id": uid("account", "CASH-MAIN"),
            "organisation_id": org_id,
            "code": "CASH-MAIN",
            "name": "Main Cash Register",
            "account_type": "cash",
            "opening_balance": "45000.00",
            "opening_date": "2025-01-01",
            "currency": "INR",
            "source_type": "system",
            "source_ref": source_ref,
        },
        {
            "id": uid("account", "BANK-MAIN"),
            "organisation_id": org_id,
            "code": "BANK-MAIN",
            "name": "Synthetic Current Bank Account",
            "account_type": "bank",
            "opening_balance": "320000.00",
            "opening_date": "2025-01-01",
            "currency": "INR",
            "source_type": "system",
            "source_ref": source_ref,
        },
    ]
    acc_by_code = {a["code"]: a["id"] for a in accounts}

    tx_cat_specs = [
        ("Sales Receipt", "income", True),
        ("Rent", "expense", True),
        ("Salaries", "expense", True),
        ("Utilities", "expense", True),
        ("Logistics", "expense", True),
        ("Marketing", "expense", True),
        ("Tax Payment", "expense", False),
        ("Owner Withdrawal", "expense", False),
    ]
    transaction_categories = [
        {
            "id": uid("tx_cat", name),
            "organisation_id": org_id,
            "name": name,
            "kind": kind,
            "is_operating": is_op,
            "source_type": "system",
            "source_ref": source_ref,
        }
        for name, kind, is_op in tx_cat_specs
    ]
    tx_cat_by_name = {c["name"]: c["id"] for c in transaction_categories}

    # Pre-Oct-2026 target closing balances (2026-09-30) so Oct 2026 worked examples are exact.
    oct_opening_targets: dict[str, Decimal] = {
        "BB-PEN-001": Decimal("30"),
        "BB-NBK-014": Decimal("65"),
        "BB-PAP-100": Decimal("60"),
        "BB-STP-007": Decimal("48"),
        "BB-MRK-022": Decimal("70"),
        "BB-FIL-019": Decimal("55"),
        "BB-HLT-011": Decimal("64"),
        "BB-PCK-031": Decimal("90"),
        "BB-STK-009": Decimal("50"),
        "BB-INK-030": Decimal("12"),
    }

    # Regular priced SKUs sold in 2025-01 .. 2026-09.
    active_skus = list(oct_opening_targets.keys())

    sales: list[dict[str, Any]] = []
    sale_items: list[dict[str, Any]] = []
    stock_movements: list[dict[str, Any]] = []
    purchase_orders: list[dict[str, Any]] = []
    purchase_order_items: list[dict[str, Any]] = []
    financial_transactions: list[dict[str, Any]] = []
    expenses: list[dict[str, Any]] = []
    invoices: list[dict[str, Any]] = []
    invoice_items: list[dict[str, Any]] = []
    payments: list[dict[str, Any]] = []
    payment_allocations: list[dict[str, Any]] = []

    mv_seq = 1
    sale_seq = 1001
    exp_seq = 5001
    tx_seq = 7001
    po_seq = 1

    # Running qty tracker for active SKUs so stock never drops below zero during generation.
    running_qty: dict[str, Decimal] = {}

    def add_movement(
        sku: str,
        movement_type: str,
        qty_signed: Decimal,
        unit_cost: Decimal | None,
        mv_date: str,
        reason: str | None = None,
        ref_type: str | None = None,
        ref_id: str | None = None,
        explicit_ref: str | None = None,
    ) -> dict[str, Any]:
        nonlocal mv_seq
        ref = explicit_ref or f"MV-{mv_seq:04d}"
        mv_seq += 1
        row = {
            "id": uid("movement", ref),
            "organisation_id": org_id,
            "product_id": prod_by_sku[sku]["id"],
            "movement_ref": ref,
            "movement_type": movement_type,
            "quantity_signed": fmt_dec(qty_signed, 3),
            "unit_cost": fmt_dec(unit_cost, 4),
            "movement_date": mv_date,
            "reason": reason,
            "reference_type": ref_type,
            "reference_id": ref_id,
            "source_type": "system",
            "source_ref": source_ref,
        }
        stock_movements.append(row)
        running_qty[sku] = running_qty.get(sku, ZERO) + qty_signed
        return row

    def add_sale_with_lines(
        sale_number: str,
        sale_date: str,
        customer_ref: str,
        status: str,
        payment_status: str,
        lines_spec: list[tuple[str, Decimal, Decimal, Decimal, Decimal | None]],
        refund_of_sale_id: str | None = None,
        record_stock: bool = True,
    ) -> str:
        cust = cust_by_ref[customer_ref]
        sale_id = uid("sale", sale_number)
        sales.append(
            {
                "id": sale_id,
                "organisation_id": org_id,
                "branch_id": cust["branch_id"],
                "customer_id": cust["id"],
                "sale_number": sale_number,
                "sale_date": sale_date,
                "status": status,
                "refund_of_sale_id": refund_of_sale_id,
                "payment_status": payment_status,
                "currency": "INR",
                "source_type": "system",
                "source_ref": source_ref,
            }
        )
        for line_no, (sku, qty, unit_price, discount, cost_at_sale) in enumerate(lines_spec, 1):
            gross = qty * unit_price
            line_net = q2(gross - discount)
            tax_amt = q2(line_net * Decimal("0.12"))
            sale_items.append(
                {
                    "id": uid("sale_item", f"{sale_number}:{line_no}"),
                    "organisation_id": org_id,
                    "sale_id": sale_id,
                    "product_id": prod_by_sku[sku]["id"],
                    "line_number": line_no,
                    "quantity": fmt_dec(qty, 3),
                    "unit_price": fmt_dec(unit_price, 2),
                    "discount": fmt_dec(discount, 2),
                    "line_net": fmt_dec(line_net, 2),
                    "tax_amount": fmt_dec(tax_amt, 2),
                    "unit_cost_at_sale": fmt_dec(cost_at_sale, 4),
                    "source_type": "system",
                    "source_ref": source_ref,
                }
            )
            if record_stock and status == "completed":
                add_movement(
                    sku=sku,
                    movement_type="sale",
                    qty_signed=-qty,
                    unit_cost=cost_at_sale,
                    mv_date=sale_date,
                    ref_type="sale",
                    ref_id=sale_number,
                )
            elif record_stock and status == "refund":
                add_movement(
                    sku=sku,
                    movement_type="customer_return",
                    qty_signed=qty,
                    unit_cost=cost_at_sale,
                    mv_date=sale_date,
                    reason="Customer return linked to original sale",
                    ref_type="sale_refund",
                    ref_id=sale_number,
                )
        return sale_id

    def add_po_single(
        po_number: str,
        sup_code: str,
        order_date: str,
        expected_date: str,
        status: str,
        sku: str,
        qty_ordered: Decimal,
        qty_received: Decimal,
        unit_cost: Decimal,
        receipt_date: str | None = None,
    ) -> str:
        po_id = uid("po", po_number)
        purchase_orders.append(
            {
                "id": po_id,
                "organisation_id": org_id,
                "supplier_id": sup_by_code[sup_code],
                "po_number": po_number,
                "order_date": order_date,
                "expected_date": expected_date,
                "status": status,
                "currency": "INR",
                "source_type": "system",
                "source_ref": source_ref,
            }
        )
        purchase_order_items.append(
            {
                "id": uid("po_item", f"{po_number}:1"),
                "organisation_id": org_id,
                "purchase_order_id": po_id,
                "product_id": prod_by_sku[sku]["id"],
                "line_number": 1,
                "quantity_ordered": fmt_dec(qty_ordered, 3),
                "quantity_received": fmt_dec(qty_received, 3),
                "unit_cost": fmt_dec(unit_cost, 4),
                "source_type": "system",
                "source_ref": source_ref,
            }
        )
        if qty_received > ZERO and receipt_date is not None:
            add_movement(
                sku=sku,
                movement_type="purchase_receipt",
                qty_signed=qty_received,
                unit_cost=unit_cost,
                mv_date=receipt_date,
                ref_type="purchase_order",
                ref_id=po_number,
            )
        return po_id

    def add_expense(
        exp_date: str,
        category_name: str,
        is_operating: bool,
        amount: Decimal,
        payment_status: str,
        description: str,
        branch_code: str,
    ) -> None:
        nonlocal exp_seq, tx_seq
        exp_ref = f"EXP-{exp_seq}"
        tx_ref = f"TX-{tx_seq}"
        exp_seq += 1
        tx_seq += 1
        tx_id = uid("fin_tx", tx_ref)
        financial_transactions.append(
            {
                "id": tx_id,
                "organisation_id": org_id,
                "branch_id": branch_by_code[branch_code],
                "account_id": acc_by_code["BANK-MAIN"],
                "category_id": tx_cat_by_name[category_name],
                "transaction_ref": tx_ref,
                "transaction_date": exp_date,
                "kind": "expense",
                "amount": fmt_dec(amount, 2),
                "description": description,
                "payment_status": payment_status,
                "currency": "INR",
                "source_type": "system",
                "source_ref": source_ref,
            }
        )
        expenses.append(
            {
                "id": uid("expense", exp_ref),
                "organisation_id": org_id,
                "branch_id": branch_by_code[branch_code],
                "category_id": tx_cat_by_name[category_name],
                "financial_transaction_id": tx_id,
                "expense_ref": exp_ref,
                "expense_date": exp_date,
                "is_operating": is_operating,
                "amount": fmt_dec(amount, 2),
                "payment_status": payment_status,
                "description": description,
                "currency": "INR",
                "source_type": "system",
                "source_ref": source_ref,
            }
        )

    # 1. Opening stock on 2025-01-01 (plus BB-SPC-021 on 2025-03-01 with NULL cost).
    for sku in active_skus:
        base_cost = prod_spec_by_sku[sku][5]
        open_qty = Decimal("600") if sku == "BB-PCK-031" else Decimal("320")
        if sku == "BB-INK-030":
            open_qty = Decimal("140")
        add_movement(
            sku=sku,
            movement_type="opening",
            qty_signed=open_qty,
            unit_cost=base_cost,
            mv_date="2025-01-01",
            ref_type="opening",
            ref_id="OP-2025-01",
        )

    # Legacy dead-stock SKU opened 2025-01-01 (25 pcs @ 280.00 -> sold 4 in Nov 2025, 3 in May 2026 -> 18 left)
    add_movement(
        sku="BB-CRT-088",
        movement_type="opening",
        qty_signed=Decimal("25"),
        unit_cost=Decimal("280.0000"),
        mv_date="2025-01-01",
        ref_type="opening",
        ref_id="OP-2025-01",
    )

    # Missing-cost SKU (deliberately unit_cost=None, reorder_level=None, unit_price=None)
    add_movement(
        sku="BB-SPC-021",
        movement_type="opening",
        qty_signed=Decimal("12"),
        unit_cost=None,
        mv_date="2025-03-01",
        ref_type="opening",
        ref_id="OP-2025-03",
    )

    # 2. Generate 21 historical months (2025-01 .. 2026-09).
    pre_oct_months = MONTHS[:-1]
    aug_ref_sale_id: str | None = None
    aug_ref_cust_ref: str | None = None
    aug_ref_sale_line: tuple[str, Decimal, Decimal, Decimal, Decimal | None] | None = None

    for m_idx, month in enumerate(pre_oct_months):
        mm = month[5:7]
        seasonal = SEASONALITY[mm]
        growth = Decimal("1") + Decimal(m_idx) * Decimal("0.018")
        orders_in_month = 16 + (m_idx % 3)

        # Keep stock buffered mid-month by replenishing any SKU below a safe threshold.
        for sku in active_skus:
            low_buf = Decimal("260") if sku == "BB-PCK-031" else Decimal("180")
            if sku == "BB-INK-030":
                low_buf = Decimal("90")
            if running_qty[sku] < low_buf:
                spec = prod_spec_by_sku[sku]
                restock_qty = Decimal("420") if sku == "BB-PCK-031" else Decimal("220")
                if sku == "BB-INK-030":
                    restock_qty = Decimal("100")
                if month == "2026-09":
                    # Avoid over-buying in Sep right before exact Oct opening reconciliation.
                    restock_qty = max(oct_opening_targets[sku] + Decimal("60") - running_qty[sku], Decimal("20"))
                po_num = f"PO-{month[:4]}-H{po_seq:03d}"
                po_seq += 1
                assert spec[5] is not None
                add_po_single(
                    po_number=po_num,
                    sup_code=spec[3],
                    order_date=f"{month}-01",
                    expected_date=f"{month}-03",
                    status="received",
                    sku=sku,
                    qty_ordered=restock_qty,
                    qty_received=restock_qty,
                    unit_cost=spec[5],
                    receipt_date=f"{month}-02",
                )

        for i in range(orders_in_month):
            if month <= "2025-11" and i == 0:
                cust_ref = "C-009"  # Lapsed customer buys early, then stops
            else:
                pool = [
                    c["customer_ref"]
                    for c in customers
                    if c["customer_ref"] != "C-009"
                    and (month >= "2026-08" or c["customer_ref"] != "C-008")
                ]
                cust_ref = rng.choice(pool)

            line_count = 2 + rng.randint(0, 1)
            chosen_skus = rng.sample(active_skus, k=line_count)
            lines_spec: list[tuple[str, Decimal, Decimal, Decimal, Decimal | None]] = []

            for sku in chosen_skus:
                spec = prod_spec_by_sku[sku]
                price = spec[4]
                cost = spec[5]
                assert price is not None and cost is not None
                cat = spec[2]
                base_qty = 45 if cat == "Packaging" else 34 if cat == "Paper" else 26
                raw_qty = Decimal(str(round(base_qty * float(seasonal) * float(growth) * (0.65 + rng.random() * 0.65))))
                qty = max(Decimal("4"), raw_qty)
                if qty > running_qty[sku] - Decimal("5"):
                    # Keep safe buffer so ledger never dips negative.
                    continue
                discount = q2(qty * price * Decimal("0.05")) if rng.random() > 0.78 else ZERO
                lines_spec.append((sku, qty, price, discount, cost))

            # Fallback single line if buffer skipped every candidate.
            if not lines_spec:
                spec = prod_spec_by_sku["BB-PCK-031"]
                if running_qty["BB-PCK-031"] > Decimal("8"):
                    assert spec[4] is not None and spec[5] is not None
                    lines_spec.append(("BB-PCK-031", Decimal("4"), spec[4], ZERO, spec[5]))

            if not lines_spec:
                continue

            day = f"{min(28, 3 + i * 3 + rng.randint(0, 1)):02d}"
            sale_num = f"BS-{month.replace('-', '')}-{sale_seq}"
            sale_seq += 1

            status = "cancelled" if (month == "2026-09" and i == 4) else "completed"
            pay_status = "unpaid" if (month >= "2026-09" and i % 4 == 1) else "paid"
            sid = add_sale_with_lines(
                sale_number=sale_num,
                sale_date=f"{month}-{day}",
                customer_ref=cust_ref,
                status=status,
                payment_status=pay_status,
                lines_spec=lines_spec,
            )

            # Capture one completed Aug 2026 sale to refund partially in Sep 2026 (cross-month proof).
            if month == "2026-08" and status == "completed" and aug_ref_sale_id is None:
                first_sku, first_qty, first_price, _disc, first_cost = lines_spec[0]
                if first_qty >= Decimal("4"):
                    aug_ref_sale_id = sid
                    aug_ref_cust_ref = cust_ref
                    aug_ref_sale_line = (first_sku, Decimal("2"), first_price, ZERO, first_cost)

            # Record cash income transaction for paid completed sales.
            if status == "completed" and pay_status == "paid":
                net = sum((q2(q * p - d) for _, q, p, d, _ in lines_spec), ZERO)
                tx_ref = f"TX-{tx_seq}"
                tx_seq += 1
                financial_transactions.append(
                    {
                        "id": uid("fin_tx", tx_ref),
                        "organisation_id": org_id,
                        "branch_id": cust_by_ref[cust_ref]["branch_id"],
                        "account_id": acc_by_code["BANK-MAIN"],
                        "category_id": tx_cat_by_name["Sales Receipt"],
                        "transaction_ref": tx_ref,
                        "transaction_date": f"{month}-{day}",
                        "kind": "income",
                        "amount": fmt_dec(net, 2),
                        "description": f"Receipt for {sale_num}",
                        "payment_status": "paid",
                        "currency": "INR",
                        "source_type": "system",
                        "source_ref": source_ref,
                    }
                )

        # Planted legacy SKU sales: Nov 2025 (4 pcs) and final sale 2026-05-12 (3 pcs) -> 18 left!
        if month == "2025-11":
            add_sale_with_lines(
                sale_number="BS-202511-LEGACY",
                sale_date="2025-11-18",
                customer_ref="C-003",
                status="completed",
                payment_status="paid",
                lines_spec=[("BB-CRT-088", Decimal("4"), Decimal("420.00"), ZERO, Decimal("280.0000"))],
            )
            tx_ref = f"TX-{tx_seq}"
            tx_seq += 1
            financial_transactions.append(
                {
                    "id": uid("fin_tx", tx_ref),
                    "organisation_id": org_id,
                    "branch_id": branch_by_code["BR-CTC"],
                    "account_id": acc_by_code["BANK-MAIN"],
                    "category_id": tx_cat_by_name["Sales Receipt"],
                    "transaction_ref": tx_ref,
                    "transaction_date": "2025-11-18",
                    "kind": "income",
                    "amount": "1680.00",
                    "description": "Receipt for BS-202511-LEGACY",
                    "payment_status": "paid",
                    "currency": "INR",
                    "source_type": "system",
                    "source_ref": source_ref,
                }
            )
        if month == "2026-05":
            add_sale_with_lines(
                sale_number="BS-202605-1091",
                sale_date="2026-05-12",
                customer_ref="C-003",
                status="completed",
                payment_status="paid",
                lines_spec=[("BB-CRT-088", Decimal("3"), Decimal("420.00"), ZERO, Decimal("280.0000"))],
            )
            tx_ref = f"TX-{tx_seq}"
            tx_seq += 1
            financial_transactions.append(
                {
                    "id": uid("fin_tx", tx_ref),
                    "organisation_id": org_id,
                    "branch_id": branch_by_code["BR-CTC"],
                    "account_id": acc_by_code["BANK-MAIN"],
                    "category_id": tx_cat_by_name["Sales Receipt"],
                    "transaction_ref": tx_ref,
                    "transaction_date": "2026-05-12",
                    "kind": "income",
                    "amount": "1260.00",
                    "description": "Receipt for BS-202605-1091",
                    "payment_status": "paid",
                    "currency": "INR",
                    "source_type": "system",
                    "source_ref": source_ref,
                }
            )

        # Cross-month refund in 2026-09 linked to the captured 2026-08 sale (date-of-refund rule).
        if (
            month == "2026-09"
            and aug_ref_sale_id is not None
            and aug_ref_cust_ref is not None
            and aug_ref_sale_line is not None
        ):
            add_sale_with_lines(
                sale_number="BS-202609-R101",
                sale_date="2026-09-14",
                customer_ref=aug_ref_cust_ref,
                status="refund",
                payment_status="paid",
                lines_spec=[aug_ref_sale_line],
                refund_of_sale_id=aug_ref_sale_id,
            )

        # Monthly operating + non-operating expenses (realistic small-shop overhead).
        rent = Decimal("18000.00")
        salaries = Decimal("29000.00") if m_idx >= 12 else Decimal("26000.00")
        utilities = q2(Decimal("3200") + Decimal(str(round(rng.random() * 900, 2))))
        logistics = q2(Decimal("4200") * seasonal + Decimal(str(round(rng.random() * 1100, 2))))
        marketing = q2(
            Decimal("2800")
            + (Decimal("2200") if seasonal > Decimal("1.15") else ZERO)
            + Decimal(str(round(rng.random() * 600, 2)))
        )
        add_expense(f"{month}-03", "Rent", True, rent, "paid", "Showroom & warehouse lease", "BR-BBSR")
        add_expense(f"{month}-05", "Salaries", True, salaries, "paid", "Store & dispatch payroll", "BR-BBSR")
        add_expense(f"{month}-12", "Utilities", True, utilities, "paid", "Electricity, internet, water", "BR-CTC")
        add_expense(f"{month}-18", "Logistics", True, logistics, "paid", "Freight & local delivery", "BR-CTC")
        add_expense(f"{month}-22", "Marketing", True, marketing, "paid", "Catalogue & school outreach", "BR-BBSR")
        if m_idx % 3 == 2:
            add_expense(
                f"{month}-25",
                "Tax Payment",
                False,
                Decimal("12000.00"),
                "paid",
                "Quarterly tax remittance (non-operating)",
                "BR-BBSR",
            )
        if m_idx % 6 == 5:
            add_expense(
                f"{month}-27",
                "Owner Withdrawal",
                False,
                Decimal("18000.00"),
                "paid",
                "Owner draw (excluded from operating expenses)",
                "BR-BBSR",
            )

    # 3. Reconcile 2026-09-30 closing stock to exact Oct 2026 opening targets using documented
    #    purchase receipts (if short) or wholesale closing orders (if over), preserving history!
    for sku, target in oct_opening_targets.items():
        diff = target - running_qty[sku]
        spec = prod_spec_by_sku[sku]
        assert spec[4] is not None and spec[5] is not None
        if diff > ZERO:
            po_num = f"PO-2026-R{po_seq:03d}"
            po_seq += 1
            add_po_single(
                po_number=po_num,
                sup_code=spec[3],
                order_date="2026-09-26",
                expected_date="2026-09-29",
                status="received",
                sku=sku,
                qty_ordered=diff,
                qty_received=diff,
                unit_cost=spec[5],
                receipt_date="2026-09-29",
            )
        elif diff < ZERO:
            qty_out = -diff
            sale_num = f"BS-202609-W{sale_seq}"
            sale_seq += 1
            add_sale_with_lines(
                sale_number=sale_num,
                sale_date="2026-09-29",
                customer_ref="C-003",
                status="completed",
                payment_status="paid",
                lines_spec=[(sku, qty_out, spec[4], ZERO, spec[5])],
            )
            net = q2(qty_out * spec[4])
            tx_ref = f"TX-{tx_seq}"
            tx_seq += 1
            financial_transactions.append(
                {
                    "id": uid("fin_tx", tx_ref),
                    "organisation_id": org_id,
                    "branch_id": branch_by_code["BR-CTC"],
                    "account_id": acc_by_code["BANK-MAIN"],
                    "category_id": tx_cat_by_name["Sales Receipt"],
                    "transaction_ref": tx_ref,
                    "transaction_date": "2026-09-29",
                    "kind": "income",
                    "amount": fmt_dec(net, 2),
                    "description": f"Receipt for {sale_num}",
                    "payment_status": "paid",
                    "currency": "INR",
                    "source_type": "system",
                    "source_ref": source_ref,
                }
            )

    # 4. October 2026 — EXACT worked examples matching docs/BUSINESS_CALCULATIONS.md & bluebird.ts.
    # POs (including received, partially_received, ordered).
    po_081_id = add_po_single(
        po_number="PO-2026-081",
        sup_code="SUP-02",
        order_date="2026-09-29",
        expected_date="2026-10-05",
        status="received",
        sku="BB-PEN-001",
        qty_ordered=Decimal("40"),
        qty_received=Decimal("40"),
        unit_cost=Decimal("80.0000"),
        receipt_date="2026-10-05",
    )
    po_088_id = add_po_single(
        po_number="PO-2026-088",
        sup_code="SUP-01",
        order_date="2026-10-01",
        expected_date="2026-10-04",
        status="received",
        sku="BB-PAP-100",
        qty_ordered=Decimal("100"),
        qty_received=Decimal("100"),
        unit_cost=Decimal("248.0000"),
        receipt_date="2026-10-04",
    )
    # New product launch stocked 2026-10-10 (21 days old as of 2026-10-31 -> new_item grace period!)
    add_po_single(
        po_number="PO-2026-090",
        sup_code="SUP-02",
        order_date="2026-10-07",
        expected_date="2026-10-10",
        status="received",
        sku="BB-NEW-050",
        qty_ordered=Decimal("20"),
        qty_received=Decimal("20"),
        unit_cost=Decimal("68.0000"),
        receipt_date="2026-10-10",
    )
    add_po_single(
        po_number="PO-2026-092",
        sup_code="SUP-02",
        order_date="2026-10-20",
        expected_date="2026-11-03",
        status="ordered",
        sku="BB-INK-030",
        qty_ordered=Decimal("30"),
        qty_received=Decimal("0"),
        unit_cost=Decimal("175.0000"),
        receipt_date=None,
    )
    po_095_id = add_po_single(
        po_number="PO-2026-095",
        sup_code="SUP-01",
        order_date="2026-09-28",
        expected_date="2026-10-12",
        status="partially_received",
        sku="BB-NBK-014",
        qty_ordered=Decimal("80"),
        qty_received=Decimal("30"),
        unit_cost=Decimal("42.0000"),
        receipt_date="2026-10-02",
    )
    po_097_id = add_po_single(
        po_number="PO-2026-097",
        sup_code="SUP-05",
        order_date="2026-09-30",
        expected_date="2026-10-05",
        status="received",
        sku="BB-PCK-031",
        qty_ordered=Decimal("120"),
        qty_received=Decimal("120"),
        unit_cost=Decimal("31.0000"),
        receipt_date="2026-10-03",
    )
    add_po_single(
        po_number="PO-2026-099",
        sup_code="SUP-03",
        order_date="2026-10-26",
        expected_date="2026-11-05",
        status="ordered",
        sku="BB-STP-007",
        qty_ordered=Decimal("25"),
        qty_received=Decimal("0"),
        unit_cost=Decimal("118.0000"),
        receipt_date=None,
    )

    # Exact weighted-average cost of BB-PEN-001 after 30@75 + 40@80 = 5450/70
    pen_oct_avg = q4(Decimal("5450") / Decimal("70"))  # 77.8571
    # Exact weighted-average cost of BB-PAP-100 after 60@240 + 100@248 = 39200/160 = 245.0000
    pap_oct_avg = Decimal("245.0000")

    # BB-PEN-001 October worked examples: S-201 (10), S-203 (12), S-204 (8), R-201 (+2) -> 42 left!
    s201_id = add_sale_with_lines(
        sale_number="BS-202610-S201",
        sale_date="2026-10-12",
        customer_ref="C-007",
        status="completed",
        payment_status="partial",
        lines_spec=[("BB-PEN-001", Decimal("10"), Decimal("120.00"), ZERO, pen_oct_avg)],
    )
    # Cancelled sale (₹600 excluded completely from revenue, COGS, stock).
    add_sale_with_lines(
        sale_number="BS-202610-S202",
        sale_date="2026-10-15",
        customer_ref="C-005",
        status="cancelled",
        payment_status="unpaid",
        lines_spec=[("BB-PEN-001", Decimal("5"), Decimal("120.00"), ZERO, pen_oct_avg)],
        record_stock=False,
    )
    add_sale_with_lines(
        sale_number="BS-202610-S203",
        sale_date="2026-10-16",
        customer_ref="C-001",
        status="completed",
        payment_status="paid",
        lines_spec=[("BB-PEN-001", Decimal("12"), Decimal("120.00"), ZERO, pen_oct_avg)],
    )
    add_sale_with_lines(
        sale_number="BS-202610-S204",
        sale_date="2026-10-20",
        customer_ref="C-002",
        status="completed",
        payment_status="unpaid",
        lines_spec=[("BB-PEN-001", Decimal("8"), Decimal("120.00"), ZERO, pen_oct_avg)],
    )
    # Refund of 2 boxes of BB-PEN-001 linked to S-201 on 2026-10-22.
    add_sale_with_lines(
        sale_number="BS-202610-R201",
        sale_date="2026-10-22",
        customer_ref="C-007",
        status="refund",
        payment_status="paid",
        lines_spec=[("BB-PEN-001", Decimal("2"), Decimal("120.00"), ZERO, pen_oct_avg)],
        refund_of_sale_id=s201_id,
    )

    # Other SKUs in October 2026 matching bluebird.ts ending balances:
    add_sale_with_lines(
        sale_number="BS-202610-1139",
        sale_date="2026-10-14",
        customer_ref="C-004",
        status="completed",
        payment_status="paid",
        lines_spec=[("BB-INK-030", Decimal("10"), Decimal("260.00"), ZERO, Decimal("175.0000"))],
    )
    # Write-off brings BB-INK-030 to exact 0 (stockout).
    add_movement(
        sku="BB-INK-030",
        movement_type="write_off",
        qty_signed=Decimal("-2"),
        unit_cost=Decimal("175.0000"),
        mv_date="2026-10-25",
        reason="Leaked seal damaged in storage",
        ref_type="write_off",
        ref_id="WO-2026-003",
    )
    add_sale_with_lines(
        sale_number="BS-202610-1140",
        sale_date="2026-10-11",
        customer_ref="C-001",
        status="completed",
        payment_status="paid",
        lines_spec=[("BB-NBK-014", Decimal("51"), Decimal("65.00"), ZERO, Decimal("42.0000"))],
    )
    add_sale_with_lines(
        sale_number="BS-202610-1141",
        sale_date="2026-10-16",
        customer_ref="C-008",
        status="completed",
        payment_status="paid",
        lines_spec=[("BB-MRK-022", Decimal("22"), Decimal("145.00"), ZERO, Decimal("92.0000"))],
    )
    add_sale_with_lines(
        sale_number="BS-202610-1143",
        sale_date="2026-10-15",
        customer_ref="C-005",
        status="completed",
        payment_status="paid",
        lines_spec=[("BB-STP-007", Decimal("12"), Decimal("180.00"), ZERO, Decimal("118.0000"))],
    )
    # Customer return without sale row note (standalone carton replacement)
    add_movement(
        sku="BB-STP-007",
        movement_type="customer_return",
        qty_signed=Decimal("2"),
        unit_cost=Decimal("118.0000"),
        mv_date="2026-10-21",
        reason="Damaged carton replaced",
        ref_type="return",
        ref_id="RET-2026-012",
    )
    add_sale_with_lines(
        sale_number="BS-202610-1144",
        sale_date="2026-10-19",
        customer_ref="C-001",
        status="completed",
        payment_status="paid",
        lines_spec=[("BB-PAP-100", Decimal("68"), Decimal("310.00"), ZERO, pap_oct_avg)],
    )
    add_sale_with_lines(
        sale_number="BS-202610-1146",
        sale_date="2026-10-18",
        customer_ref="C-010",
        status="completed",
        payment_status="paid",
        lines_spec=[("BB-FIL-019", Decimal("14"), Decimal("210.00"), ZERO, Decimal("140.0000"))],
    )
    add_movement(
        sku="BB-HLT-011",
        movement_type="adjustment",
        qty_signed=Decimal("-4"),
        unit_cost=Decimal("58.0000"),
        mv_date="2026-10-22",
        reason="Cycle count shrinkage",
        ref_type="adjustment",
        ref_id="ADJ-2026-04",
    )
    add_sale_with_lines(
        sale_number="BS-202610-1147",
        sale_date="2026-10-23",
        customer_ref="C-003",
        status="completed",
        payment_status="paid",
        lines_spec=[("BB-PCK-031", Decimal("55"), Decimal("48.00"), ZERO, Decimal("31.0000"))],
    )
    add_sale_with_lines(
        sale_number="BS-202610-1148",
        sale_date="2026-10-24",
        customer_ref="C-002",
        status="completed",
        payment_status="paid",
        lines_spec=[("BB-STK-009", Decimal("16"), Decimal("85.00"), ZERO, Decimal("51.0000"))],
    )

    # Record cash receipt transactions for paid October sales.
    oct_paid_sales = [
        ("2026-10-11", "BR-BBSR", "3315.00", "BS-202610-1140"),
        ("2026-10-14", "BR-CTC", "2600.00", "BS-202610-1139"),
        ("2026-10-15", "BR-BBSR", "2160.00", "BS-202610-1143"),
        ("2026-10-16", "BR-BBSR", "1440.00", "BS-202610-S203"),
        ("2026-10-16", "BR-BBSR", "3190.00", "BS-202610-1141"),
        ("2026-10-18", "BR-BBSR", "2940.00", "BS-202610-1146"),
        ("2026-10-19", "BR-BBSR", "21080.00", "BS-202610-1144"),
        ("2026-10-23", "BR-CTC", "2640.00", "BS-202610-1147"),
        ("2026-10-24", "BR-BBSR", "1360.00", "BS-202610-1148"),
    ]
    for dt, bcode, amt, sref in oct_paid_sales:
        tx_ref = f"TX-{tx_seq}"
        tx_seq += 1
        financial_transactions.append(
            {
                "id": uid("fin_tx", tx_ref),
                "organisation_id": org_id,
                "branch_id": branch_by_code[bcode],
                "account_id": acc_by_code["BANK-MAIN"],
                "category_id": tx_cat_by_name["Sales Receipt"],
                "transaction_ref": tx_ref,
                "transaction_date": dt,
                "kind": "income",
                "amount": amt,
                "description": f"Receipt for {sref}",
                "payment_status": "paid",
                "currency": "INR",
                "source_type": "system",
                "source_ref": source_ref,
            }
        )

    # October 2026 expenses (utilities unpaid to illustrate cash vs profit difference).
    add_expense("2026-10-03", "Rent", True, Decimal("18000.00"), "paid", "Showroom & warehouse lease", "BR-BBSR")
    add_expense("2026-10-05", "Salaries", True, Decimal("29000.00"), "paid", "Store & dispatch payroll", "BR-BBSR")
    add_expense("2026-10-12", "Utilities", True, Decimal("3850.00"), "unpaid", "Electricity, internet, water", "BR-CTC")
    add_expense("2026-10-18", "Logistics", True, Decimal("5400.00"), "paid", "Freight & local delivery", "BR-CTC")
    add_expense("2026-10-22", "Marketing", True, Decimal("4900.00"), "paid", "Catalogue & school outreach", "BR-BBSR")

    # 5. Invoices, Payments, and Payment Allocations (exact O-9 / O-13 / worked examples).
    def add_invoice(
        inv_num: str,
        direction: str,
        issue_date: str,
        due_date: str | None,
        total_amount: Decimal,
        status: str,
        note: str,
        customer_ref: str | None = None,
        supplier_code: str | None = None,
        sale_id: str | None = None,
        po_id: str | None = None,
        sku_for_item: str | None = None,
        item_desc: str | None = None,
        item_qty: Decimal = Decimal("1"),
    ) -> str:
        inv_id = uid("invoice", f"{direction}:{inv_num}")
        invoices.append(
            {
                "id": inv_id,
                "organisation_id": org_id,
                "direction": direction,
                "invoice_number": inv_num,
                "customer_id": cust_by_ref[customer_ref]["id"] if customer_ref else None,
                "supplier_id": sup_by_code[supplier_code] if supplier_code else None,
                "sale_id": sale_id,
                "purchase_order_id": po_id,
                "issue_date": issue_date,
                "due_date": due_date,
                "total_amount": fmt_dec(total_amount, 2),
                "tax_amount": "0.00",
                "status": status,
                "reference_note": note,
                "currency": "INR",
                "source_type": "system",
                "source_ref": source_ref,
            }
        )
        invoice_items.append(
            {
                "id": uid("invoice_item", f"{direction}:{inv_num}:1"),
                "organisation_id": org_id,
                "invoice_id": inv_id,
                "product_id": prod_by_sku[sku_for_item]["id"] if sku_for_item else None,
                "line_number": 1,
                "description": item_desc or f"Invoice line for {inv_num}",
                "quantity": fmt_dec(item_qty, 3),
                "unit_price": fmt_dec(q2(total_amount / item_qty), 2),
                "line_total": fmt_dec(total_amount, 2),
                "tax_amount": "0.00",
                "source_type": "system",
                "source_ref": source_ref,
            }
        )
        return inv_id

    def add_payment_with_allocation(
        pay_ref: str,
        direction: str,
        amount: Decimal,
        pay_date: str,
        method: str,
        invoice_id: str,
        alloc_amount: Decimal,
        note: str,
    ) -> None:
        pay_id = uid("payment", pay_ref)
        payments.append(
            {
                "id": pay_id,
                "organisation_id": org_id,
                "account_id": acc_by_code["BANK-MAIN"],
                "payment_ref": pay_ref,
                "direction": direction,
                "amount": fmt_dec(amount, 2),
                "payment_date": pay_date,
                "method": method,
                "note": note,
                "currency": "INR",
                "source_type": "system",
                "source_ref": source_ref,
            }
        )
        payment_allocations.append(
            {
                "id": uid("payment_alloc", f"{pay_ref}:{invoice_id}"),
                "organisation_id": org_id,
                "payment_id": pay_id,
                "invoice_id": invoice_id,
                "amount_allocated": fmt_dec(alloc_amount, 2),
                "source_type": "system",
                "source_ref": source_ref,
            }
        )

    inv_0311 = add_invoice(
        "INV-2026-0311",
        "sales",
        "2026-10-12",
        "2026-11-11",
        Decimal("2400.00"),
        "open",
        "Partial receipt recorded 25 Oct",
        customer_ref="C-007",
        sale_id=s201_id,
        sku_for_item="BB-PEN-001",
        item_desc="Blue Gel Pen supply",
        item_qty=Decimal("20"),
    )
    add_payment_with_allocation(
        "PMT-2026-101",
        "in",
        Decimal("1000.00"),
        "2026-10-25",
        "upi",
        inv_0311,
        Decimal("1000.00"),
        "Partial receipt against INV-2026-0311",
    )
    add_invoice(
        "INV-2026-0302",
        "sales",
        "2026-09-18",
        "2026-10-18",
        Decimal("38400.00"),
        "open",
        "13 days past due as of 2026-10-31",
        customer_ref="C-002",
        item_desc="Corporate quarterly stationery bundle",
    )
    inv_0289 = add_invoice(
        "INV-2026-0289",
        "sales",
        "2026-08-05",
        "2026-09-04",
        Decimal("21500.00"),
        "open",
        "57 days past due as of 2026-10-31",
        customer_ref="C-006",
        item_desc="Retail restock invoice",
    )
    add_payment_with_allocation(
        "PMT-2026-102",
        "in",
        Decimal("5000.00"),
        "2026-09-20",
        "bank_transfer",
        inv_0289,
        Decimal("5000.00"),
        "Partial payment against INV-2026-0289",
    )
    add_invoice(
        "INV-2026-0240",
        "sales",
        "2026-05-10",
        "2026-06-09",
        Decimal("12000.00"),
        "open",
        "144 days past due as of 2026-10-31 (over 90 bucket)",
        customer_ref="C-009",
        item_desc="Legacy wholesale order",
    )
    inv_0318 = add_invoice(
        "INV-2026-0318",
        "sales",
        "2026-10-24",
        "2026-11-23",
        Decimal("46200.00"),
        "open",
        "Settled in full via NEFT (synthetic)",
        customer_ref="C-001",
        item_desc="Annual academic stationery supply",
    )
    add_payment_with_allocation(
        "PMT-2026-441",
        "in",
        Decimal("46200.00"),
        "2026-10-24",
        "bank_transfer",
        inv_0318,
        Decimal("46200.00"),
        "Full settlement of INV-2026-0318",
    )
    add_invoice(
        "INV-2026-0319",
        "sales",
        "2026-10-28",
        None,
        Decimal("4800.00"),
        "open",
        "No due date entered (listed separately)",
        customer_ref="C-005",
        item_desc="Ad-hoc office order without due date",
    )
    add_invoice(
        "INV-2026-0300",
        "sales",
        "2026-09-10",
        "2026-10-10",
        Decimal("9000.00"),
        "cancelled",
        "Cancelled invoice (excluded from receivables)",
        customer_ref="C-010",
        item_desc="Cancelled school quote",
    )

    # Purchase invoices (AP)
    add_invoice(
        "PINV-2026-088",
        "purchase",
        "2026-10-04",
        "2026-11-03",
        Decimal("26300.00"),
        "open",
        "Rs 1,500 higher than PO-2026-088 (Rs 24,800) - review variance",
        supplier_code="SUP-01",
        po_id=po_088_id,
        sku_for_item="BB-PAP-100",
        item_desc="A4 Copier Paper Ream batch incl. surcharge",
        item_qty=Decimal("100"),
    )
    add_invoice(
        "PINV-2026-081",
        "purchase",
        "2026-10-05",
        "2026-10-26",
        Decimal("3200.00"),
        "open",
        "5 days past due as of 2026-10-31",
        supplier_code="SUP-02",
        po_id=po_081_id,
        sku_for_item="BB-PEN-001",
        item_desc="Blue Gel Pen PO-2026-081 bill",
        item_qty=Decimal("40"),
    )
    pinv_097 = add_invoice(
        "PINV-2026-097",
        "purchase",
        "2026-10-03",
        "2026-11-02",
        Decimal("3720.00"),
        "open",
        "Matched exact to PO-2026-097 and paid",
        supplier_code="SUP-05",
        po_id=po_097_id,
        sku_for_item="BB-PCK-031",
        item_desc="Corrugated Dispatch Box PO-2026-097",
        item_qty=Decimal("120"),
    )
    add_payment_with_allocation(
        "PMT-2026-501",
        "out",
        Decimal("3720.00"),
        "2026-10-25",
        "bank_transfer",
        pinv_097,
        Decimal("3720.00"),
        "Full settlement of PINV-2026-097",
    )
    pinv_095 = add_invoice(
        "PINV-2026-095",
        "purchase",
        "2026-10-02",
        "2026-11-01",
        Decimal("3360.00"),
        "open",
        "Partially paid against partially received PO-2026-095",
        supplier_code="SUP-01",
        po_id=po_095_id,
        sku_for_item="BB-NBK-014",
        item_desc="A5 Ruled Notebook PO-2026-095 (80 pcs)",
        item_qty=Decimal("80"),
    )
    add_payment_with_allocation(
        "PMT-2026-502",
        "out",
        Decimal("1260.00"),
        "2026-10-26",
        "bank_transfer",
        pinv_095,
        Decimal("1260.00"),
        "Partial payment for 30 received notebooks",
    )

    dataset: dict[str, Any] = {
        "metadata": {
            "dataset_version": DATASET_VERSION,
            "seed": seed,
            "as_of_date": AS_OF_DATE.isoformat(),
            "period_start": PERIOD_START.isoformat(),
            "period_end_exclusive": PERIOD_END_EXCLUSIVE.isoformat(),
            "currency": "INR",
            "timezone": "Asia/Kolkata",
            "synthetic_only": True,
            "notes": (
                "Reproducible Python stdlib generator for Bluebird Stationers. "
                "Shares entity names, SKUs, and worked examples with the P03/P04 "
                "frontend TypeScript dataset; historical randomized order lines differ "
                "because Python random.Random differs from TypeScript Mulberry32."
            ),
        },
        "organisations": organisations,
        "branches": branches,
        "product_categories": product_categories,
        "suppliers": suppliers,
        "products": products,
        "customers": customers,
        "accounts": accounts,
        "transaction_categories": transaction_categories,
        "financial_transactions": financial_transactions,
        "expenses": expenses,
        "sales": sales,
        "sale_items": sale_items,
        "purchase_orders": purchase_orders,
        "purchase_order_items": purchase_order_items,
        "invoices": invoices,
        "invoice_items": invoice_items,
        "payments": payments,
        "payment_allocations": payment_allocations,
        "stock_movements": stock_movements,
    }

    ground_truth = compute_ground_truth(dataset)
    return dataset, ground_truth


def compute_ground_truth(dataset: dict[str, Any]) -> dict[str, Any]:
    """Compute exact Decimal ground-truth totals directly from the generated dataset."""
    meta = dataset["metadata"]
    as_of = date.fromisoformat(meta["as_of_date"])
    prod_by_id = {p["id"]: p for p in dataset["products"]}
    sale_by_id = {s["id"]: s for s in dataset["sales"]}
    payment_by_id = {p["id"]: p for p in dataset["payments"]}

    # Finance totals across full period [2025-01-01, 2026-11-01)
    revenue = ZERO
    cogs = ZERO
    missing_cost_sale_lines = 0
    monthly_revenue: dict[str, Decimal] = defaultdict(lambda: ZERO)
    refunds_total = ZERO
    cancelled_excluded_total = ZERO

    for item in dataset["sale_items"]:
        sale = sale_by_id[item["sale_id"]]
        line_net = Decimal(item["line_net"])
        qty = Decimal(item["quantity"])
        ym = sale["sale_date"][:7]
        if sale["status"] == "cancelled":
            cancelled_excluded_total += line_net
            continue
        sign = Decimal("-1") if sale["status"] == "refund" else Decimal("1")
        revenue += sign * line_net
        monthly_revenue[ym] += sign * line_net
        if sale["status"] == "refund":
            refunds_total += line_net
        if item["unit_cost_at_sale"] is None:
            missing_cost_sale_lines += 1
        else:
            cogs += sign * q2(qty * Decimal(item["unit_cost_at_sale"]))

    operating_expenses = sum(
        (Decimal(e["amount"]) for e in dataset["expenses"] if e["is_operating"]), ZERO
    )
    non_operating_expenses = sum(
        (Decimal(e["amount"]) for e in dataset["expenses"] if not e["is_operating"]), ZERO
    )
    gross_profit = revenue - cogs if missing_cost_sale_lines == 0 else None
    net_profit = gross_profit - operating_expenses if gross_profit is not None else None

    # Inventory replay (exact weighted-average pool)
    mv_by_prod: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for mv in dataset["stock_movements"]:
        mv_by_prod[mv["product_id"]].append(mv)

    sku_truth: dict[str, Any] = {}
    known_stock_value = ZERO
    incomplete_skus: list[str] = []
    stockout_skus: list[str] = []
    low_stock_skus: list[str] = []
    dead_stock_skus: list[str] = []
    new_item_skus: list[str] = []
    no_reorder_skus: list[str] = []

    for prod in dataset["products"]:
        pid = prod["id"]
        sku = prod["sku"]
        mvs = sorted(
            mv_by_prod.get(pid, []),
            key=lambda m: (m["movement_date"], MOVEMENT_TYPE_RANK[m["movement_type"]], m["movement_ref"]),
        )
        qty = ZERO
        pool_val = ZERO
        cost_incomplete = False
        last_sale: date | None = None
        first_stocked: date | None = None
        last_mv: date | None = None

        for m in mvs:
            mqty = Decimal(m["quantity_signed"])
            mcost = Decimal(m["unit_cost"]) if m["unit_cost"] is not None else None
            mdate = date.fromisoformat(m["movement_date"])
            mtype = m["movement_type"]
            last_mv = mdate
            if mtype in ("opening", "purchase_receipt") and first_stocked is None:
                first_stocked = mdate
            if mtype == "sale":
                last_sale = mdate

            if mtype in ("opening", "purchase_receipt", "customer_return"):
                if mcost is None:
                    cost_incomplete = True
                else:
                    pool_val += mqty * mcost
                qty += mqty
            elif mtype == "adjustment" and mqty > ZERO:
                if mcost is None:
                    cost_incomplete = True
                else:
                    pool_val += mqty * mcost
                qty += mqty
            else:
                out_qty = -mqty
                if not cost_incomplete and qty > ZERO:
                    avg = pool_val / qty
                    pool_val -= out_qty * avg
                qty -= out_qty

        avg_cost: Decimal | None = None
        value: Decimal | None = None
        if not cost_incomplete:
            if qty > ZERO:
                avg_cost = q4(pool_val / qty)
                value = q2(pool_val)
                known_stock_value += value
            else:
                avg_cost = None
                value = ZERO

        reorder = Decimal(prod["reorder_level"]) if prod["reorder_level"] is not None else None
        flags: list[str] = []
        if cost_incomplete:
            flags.append("incomplete_cost")
            incomplete_skus.append(sku)
        if qty == ZERO:
            flags.append("stockout")
            stockout_skus.append(sku)
        elif reorder is not None and qty <= reorder:
            flags.append("low_stock")
            low_stock_skus.append(sku)
        if reorder is None:
            flags.append("no_reorder")
            no_reorder_skus.append(sku)

        is_new = first_stocked is not None and (as_of - first_stocked).days < DEAD_STOCK_DAYS
        if qty > ZERO and is_new:
            flags.append("new_item")
            new_item_skus.append(sku)
        elif qty > ZERO and not is_new:
            idle_ref = last_sale or first_stocked
            if idle_ref is not None and (as_of - idle_ref).days > DEAD_STOCK_DAYS:
                flags.append("dead_stock")
                dead_stock_skus.append(sku)

        idle_days: int | None = None
        age_bucket: str | None = None
        if last_sale is not None:
            idle_days = (as_of - last_sale).days
            age_bucket = inventory_aging_bucket(idle_days)
        elif first_stocked is not None:
            idle_days = (as_of - first_stocked).days
            age_bucket = "new_item" if is_new else inventory_aging_bucket(idle_days)

        sku_truth[sku] = {
            "name": prod["name"],
            "quantity": fmt_dec(qty, 3),
            "avg_cost": fmt_dec(avg_cost, 4),
            "value": fmt_dec(value, 2),
            "last_movement_date": last_mv.isoformat() if last_mv else None,
            "last_sale_date": last_sale.isoformat() if last_sale else None,
            "first_stocked_date": first_stocked.isoformat() if first_stocked else None,
            "days_idle": idle_days,
            "inventory_aging_bucket": age_bucket,
            "flags": flags,
        }

    # AR / AP as of 2026-10-31
    alloc_in_by_inv: dict[str, Decimal] = defaultdict(lambda: ZERO)
    alloc_out_by_inv: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for pa in dataset["payment_allocations"]:
        pmt = payment_by_id[pa["payment_id"]]
        if pmt["payment_date"] <= meta["as_of_date"]:
            if pmt["direction"] == "in":
                alloc_in_by_inv[pa["invoice_id"]] += Decimal(pa["amount_allocated"])
            else:
                alloc_out_by_inv[pa["invoice_id"]] += Decimal(pa["amount_allocated"])

    ar_total = ZERO
    ap_total = ZERO
    ar_by_bucket: dict[str, Decimal] = defaultdict(lambda: ZERO)
    ap_by_bucket: dict[str, Decimal] = defaultdict(lambda: ZERO)
    open_ar_invoices: dict[str, Any] = {}
    open_ap_invoices: dict[str, Any] = {}

    for inv in dataset["invoices"]:
        if inv["status"] == "cancelled":
            continue
        total = Decimal(inv["total_amount"])
        if inv["direction"] == "sales":
            paid = alloc_in_by_inv[inv["id"]]
            bal = total - paid
            if bal > ZERO:
                dpd, bucket = aging_bucket(inv["due_date"], as_of)
                ar_total += bal
                ar_by_bucket[bucket] += bal
                open_ar_invoices[inv["invoice_number"]] = {
                    "total": fmt_dec(total, 2),
                    "paid": fmt_dec(paid, 2),
                    "open_balance": fmt_dec(bal, 2),
                    "days_past_due": dpd,
                    "aging_bucket": bucket,
                }
        else:
            paid = alloc_out_by_inv[inv["id"]]
            bal = total - paid
            if bal > ZERO:
                dpd, bucket = aging_bucket(inv["due_date"], as_of)
                ap_total += bal
                ap_by_bucket[bucket] += bal
                open_ap_invoices[inv["invoice_number"]] = {
                    "total": fmt_dec(total, 2),
                    "paid": fmt_dec(paid, 2),
                    "open_balance": fmt_dec(bal, 2),
                    "days_past_due": dpd,
                    "aging_bucket": bucket,
                }

    # Cash movement from bank/cash financial_transactions (paid only) + payments
    cash_in_tx = sum(
        (
            Decimal(t["amount"])
            for t in dataset["financial_transactions"]
            if t["kind"] == "income" and t["payment_status"] == "paid"
        ),
        ZERO,
    )
    cash_out_tx = sum(
        (
            Decimal(t["amount"])
            for t in dataset["financial_transactions"]
            if t["kind"] == "expense" and t["payment_status"] == "paid"
        ),
        ZERO,
    )

    counts = {
        key: len(val)
        for key, val in dataset.items()
        if isinstance(val, list)
    }

    # Ensure prod_by_id referenced cleanly for auditability
    _ = len(prod_by_id)

    canonical_bytes = json.dumps(dataset, sort_keys=True, separators=(",", ":")).encode("utf-8")
    sha256 = hashlib.sha256(canonical_bytes).hexdigest()

    return {
        "dataset_version": meta["dataset_version"],
        "seed": meta["seed"],
        "sha256": sha256,
        "as_of_date": meta["as_of_date"],
        "period_start": meta["period_start"],
        "period_end_exclusive": meta["period_end_exclusive"],
        "record_counts": counts,
        "finance_totals": {
            "status": "complete" if missing_cost_sale_lines == 0 else "incomplete",
            "revenue": fmt_dec(revenue, 2),
            "cogs": fmt_dec(cogs, 2) if missing_cost_sale_lines == 0 else None,
            "gross_profit": fmt_dec(gross_profit, 2),
            "operating_expenses": fmt_dec(operating_expenses, 2),
            "non_operating_expenses_excluded": fmt_dec(non_operating_expenses, 2),
            "net_profit_pre_tax_simplified": fmt_dec(net_profit, 2),
            "refunds_subtracted": fmt_dec(refunds_total, 2),
            "cancelled_sales_excluded": fmt_dec(cancelled_excluded_total, 2),
            "cash_in_transactions": fmt_dec(cash_in_tx, 2),
            "cash_out_transactions": fmt_dec(cash_out_tx, 2),
            "net_cash_transactions": fmt_dec(cash_in_tx - cash_out_tx, 2),
        },
        "monthly_revenue": {k: fmt_dec(v, 2) for k, v in sorted(monthly_revenue.items())},
        "inventory_summary": {
            "status": "incomplete" if incomplete_skus else "complete",
            "known_stock_value": fmt_dec(known_stock_value, 2),
            "incomplete_skus": sorted(incomplete_skus),
            "stockout_skus": sorted(stockout_skus),
            "low_stock_skus": sorted(low_stock_skus),
            "dead_stock_skus": sorted(dead_stock_skus),
            "new_item_skus": sorted(new_item_skus),
            "no_reorder_skus": sorted(no_reorder_skus),
        },
        "sku_balances": sku_truth,
        "receivables_as_of": {
            "total_open": fmt_dec(ar_total, 2),
            "by_bucket": {k: fmt_dec(v, 2) for k, v in sorted(ar_by_bucket.items())},
            "open_invoices": open_ar_invoices,
        },
        "payables_as_of": {
            "total_open": fmt_dec(ap_total, 2),
            "by_bucket": {k: fmt_dec(v, 2) for k, v in sorted(ap_by_bucket.items())},
            "open_invoices": open_ap_invoices,
        },
        "planted_cases": {
            "worked_avg_cost_sku": "BB-PEN-001",
            "stockout_sku": "BB-INK-030",
            "low_stock_skus": ["BB-PEN-001", "BB-NBK-014"],
            "dead_stock_sku": "BB-CRT-088",
            "new_item_grace_sku": "BB-NEW-050",
            "missing_cost_sku": "BB-SPC-021",
            "oct_refund_sale_number": "BS-202610-R201",
            "cross_month_refund_sale_number": "BS-202609-R101",
            "oct_cancelled_sale_number": "BS-202610-S202",
            "po_invoice_variance_ref": "PINV-2026-088",
            "possible_duplicate_supplier": "SUP-06",
            "partial_ar_invoice": "INV-2026-0311",
            "overdue_ar_invoice_1_30": "INV-2026-0302",
            "overdue_ar_invoice_31_60": "INV-2026-0289",
            "overdue_ar_invoice_over_90": "INV-2026-0240",
            "no_due_date_ar_invoice": "INV-2026-0319",
            "cancelled_ar_invoice": "INV-2026-0300",
        },
    }


def write_generated_files(
    out_dir: Path, seed: int = DEFAULT_SEED
) -> tuple[Path, Path, dict[str, Any]]:
    dataset, ground_truth = generate_dataset(seed=seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    dataset_path = out_dir / "bluebird_v1_dataset.json"
    truth_path = out_dir / "bluebird_v1_ground_truth.json"
    dataset_path.write_text(json.dumps(dataset, indent=2) + "\n", encoding="utf-8")
    truth_path.write_text(json.dumps(ground_truth, indent=2) + "\n", encoding="utf-8")
    return dataset_path, truth_path, ground_truth


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate reproducible Bluebird Stationers synthetic dataset (P05)."
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="PRNG seed.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent / "generated",
        help="Output folder for generated JSON files.",
    )
    args = parser.parse_args()
    dataset_path, truth_path, truth = write_generated_files(args.output_dir, seed=args.seed)
    print(f"Dataset version : {truth['dataset_version']}")
    print(f"Seed            : {truth['seed']}")
    print(f"SHA-256         : {truth['sha256']}")
    print(f"Dataset written : {dataset_path}")
    print(f"Truth written   : {truth_path}")


if __name__ == "__main__":
    main()
