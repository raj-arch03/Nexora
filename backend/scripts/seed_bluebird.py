"""Idempotent CLI loader for the Bluebird Stationers synthetic dataset (P05).

Uses deterministic UUIDs + PostgreSQL `INSERT ... ON CONFLICT DO NOTHING` so
running this command repeatedly creates zero duplicate records.

Connects via `DATABASE_URL` (the restricted non-superuser `nexora_app` role) so
even seeding respects the append-only `stock_movements` privilege boundary.

Usage (from repo root, Windows PowerShell):
    .\\backend\\.venv\\Scripts\\python.exe backend\\scripts\\seed_bluebird.py
    .\\backend\\.venv\\Scripts\\python.exe backend\\scripts\\seed_bluebird.py --regenerate
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from data.synthetic.generator import DEFAULT_SEED, write_generated_files  # noqa: E402

from app.config.settings import get_settings  # noqa: E402
from app.models.business import (  # noqa: E402
    Account,
    Branch,
    Customer,
    Expense,
    FinancialTransaction,
    Invoice,
    InvoiceItem,
    Organisation,
    Payment,
    PaymentAllocation,
    Product,
    ProductCategory,
    PurchaseOrder,
    PurchaseOrderItem,
    Sale,
    SaleItem,
    StockMovement,
    Supplier,
    TransactionCategory,
)
from app.services.inventory import rebuild_stock_balances  # noqa: E402

GENERATED_DIR = REPO_ROOT / "data" / "synthetic" / "generated"
DATASET_FILE = GENERATED_DIR / "bluebird_v1_dataset.json"

UUID_COLS = {
    "id",
    "organisation_id",
    "branch_id",
    "category_id",
    "supplier_id",
    "customer_id",
    "account_id",
    "financial_transaction_id",
    "sale_id",
    "refund_of_sale_id",
    "product_id",
    "purchase_order_id",
    "invoice_id",
    "payment_id",
}
DATE_COLS = {
    "launched_date",
    "joined_date",
    "opening_date",
    "transaction_date",
    "expense_date",
    "sale_date",
    "order_date",
    "expected_date",
    "issue_date",
    "due_date",
    "payment_date",
    "movement_date",
}
DECIMAL_COLS = {
    "unit_price",
    "reorder_level",
    "opening_balance",
    "amount",
    "quantity",
    "discount",
    "line_net",
    "tax_amount",
    "unit_cost_at_sale",
    "quantity_ordered",
    "quantity_received",
    "unit_cost",
    "total_amount",
    "line_total",
    "amount_allocated",
    "quantity_signed",
}

TABLE_LOAD_ORDER: tuple[tuple[str, type[Any]], ...] = (
    ("organisations", Organisation),
    ("branches", Branch),
    ("product_categories", ProductCategory),
    ("suppliers", Supplier),
    ("products", Product),
    ("customers", Customer),
    ("accounts", Account),
    ("transaction_categories", TransactionCategory),
    ("financial_transactions", FinancialTransaction),
    ("expenses", Expense),
    ("sales", Sale),
    ("sale_items", SaleItem),
    ("purchase_orders", PurchaseOrder),
    ("purchase_order_items", PurchaseOrderItem),
    ("invoices", Invoice),
    ("invoice_items", InvoiceItem),
    ("payments", Payment),
    ("payment_allocations", PaymentAllocation),
    ("stock_movements", StockMovement),
)


def _coerce_row(raw: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, val in raw.items():
        if val is None:
            out[key] = None
        elif key in UUID_COLS:
            out[key] = uuid.UUID(str(val))
        elif key in DATE_COLS:
            out[key] = date.fromisoformat(str(val))
        elif key in DECIMAL_COLS:
            out[key] = Decimal(str(val))
        else:
            out[key] = val
    return out


def seed_dataset_into_session(session: Session, dataset: dict[str, Any]) -> dict[str, int]:
    """Insert all rows idempotently and rebuild `stock_balances` cache."""
    inserted_counts: dict[str, int] = {}
    for key, model in TABLE_LOAD_ORDER:
        rows = [_coerce_row(r) for r in dataset[key]]
        if not rows:
            inserted_counts[key] = 0
            continue
        before = int(
            session.execute(select(func.count()).select_from(model.__table__)).scalar_one()
        )
        # Ensure parent sales precede refund rows referencing refund_of_sale_id.
        if key == "sales":
            rows.sort(key=lambda r: (r.get("refund_of_sale_id") is not None, r["sale_date"]))
        stmt = pg_insert(model.__table__).values(rows).on_conflict_do_nothing()
        session.execute(stmt)
        after = int(
            session.execute(select(func.count()).select_from(model.__table__)).scalar_one()
        )
        inserted_counts[key] = after - before

    org_id = uuid.UUID(dataset["organisations"][0]["id"])
    as_of = date.fromisoformat(dataset["metadata"]["as_of_date"])
    rebuilt = rebuild_stock_balances(session, org_id, as_of)
    inserted_counts["stock_balances_rebuilt"] = rebuilt
    return inserted_counts


def fetch_table_counts(session: Session) -> dict[str, int]:
    counts: dict[str, int] = {}
    for key, model in TABLE_LOAD_ORDER:
        cnt = session.execute(select(func.count()).select_from(model.__table__)).scalar_one()
        counts[key] = int(cnt)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Idempotently seed Bluebird Stationers dataset.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Generator seed.")
    parser.add_argument(
        "--regenerate",
        action="store_true",
        help="Regenerate JSON files before seeding.",
    )
    parser.add_argument(
        "--dataset-path",
        type=Path,
        default=DATASET_FILE,
        help="Path to generated dataset JSON.",
    )
    args = parser.parse_args()

    if args.regenerate or not args.dataset_path.exists():
        dataset_path, _truth_path, _truth = write_generated_files(
            args.dataset_path.parent, seed=args.seed
        )
    else:
        dataset_path = args.dataset_path

    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    settings = get_settings()
    engine = create_engine(settings.database_url, pool_pre_ping=True)

    with Session(engine) as session:
        inserted = seed_dataset_into_session(session, dataset)
        session.commit()
        totals = fetch_table_counts(session)

    meta = dataset["metadata"]
    print(f"Seeded dataset  : {meta['dataset_version']} (seed={meta['seed']})")
    print(f"As-of date      : {dataset['metadata']['as_of_date']}")
    print("Table                          | Newly inserted | Total rows")
    print("-" * 64)
    for key, _model in TABLE_LOAD_ORDER:
        print(f"{key:<30} | {inserted[key]:>14} | {totals[key]:>10}")
    print(f"stock_balances (rebuilt cache) | {inserted['stock_balances_rebuilt']:>14} |          -")


if __name__ == "__main__":
    main()
