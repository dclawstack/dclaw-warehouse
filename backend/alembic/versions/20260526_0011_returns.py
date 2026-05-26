"""returns: header + lines

Revision ID: 20260526_0011
Revises: 20260521_0010
Create Date: 2026-05-26

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20260526_0011"
down_revision = "20260521_0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "returns",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("reference", sa.String(64), unique=True, nullable=False, index=True),
        sa.Column("warehouse_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("order_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("orders.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("customer_name", sa.String(255), nullable=True),
        sa.Column("customer_notes", sa.String(1000), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="open", index=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "return_lines",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("return_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("returns.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("order_line_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("order_lines.id", ondelete="SET NULL"), nullable=True),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("skus.id", ondelete="RESTRICT"), nullable=False, index=True),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("return_reason", sa.String(32), nullable=False, server_default="other"),
        sa.Column("condition_reported", sa.String(32), nullable=True),
        sa.Column("condition_assessed", sa.String(32), nullable=True),
        sa.Column("disposition", sa.String(16), nullable=True),
        sa.Column("restock_bin_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("bins.id", ondelete="SET NULL"), nullable=True),
        sa.Column("notes", sa.String(500), nullable=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("return_lines")
    op.drop_table("returns")
