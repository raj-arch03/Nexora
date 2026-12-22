"""P05 business schema: Bluebird Stationers entities, append-only ledger, AR/AP views.

Revision ID: 0001_p05_business_schema
Revises:
Create Date: 2026-12-20
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_p05_business_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "organisations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("slug", sa.String(80), nullable=False, unique=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("business_type", sa.String(120), nullable=False),
        sa.Column("industry", sa.String(120), nullable=False),
        sa.Column("city", sa.String(120), nullable=False),
        sa.Column("timezone", sa.String(64), nullable=False, server_default="Asia/Kolkata"),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("dead_stock_days", sa.Integer(), nullable=False, server_default="90"),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("currency = 'INR'", name="ck_organisations_currency_inr"),
        sa.CheckConstraint("dead_stock_days > 0", name="ck_organisations_dead_stock_days_pos"),
        sa.CheckConstraint(
            "source_type IN ('import','manual','system','connector')",
            name="ck_organisations_source_type",
        ),
    )

    op.create_table(
        "branches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("city", sa.String(120), nullable=False),
        sa.Column("operating_hours", sa.String(160), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("organisation_id", "code", name="uq_branches_org_code"),
        sa.CheckConstraint(
            "source_type IN ('import','manual','system','connector')",
            name="ck_branches_source_type",
        ),
    )
    op.create_index("ix_branches_organisation_id", "branches", ["organisation_id"])

    op.create_table(
        "product_categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("organisation_id", "name", name="uq_product_categories_org_name"),
    )
    op.create_index(
        "ix_product_categories_organisation_id", "product_categories", ["organisation_id"]
    )

    op.create_table(
        "suppliers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("city", sa.String(120), nullable=False),
        sa.Column("category_focus", sa.String(160), nullable=True),
        sa.Column("lead_time_days", sa.Integer(), nullable=False, server_default="7"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("organisation_id", "code", name="uq_suppliers_org_code"),
        sa.CheckConstraint("lead_time_days >= 0", name="ck_suppliers_lead_time_nonneg"),
    )
    op.create_index("ix_suppliers_organisation_id", "suppliers", ["organisation_id"])

    op.create_table(
        "products",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column(
            "category_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("product_categories.id"),
            nullable=False,
        ),
        sa.Column(
            "supplier_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("suppliers.id"),
            nullable=True,
        ),
        sa.Column("sku", sa.String(60), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 2), nullable=True),
        sa.Column("reorder_level", sa.Numeric(14, 3), nullable=True),
        sa.Column("unit", sa.String(30), nullable=False, server_default="pcs"),
        sa.Column("launched_date", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("organisation_id", "sku", name="uq_products_org_sku"),
        sa.CheckConstraint(
            "unit_price IS NULL OR unit_price >= 0", name="ck_products_price_nonneg"
        ),
        sa.CheckConstraint(
            "reorder_level IS NULL OR reorder_level >= 0", name="ck_products_reorder_nonneg"
        ),
    )
    op.create_index("ix_products_organisation_id", "products", ["organisation_id"])

    op.create_table(
        "customers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column(
            "branch_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("branches.id"),
            nullable=True,
        ),
        sa.Column("customer_ref", sa.String(60), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("segment", sa.String(40), nullable=False, server_default="Loyal"),
        sa.Column("customer_type", sa.String(40), nullable=False, server_default="Retail"),
        sa.Column("city", sa.String(120), nullable=False),
        sa.Column("joined_date", sa.Date(), nullable=False),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("organisation_id", "customer_ref", name="uq_customers_org_ref"),
    )
    op.create_index("ix_customers_organisation_id", "customers", ["organisation_id"])

    op.create_table(
        "accounts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("account_type", sa.String(20), nullable=False),
        sa.Column("opening_balance", sa.Numeric(14, 2), nullable=True),
        sa.Column("opening_date", sa.Date(), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("organisation_id", "code", name="uq_accounts_org_code"),
        sa.CheckConstraint("account_type IN ('cash','bank','other')", name="ck_accounts_type"),
        sa.CheckConstraint("currency = 'INR'", name="ck_accounts_currency_inr"),
    )
    op.create_index("ix_accounts_organisation_id", "accounts", ["organisation_id"])

    op.create_table(
        "transaction_categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("is_operating", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("organisation_id", "name", name="uq_tx_categories_org_name"),
        sa.CheckConstraint("kind IN ('income','expense')", name="ck_tx_categories_kind"),
    )
    op.create_index(
        "ix_transaction_categories_organisation_id", "transaction_categories", ["organisation_id"]
    )

    op.create_table(
        "financial_transactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column(
            "branch_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("branches.id"),
            nullable=True,
        ),
        sa.Column(
            "account_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("accounts.id"),
            nullable=True,
        ),
        sa.Column(
            "category_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("transaction_categories.id"),
            nullable=False,
        ),
        sa.Column("transaction_ref", sa.String(80), nullable=False),
        sa.Column("transaction_date", sa.Date(), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("payment_status", sa.String(20), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("organisation_id", "transaction_ref", name="uq_fin_tx_org_ref"),
        sa.CheckConstraint("kind IN ('income','expense')", name="ck_fin_tx_kind"),
        sa.CheckConstraint("amount > 0", name="ck_fin_tx_amount_pos"),
        sa.CheckConstraint(
            "payment_status IN ('paid','unpaid','partial')", name="ck_fin_tx_payment_status"
        ),
        sa.CheckConstraint("currency = 'INR'", name="ck_fin_tx_currency_inr"),
    )
    op.create_index(
        "ix_financial_transactions_organisation_id", "financial_transactions", ["organisation_id"]
    )
    op.create_index(
        "ix_financial_transactions_transaction_date", "financial_transactions", ["transaction_date"]
    )

    op.create_table(
        "expenses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column(
            "branch_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("branches.id"),
            nullable=True,
        ),
        sa.Column(
            "category_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("transaction_categories.id"),
            nullable=False,
        ),
        sa.Column(
            "financial_transaction_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("financial_transactions.id"),
            nullable=True,
            unique=True,
        ),
        sa.Column("expense_ref", sa.String(80), nullable=False),
        sa.Column("expense_date", sa.Date(), nullable=False),
        sa.Column("is_operating", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("payment_status", sa.String(20), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("organisation_id", "expense_ref", name="uq_expenses_org_ref"),
        sa.CheckConstraint("amount > 0", name="ck_expenses_amount_pos"),
        sa.CheckConstraint(
            "payment_status IN ('paid','unpaid','partial')", name="ck_expenses_payment_status"
        ),
        sa.CheckConstraint("currency = 'INR'", name="ck_expenses_currency_inr"),
    )
    op.create_index("ix_expenses_organisation_id", "expenses", ["organisation_id"])
    op.create_index("ix_expenses_expense_date", "expenses", ["expense_date"])

    op.create_table(
        "sales",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column(
            "branch_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("branches.id"),
            nullable=True,
        ),
        sa.Column(
            "customer_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("customers.id"),
            nullable=True,
        ),
        sa.Column("sale_number", sa.String(80), nullable=False),
        sa.Column("sale_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column(
            "refund_of_sale_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("sales.id"),
            nullable=True,
        ),
        sa.Column("payment_status", sa.String(20), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("organisation_id", "sale_number", name="uq_sales_org_number"),
        sa.CheckConstraint("status IN ('completed','cancelled','refund')", name="ck_sales_status"),
        sa.CheckConstraint(
            "payment_status IN ('paid','unpaid','partial')", name="ck_sales_payment_status"
        ),
        sa.CheckConstraint("currency = 'INR'", name="ck_sales_currency_inr"),
    )
    op.create_index("ix_sales_organisation_id", "sales", ["organisation_id"])
    op.create_index("ix_sales_sale_date", "sales", ["sale_date"])

    op.create_table(
        "sale_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column(
            "sale_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("sales.id"),
            nullable=False,
        ),
        sa.Column(
            "product_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id"),
            nullable=False,
        ),
        sa.Column("line_number", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 2), nullable=False),
        sa.Column("discount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("line_net", sa.Numeric(14, 2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("unit_cost_at_sale", sa.Numeric(14, 4), nullable=True),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.UniqueConstraint("sale_id", "line_number", name="uq_sale_items_sale_line"),
        sa.CheckConstraint("quantity > 0", name="ck_sale_items_qty_pos"),
        sa.CheckConstraint("unit_price >= 0", name="ck_sale_items_price_nonneg"),
        sa.CheckConstraint("discount >= 0", name="ck_sale_items_discount_nonneg"),
        sa.CheckConstraint("line_net >= 0", name="ck_sale_items_net_nonneg"),
        sa.CheckConstraint("tax_amount >= 0", name="ck_sale_items_tax_nonneg"),
    )
    op.create_index("ix_sale_items_organisation_id", "sale_items", ["organisation_id"])
    op.create_index("ix_sale_items_sale_id", "sale_items", ["sale_id"])

    op.create_table(
        "purchase_orders",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column(
            "supplier_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("suppliers.id"),
            nullable=False,
        ),
        sa.Column("po_number", sa.String(80), nullable=False),
        sa.Column("order_date", sa.Date(), nullable=False),
        sa.Column("expected_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(25), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("organisation_id", "po_number", name="uq_po_org_number"),
        sa.CheckConstraint(
            "status IN ('draft','ordered','partially_received','received','cancelled')",
            name="ck_po_status",
        ),
        sa.CheckConstraint("currency = 'INR'", name="ck_po_currency_inr"),
    )
    op.create_index("ix_purchase_orders_organisation_id", "purchase_orders", ["organisation_id"])
    op.create_index("ix_purchase_orders_order_date", "purchase_orders", ["order_date"])

    op.create_table(
        "purchase_order_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column(
            "purchase_order_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("purchase_orders.id"),
            nullable=False,
        ),
        sa.Column(
            "product_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id"),
            nullable=False,
        ),
        sa.Column("line_number", sa.Integer(), nullable=False),
        sa.Column("quantity_ordered", sa.Numeric(14, 3), nullable=False),
        sa.Column("quantity_received", sa.Numeric(14, 3), nullable=False, server_default="0"),
        sa.Column("unit_cost", sa.Numeric(14, 4), nullable=False),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.UniqueConstraint("purchase_order_id", "line_number", name="uq_po_items_po_line"),
        sa.CheckConstraint("quantity_ordered > 0", name="ck_po_items_ordered_pos"),
        sa.CheckConstraint("quantity_received >= 0", name="ck_po_items_received_nonneg"),
        sa.CheckConstraint("unit_cost >= 0", name="ck_po_items_cost_nonneg"),
    )
    op.create_index(
        "ix_purchase_order_items_organisation_id", "purchase_order_items", ["organisation_id"]
    )
    op.create_index(
        "ix_purchase_order_items_purchase_order_id",
        "purchase_order_items",
        ["purchase_order_id"],
    )

    op.create_table(
        "invoices",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column("direction", sa.String(20), nullable=False),
        sa.Column("invoice_number", sa.String(80), nullable=False),
        sa.Column(
            "customer_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("customers.id"),
            nullable=True,
        ),
        sa.Column(
            "supplier_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("suppliers.id"),
            nullable=True,
        ),
        sa.Column(
            "sale_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("sales.id"),
            nullable=True,
        ),
        sa.Column(
            "purchase_order_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("purchase_orders.id"),
            nullable=True,
        ),
        sa.Column("issue_date", sa.Date(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("total_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("reference_note", sa.Text(), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint(
            "organisation_id", "direction", "invoice_number", name="uq_invoices_org_dir_num"
        ),
        sa.CheckConstraint("direction IN ('sales','purchase')", name="ck_invoices_direction"),
        sa.CheckConstraint("status IN ('open','cancelled')", name="ck_invoices_status"),
        sa.CheckConstraint(
            "(direction = 'sales' AND customer_id IS NOT NULL AND supplier_id IS NULL) OR "
            "(direction = 'purchase' AND supplier_id IS NOT NULL AND customer_id IS NULL)",
            name="ck_invoices_party_matches_direction",
        ),
        sa.CheckConstraint(
            "due_date IS NULL OR due_date >= issue_date", name="ck_invoices_due_date"
        ),
        sa.CheckConstraint("total_amount >= 0", name="ck_invoices_total_nonneg"),
        sa.CheckConstraint("tax_amount >= 0", name="ck_invoices_tax_nonneg"),
        sa.CheckConstraint("currency = 'INR'", name="ck_invoices_currency_inr"),
    )
    op.create_index("ix_invoices_organisation_id", "invoices", ["organisation_id"])
    op.create_index("ix_invoices_issue_date", "invoices", ["issue_date"])
    op.create_index("ix_invoices_due_date", "invoices", ["due_date"])

    op.create_table(
        "invoice_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column(
            "invoice_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("invoices.id"),
            nullable=False,
        ),
        sa.Column(
            "product_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id"),
            nullable=True,
        ),
        sa.Column("line_number", sa.Integer(), nullable=False),
        sa.Column("description", sa.String(240), nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 2), nullable=False),
        sa.Column("line_total", sa.Numeric(14, 2), nullable=False),
        sa.Column("tax_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.UniqueConstraint("invoice_id", "line_number", name="uq_invoice_items_inv_line"),
        sa.CheckConstraint("quantity > 0", name="ck_invoice_items_qty_pos"),
        sa.CheckConstraint("unit_price >= 0", name="ck_invoice_items_price_nonneg"),
        sa.CheckConstraint("line_total >= 0", name="ck_invoice_items_total_nonneg"),
        sa.CheckConstraint("tax_amount >= 0", name="ck_invoice_items_tax_nonneg"),
    )
    op.create_index("ix_invoice_items_organisation_id", "invoice_items", ["organisation_id"])
    op.create_index("ix_invoice_items_invoice_id", "invoice_items", ["invoice_id"])

    op.create_table(
        "payments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column(
            "account_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("accounts.id"),
            nullable=False,
        ),
        sa.Column("payment_ref", sa.String(80), nullable=False),
        sa.Column("direction", sa.String(10), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("payment_date", sa.Date(), nullable=False),
        sa.Column("method", sa.String(30), nullable=False, server_default="bank_transfer"),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("organisation_id", "payment_ref", name="uq_payments_org_ref"),
        sa.CheckConstraint("direction IN ('in','out')", name="ck_payments_direction"),
        sa.CheckConstraint("amount > 0", name="ck_payments_amount_pos"),
        sa.CheckConstraint(
            "method IN ('cash','bank_transfer','upi','card','other')", name="ck_payments_method"
        ),
        sa.CheckConstraint("currency = 'INR'", name="ck_payments_currency_inr"),
    )
    op.create_index("ix_payments_organisation_id", "payments", ["organisation_id"])
    op.create_index("ix_payments_payment_date", "payments", ["payment_date"])

    op.create_table(
        "payment_allocations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column(
            "payment_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("payments.id"),
            nullable=False,
        ),
        sa.Column(
            "invoice_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("invoices.id"),
            nullable=False,
        ),
        sa.Column("amount_allocated", sa.Numeric(14, 2), nullable=False),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("payment_id", "invoice_id", name="uq_payment_allocations_pair"),
        sa.CheckConstraint("amount_allocated > 0", name="ck_payment_allocations_pos"),
    )
    op.create_index(
        "ix_payment_allocations_organisation_id", "payment_allocations", ["organisation_id"]
    )
    op.create_index("ix_payment_allocations_payment_id", "payment_allocations", ["payment_id"])
    op.create_index("ix_payment_allocations_invoice_id", "payment_allocations", ["invoice_id"])

    op.create_table(
        "stock_movements",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column(
            "product_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id"),
            nullable=False,
        ),
        sa.Column("movement_ref", sa.String(80), nullable=False),
        sa.Column("movement_type", sa.String(30), nullable=False),
        sa.Column("quantity_signed", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit_cost", sa.Numeric(14, 4), nullable=True),
        sa.Column("movement_date", sa.Date(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("reference_type", sa.String(40), nullable=True),
        sa.Column("reference_id", sa.String(120), nullable=True),
        sa.Column("source_type", sa.String(20), nullable=False, server_default="system"),
        sa.Column("source_ref", sa.String(120), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.UniqueConstraint("organisation_id", "movement_ref", name="uq_stock_movements_org_ref"),
        sa.CheckConstraint(
            "movement_type IN ('opening','purchase_receipt','customer_return',"
            "'sale','supplier_return','write_off','adjustment')",
            name="ck_stock_movements_type",
        ),
        sa.CheckConstraint(
            "(movement_type IN ('opening','purchase_receipt','customer_return') "
            "AND quantity_signed > 0) OR "
            "(movement_type IN ('sale','supplier_return','write_off') AND quantity_signed < 0) OR "
            "(movement_type = 'adjustment' AND quantity_signed <> 0)",
            name="ck_stock_movements_sign",
        ),
        sa.CheckConstraint(
            "movement_type NOT IN ('adjustment','write_off') OR "
            "(reason IS NOT NULL AND length(trim(reason)) > 0)",
            name="ck_stock_movements_reason_required",
        ),
    )
    op.create_index("ix_stock_movements_organisation_id", "stock_movements", ["organisation_id"])
    op.create_index("ix_stock_movements_product_id", "stock_movements", ["product_id"])
    op.create_index("ix_stock_movements_movement_date", "stock_movements", ["movement_date"])

    op.create_table(
        "stock_balances",
        sa.Column(
            "product_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id"),
            primary_key=True,
        ),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("avg_cost", sa.Numeric(14, 4), nullable=True),
        sa.Column("value", sa.Numeric(14, 2), nullable=True),
        sa.Column("last_movement_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="complete"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_stock_balances_organisation_id", "stock_balances", ["organisation_id"])

    op.create_table(
        "forecasts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column("target_metric", sa.String(60), nullable=False),
        sa.Column(
            "product_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("products.id"),
            nullable=True,
        ),
        sa.Column("method", sa.String(60), nullable=False),
        sa.Column("horizon", sa.Integer(), nullable=False),
        sa.Column("data_through", sa.Date(), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="complete"),
        sa.Column("points", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("assumptions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("validation", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "generated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_forecasts_organisation_id", "forecasts", ["organisation_id"])

    # Append-only trigger on stock_movements (defense-in-depth alongside REVOKE UPDATE/DELETE).
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_stock_movement_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'stock_movements is append-only; use a correcting movement instead.';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_stock_movements_append_only
        BEFORE UPDATE OR DELETE ON stock_movements
        FOR EACH ROW
        EXECUTE FUNCTION prevent_stock_movement_mutation();
        """
    )

    # Enforce least-privilege append-only access for the restricted runtime role nexora_app.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nexora_app') THEN
                REVOKE UPDATE, DELETE ON stock_movements FROM nexora_app;
                GRANT SELECT, INSERT ON stock_movements TO nexora_app;
            END IF;
        END
        $$;
        """
    )

    # Decision O-13 / D8: PostgreSQL views for receivables and payables from allocated payments.
    op.execute(
        """
        CREATE OR REPLACE VIEW v_receivables AS
        SELECT
            i.id AS invoice_id,
            i.organisation_id,
            i.invoice_number,
            i.customer_id,
            c.name AS customer_name,
            i.issue_date,
            i.due_date,
            i.total_amount,
            COALESCE(
                SUM(CASE WHEN p.id IS NOT NULL THEN pa.amount_allocated ELSE 0 END), 0
            )::NUMERIC(14,2) AS paid_amount,
            (
                i.total_amount - COALESCE(
                    SUM(CASE WHEN p.id IS NOT NULL THEN pa.amount_allocated ELSE 0 END), 0
                )
            )::NUMERIC(14,2) AS open_balance,
            CASE
                WHEN i.due_date IS NULL THEN NULL
                ELSE GREATEST(0, CURRENT_DATE - i.due_date)
            END AS days_past_due,
            CASE
                WHEN i.due_date IS NULL THEN 'no_due_date'
                WHEN CURRENT_DATE <= i.due_date THEN 'not_yet_due'
                WHEN (CURRENT_DATE - i.due_date) <= 30 THEN '1_to_30'
                WHEN (CURRENT_DATE - i.due_date) <= 60 THEN '31_to_60'
                WHEN (CURRENT_DATE - i.due_date) <= 90 THEN '61_to_90'
                ELSE 'over_90'
            END AS aging_bucket,
            i.currency,
            i.reference_note
        FROM invoices i
        JOIN customers c ON c.id = i.customer_id
        LEFT JOIN payment_allocations pa ON pa.invoice_id = i.id
        LEFT JOIN payments p ON p.id = pa.payment_id AND p.direction = 'in'
        WHERE i.direction = 'sales'
          AND i.status <> 'cancelled'
        GROUP BY i.id, c.name
        HAVING (
            i.total_amount - COALESCE(
                SUM(CASE WHEN p.id IS NOT NULL THEN pa.amount_allocated ELSE 0 END), 0
            )
        ) > 0;
        """
    )

    op.execute(
        """
        CREATE OR REPLACE VIEW v_payables AS
        SELECT
            i.id AS invoice_id,
            i.organisation_id,
            i.invoice_number,
            i.supplier_id,
            s.name AS supplier_name,
            i.issue_date,
            i.due_date,
            i.total_amount,
            COALESCE(
                SUM(CASE WHEN p.id IS NOT NULL THEN pa.amount_allocated ELSE 0 END), 0
            )::NUMERIC(14,2) AS paid_amount,
            (
                i.total_amount - COALESCE(
                    SUM(CASE WHEN p.id IS NOT NULL THEN pa.amount_allocated ELSE 0 END), 0
                )
            )::NUMERIC(14,2) AS open_balance,
            CASE
                WHEN i.due_date IS NULL THEN NULL
                ELSE GREATEST(0, CURRENT_DATE - i.due_date)
            END AS days_past_due,
            CASE
                WHEN i.due_date IS NULL THEN 'no_due_date'
                WHEN CURRENT_DATE <= i.due_date THEN 'not_yet_due'
                WHEN (CURRENT_DATE - i.due_date) <= 30 THEN '1_to_30'
                WHEN (CURRENT_DATE - i.due_date) <= 60 THEN '31_to_60'
                WHEN (CURRENT_DATE - i.due_date) <= 90 THEN '61_to_90'
                ELSE 'over_90'
            END AS aging_bucket,
            i.currency,
            i.reference_note
        FROM invoices i
        JOIN suppliers s ON s.id = i.supplier_id
        LEFT JOIN payment_allocations pa ON pa.invoice_id = i.id
        LEFT JOIN payments p ON p.id = pa.payment_id AND p.direction = 'out'
        WHERE i.direction = 'purchase'
          AND i.status <> 'cancelled'
        GROUP BY i.id, s.name
        HAVING (
            i.total_amount - COALESCE(
                SUM(CASE WHEN p.id IS NOT NULL THEN pa.amount_allocated ELSE 0 END), 0
            )
        ) > 0;
        """
    )

    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nexora_app') THEN
                GRANT SELECT ON v_receivables, v_payables TO nexora_app;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS v_payables;")
    op.execute("DROP VIEW IF EXISTS v_receivables;")
    op.execute("DROP TRIGGER IF EXISTS trg_stock_movements_append_only ON stock_movements;")
    op.execute("DROP FUNCTION IF EXISTS prevent_stock_movement_mutation();")

    for table in (
        "forecasts",
        "stock_balances",
        "stock_movements",
        "payment_allocations",
        "payments",
        "invoice_items",
        "invoices",
        "purchase_order_items",
        "purchase_orders",
        "sale_items",
        "sales",
        "expenses",
        "financial_transactions",
        "transaction_categories",
        "accounts",
        "customers",
        "products",
        "suppliers",
        "product_categories",
        "branches",
        "organisations",
    ):
        op.drop_table(table)
