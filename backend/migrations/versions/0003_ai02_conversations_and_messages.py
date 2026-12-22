"""AI02: add ai_conversations and ai_messages tables for conversational foundation.

Revision ID: 0003_ai02_conversations
Revises: 0002_p09_forecast_runs
Create Date: 2026-12-21

Note: `organisation_id` is included on both tables so long-term M2 can enable
`ENABLE/FORCE ROW LEVEL SECURITY` with `organisation_id = current_setting('app.current_org')::uuid`
additively without changing table structure.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_ai02_conversations"
down_revision: str | None = "0002_p09_forecast_runs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ai_conversations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column(
            "state",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("reference_date", sa.Date(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_ai_conversations_organisation_id", "ai_conversations", ["organisation_id"])
    op.create_index(
        "ix_ai_conversations_org_updated",
        "ai_conversations",
        ["organisation_id", sa.text("updated_at DESC")],
    )

    op.create_table(
        "ai_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "organisation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organisations.id"),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("ai_conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), nullable=True),
        sa.Column("structured_query", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("clarifying_question", sa.Text(), nullable=True),
        sa.Column("abstention_reason", sa.Text(), nullable=True),
        sa.Column(
            "limitations",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("model_provider", sa.String(60), nullable=True),
        sa.Column("model_id", sa.String(120), nullable=True),
        sa.Column("model_class", sa.String(16), nullable=True),
        sa.Column("degraded", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "config_snapshot",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("role IN ('user','assistant')", name="ck_ai_messages_role"),
        sa.CheckConstraint(
            "status IS NULL OR status IN ('answered','needs_clarification','abstained','error')",
            name="ck_ai_messages_status",
        ),
        sa.CheckConstraint(
            "model_class IS NULL OR model_class IN ('local','hosted','fake')",
            name="ck_ai_messages_model_class",
        ),
    )
    op.create_index("ix_ai_messages_organisation_id", "ai_messages", ["organisation_id"])
    op.create_index(
        "ix_ai_messages_conv_created",
        "ai_messages",
        ["conversation_id", sa.text("created_at ASC")],
    )

    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'nexora_app') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON ai_conversations, ai_messages TO nexora_app;
            END IF;
        END
        $$;
        """
    )


def downgrade() -> None:
    op.drop_index("ix_ai_messages_conv_created", table_name="ai_messages")
    op.drop_index("ix_ai_messages_organisation_id", table_name="ai_messages")
    op.drop_table("ai_messages")
    op.drop_index("ix_ai_conversations_org_updated", table_name="ai_conversations")
    op.drop_index("ix_ai_conversations_organisation_id", table_name="ai_conversations")
    op.drop_table("ai_conversations")
