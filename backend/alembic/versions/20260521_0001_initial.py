"""initial warehouse schema

Revision ID: 20260521_0001
Revises:
Create Date: 2026-05-21

"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20260521_0001"
down_revision = None
branch_labels = None
depends_on = None


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def _uuid_pk() -> sa.Column:
    return sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True)


def upgrade() -> None:
    op.create_table(
        "warehouses",
        _uuid_pk(),
        sa.Column("code", sa.String(32), nullable=False, unique=True, index=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("address", sa.String(500), nullable=True),
        *_timestamps(),
    )

    op.create_table(
        "zones",
        _uuid_pk(),
        sa.Column("warehouse_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False, server_default="storage"),
        *_timestamps(),
        sa.UniqueConstraint("warehouse_id", "code", name="uq_zone_warehouse_code"),
    )

    op.create_table(
        "bins",
        _uuid_pk(),
        sa.Column("zone_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("zones.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("aisle", sa.String(16), nullable=True),
        sa.Column("rack", sa.String(16), nullable=True),
        sa.Column("shelf", sa.String(16), nullable=True),
        sa.Column("position", sa.String(16), nullable=True),
        sa.Column("capacity_units", sa.Integer(), nullable=False, server_default="0"),
        *_timestamps(),
        sa.UniqueConstraint("zone_id", "code", name="uq_bin_zone_code"),
    )

    op.create_table(
        "skus",
        _uuid_pk(),
        sa.Column("code", sa.String(64), nullable=False, unique=True, index=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.String(1000), nullable=True),
        sa.Column("unit_of_measure", sa.String(16), nullable=False, server_default="EA"),
        sa.Column("length_cm", sa.Integer(), nullable=True),
        sa.Column("width_cm", sa.Integer(), nullable=True),
        sa.Column("height_cm", sa.Integer(), nullable=True),
        sa.Column("weight_g", sa.Integer(), nullable=True),
        sa.Column("velocity_class", sa.String(1), nullable=True),
        *_timestamps(),
    )

    op.create_table(
        "lots",
        _uuid_pk(),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("skus.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("lot_code", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("sku_id", "lot_code", name="uq_lot_sku_code"),
    )

    op.create_table(
        "inventory_levels",
        _uuid_pk(),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("skus.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("bin_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("bins.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("lot_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("lots.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="0"),
        *_timestamps(),
        sa.UniqueConstraint("sku_id", "bin_id", "lot_id", name="uq_inv_sku_bin_lot"),
    )

    op.create_table(
        "asns",
        _uuid_pk(),
        sa.Column("reference", sa.String(64), nullable=False, unique=True, index=True),
        sa.Column("supplier_name", sa.String(255), nullable=False),
        sa.Column("warehouse_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("expected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        *_timestamps(),
    )

    op.create_table(
        "asn_lines",
        _uuid_pk(),
        sa.Column("asn_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("asns.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("skus.id", ondelete="RESTRICT"), nullable=False, index=True),
        sa.Column("expected_quantity", sa.Integer(), nullable=False),
        *_timestamps(),
    )

    op.create_table(
        "receipts",
        _uuid_pk(),
        sa.Column("reference", sa.String(64), nullable=False, unique=True, index=True),
        sa.Column("asn_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("asns.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("warehouse_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="open"),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
    )

    op.create_table(
        "receipt_lines",
        _uuid_pk(),
        sa.Column("receipt_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("receipts.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("skus.id", ondelete="RESTRICT"), nullable=False, index=True),
        sa.Column("lot_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("lots.id", ondelete="SET NULL"), nullable=True),
        sa.Column("bin_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("bins.id", ondelete="SET NULL"), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=False),
        *_timestamps(),
    )

    op.create_table(
        "orders",
        _uuid_pk(),
        sa.Column("order_number", sa.String(64), nullable=False, unique=True, index=True),
        sa.Column("warehouse_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("customer_name", sa.String(255), nullable=False),
        sa.Column("customer_address", sa.String(500), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="new"),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="0"),
        *_timestamps(),
    )

    op.create_table(
        "order_lines",
        _uuid_pk(),
        sa.Column("order_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("skus.id", ondelete="RESTRICT"), nullable=False, index=True),
        sa.Column("quantity_ordered", sa.Integer(), nullable=False),
        sa.Column("quantity_picked", sa.Integer(), nullable=False, server_default="0"),
        *_timestamps(),
    )

    op.create_table(
        "picklists",
        _uuid_pk(),
        sa.Column("reference", sa.String(64), nullable=False, unique=True, index=True),
        sa.Column("warehouse_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("order_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("orders.id", ondelete="SET NULL"), nullable=True, index=True),
        sa.Column("assigned_to", sa.String(128), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="open"),
        sa.Column("strategy", sa.String(32), nullable=False, server_default="single"),
        *_timestamps(),
    )

    op.create_table(
        "picklist_lines",
        _uuid_pk(),
        sa.Column("picklist_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("picklists.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("order_line_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("order_lines.id", ondelete="SET NULL"), nullable=True),
        sa.Column("sku_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("skus.id", ondelete="RESTRICT"), nullable=False, index=True),
        sa.Column("bin_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("bins.id", ondelete="SET NULL"), nullable=True),
        sa.Column("sequence", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("picked_quantity", sa.Integer(), nullable=False, server_default="0"),
        *_timestamps(),
    )


def downgrade() -> None:
    for table in (
        "picklist_lines",
        "picklists",
        "order_lines",
        "orders",
        "receipt_lines",
        "receipts",
        "asn_lines",
        "asns",
        "inventory_levels",
        "lots",
        "skus",
        "bins",
        "zones",
        "warehouses",
    ):
        op.drop_table(table)
