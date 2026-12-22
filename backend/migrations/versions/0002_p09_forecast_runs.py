"""P09: extend forecasts table for multi-run metadata, separate history, and backtest metrics.

Revision ID: 0002_p09_forecast_runs
Revises: 0001_p05_business_schema
Create Date: 2026-12-21
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_p09_forecast_runs"
down_revision: str | None = "0001_p05_business_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "forecasts",
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
    )
    op.add_column(
        "forecasts",
        sa.Column("model_version", sa.String(40), nullable=False, server_default="1.0.0"),
    )
    op.add_column(
        "forecasts",
        sa.Column(
            "dataset_version", sa.String(60), nullable=False, server_default="bluebird-v1.0.0"
        ),
    )
    op.add_column("forecasts", sa.Column("data_from", sa.Date(), nullable=True))
    op.add_column(
        "forecasts",
        sa.Column("observation_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "forecasts",
        sa.Column(
            "historical_points",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.add_column(
        "forecasts",
        sa.Column(
            "training_period",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column(
        "forecasts",
        sa.Column(
            "evaluation_period",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column(
        "forecasts",
        sa.Column(
            "parameters",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column(
        "forecasts",
        sa.Column(
            "metrics",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column(
        "forecasts",
        sa.Column(
            "limitations",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )

    op.create_index("ix_forecasts_run_id", "forecasts", ["run_id"])
    op.create_index(
        "ix_forecasts_org_target_gen",
        "forecasts",
        ["organisation_id", "target_metric", "product_id", "generated_at"],
    )

    # Ensure least-privilege runtime role retains read/insert/update access cleanly.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nexora_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON forecasts TO nexora_app;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.drop_index("ix_forecasts_org_target_gen", table_name="forecasts")
    op.drop_index("ix_forecasts_run_id", table_name="forecasts")
    for col in (
        "limitations",
        "metrics",
        "parameters",
        "evaluation_period",
        "training_period",
        "historical_points",
        "observation_count",
        "data_from",
        "dataset_version",
        "model_version",
        "run_id",
    ):
        op.drop_column("forecasts", col)
