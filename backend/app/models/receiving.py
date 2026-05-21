from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPKMixin

ASN_STATUSES = ("pending", "in_transit", "received", "closed", "cancelled")
RECEIPT_STATUSES = ("open", "in_progress", "closed")
PUTAWAY_STATUSES = ("pending", "in_progress", "complete", "skipped", "on_hold")


class ASN(Base, UUIDPKMixin, TimestampMixin):
    """Advance Ship Notice — what the supplier says is coming."""

    __tablename__ = "asns"

    reference: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    supplier_name: Mapped[str] = mapped_column(String(255), nullable=False)
    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    expected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")

    lines: Mapped[list["ASNLine"]] = relationship(
        back_populates="asn", cascade="all, delete-orphan"
    )


class ASNLine(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "asn_lines"

    asn_id: Mapped[UUID] = mapped_column(
        ForeignKey("asns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sku_id: Mapped[UUID] = mapped_column(
        ForeignKey("skus.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    expected_quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    asn: Mapped[ASN] = relationship(back_populates="lines")


class Receipt(Base, UUIDPKMixin, TimestampMixin):
    """Actual goods received against an ASN (or blind, when asn_id is null)."""

    __tablename__ = "receipts"

    reference: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    asn_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("asns.id", ondelete="SET NULL"), nullable=True, index=True
    )
    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    lines: Mapped[list["ReceiptLine"]] = relationship(
        back_populates="receipt", cascade="all, delete-orphan"
    )


class ReceiptLine(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "receipt_lines"

    receipt_id: Mapped[UUID] = mapped_column(
        ForeignKey("receipts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sku_id: Mapped[UUID] = mapped_column(
        ForeignKey("skus.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    lot_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("lots.id", ondelete="SET NULL"), nullable=True
    )
    bin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("bins.id", ondelete="SET NULL"), nullable=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    receipt: Mapped[Receipt] = relationship(back_populates="lines")


class PutawayTask(Base, UUIDPKMixin, TimestampMixin):
    """One putaway action queued from a receipt line. Carries the suggested
    destination bin, the bin the worker actually placed stock in, and flags
    for cross-dock routing and quality holds."""

    __tablename__ = "putaway_tasks"

    receipt_line_id: Mapped[UUID] = mapped_column(
        ForeignKey("receipt_lines.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sku_id: Mapped[UUID] = mapped_column(
        ForeignKey("skus.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    lot_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("lots.id", ondelete="SET NULL"), nullable=True
    )
    suggested_bin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("bins.id", ondelete="SET NULL"), nullable=True
    )
    assigned_bin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("bins.id", ondelete="SET NULL"), nullable=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", index=True)
    assigned_to: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    is_cross_dock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_on_hold: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
