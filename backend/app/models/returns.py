from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPKMixin

RETURN_STATUSES = ("open", "inspecting", "applied", "cancelled")
RETURN_REASONS = (
    "damaged",
    "defective",
    "wrong_item",
    "no_longer_wanted",
    "did_not_fit",
    "other",
)
ITEM_CONDITIONS = ("new", "sealed", "like_new", "opened", "damaged", "destroyed")
DISPOSITIONS = ("restock", "dispose", "repair", "donate")


class Return(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "returns"

    reference: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    customer_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    customer_notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open", index=True)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    lines: Mapped[list["ReturnLine"]] = relationship(
        back_populates="return_", cascade="all, delete-orphan"
    )


class ReturnLine(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "return_lines"

    return_id: Mapped[UUID] = mapped_column(
        ForeignKey("returns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_line_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("order_lines.id", ondelete="SET NULL"), nullable=True
    )
    sku_id: Mapped[UUID] = mapped_column(
        ForeignKey("skus.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    return_reason: Mapped[str] = mapped_column(String(32), nullable=False, default="other")
    condition_reported: Mapped[str | None] = mapped_column(String(32), nullable=True)
    """What the customer claimed when initiating the return."""
    condition_assessed: Mapped[str | None] = mapped_column(String(32), nullable=True)
    """What the warehouse worker observed during inspection."""
    disposition: Mapped[str | None] = mapped_column(String(16), nullable=True)
    restock_bin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("bins.id", ondelete="SET NULL"), nullable=True
    )
    """Where stock goes when disposition == 'restock'."""
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    return_: Mapped[Return] = relationship(back_populates="lines")
