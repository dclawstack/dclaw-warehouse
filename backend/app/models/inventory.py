from uuid import UUID

from sqlalchemy import ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPKMixin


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
