"""cycle counts

Revision ID: 20260521_0003
Revises: 20260521_0002
Create Date: 2026-05-21

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20260521_0003"
down_revision = "20260521_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cycle_counts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("warehouse_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("bin_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("bins.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("skus.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("lot_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("lots.id", ondelete="SET NULL"), nullable=True),
        sa.Column("expected_quantity", sa.Integer(), nullable=False),
        sa.Column("counted_quantity", sa.Integer(), nullable=False),
        sa.Column("variance", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="recorded", index=True),
        sa.Column("counted_by", sa.String(128), nullable=True),
        sa.Column("notes", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("cycle_counts")
