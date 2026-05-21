"""putaway tasks

Revision ID: 20260521_0002
Revises: 20260521_0001
Create Date: 2026-05-21

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20260521_0002"
down_revision = "20260521_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "putaway_tasks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("receipt_line_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("receipt_lines.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("skus.id", ondelete="RESTRICT"), nullable=False, index=True),
        sa.Column("lot_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("lots.id", ondelete="SET NULL"), nullable=True),
        sa.Column("suggested_bin_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("bins.id", ondelete="SET NULL"), nullable=True),
        sa.Column("assigned_bin_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("bins.id", ondelete="SET NULL"), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending", index=True),
        sa.Column("assigned_to", sa.String(128), nullable=True, index=True),
        sa.Column("is_cross_dock", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_on_hold", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("notes", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("putaway_tasks")
