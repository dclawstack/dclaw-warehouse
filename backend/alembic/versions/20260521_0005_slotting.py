"""slotting moves

Revision ID: 20260521_0005
Revises: 20260521_0004
Create Date: 2026-05-21

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20260521_0005"
down_revision = "20260521_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "slotting_moves",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("warehouse_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("skus.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("source_bin_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("bins.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("target_bin_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("bins.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="suggested", index=True),
        sa.Column("reason", sa.String(500), nullable=True),
        sa.Column("score", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("slotting_moves")
