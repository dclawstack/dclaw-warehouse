from uuid import UUID

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPKMixin

CYCLE_COUNT_STATUSES = ("recorded", "applied", "dismissed")


class InventoryLevel(Base, UUIDPKMixin, TimestampMixin):
    """On-hand quantity of a single (sku, bin, lot) tuple. Lot is optional."""

    __tablename__ = "inventory_levels"
    __table_args__ = (
        UniqueConstraint("sku_id", "bin_id", "lot_id", name="uq_inv_sku_bin_lot"),
    )

    sku_id: Mapped[UUID] = mapped_column(
        ForeignKey("skus.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bin_id: Mapped[UUID] = mapped_column(
        ForeignKey("bins.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lot_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("lots.id", ondelete="SET NULL"), nullable=True, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class CycleCount(Base, UUIDPKMixin, TimestampMixin):
    """A spot count recorded at a (sku, bin, lot). Variance is the delta vs.
    `expected_quantity` snapshot at count time. Applying the count adjusts
    the corresponding InventoryLevel."""

    __tablename__ = "cycle_counts"

    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bin_id: Mapped[UUID] = mapped_column(
        ForeignKey("bins.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sku_id: Mapped[UUID] = mapped_column(
        ForeignKey("skus.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lot_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("lots.id", ondelete="SET NULL"), nullable=True
    )
    expected_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    counted_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    variance: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="recorded", index=True)
    counted_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
