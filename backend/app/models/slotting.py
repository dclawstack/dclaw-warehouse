from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPKMixin

SLOTTING_MOVE_STATUSES = ("suggested", "accepted", "applied", "dismissed")


class SlottingMove(Base, UUIDPKMixin, TimestampMixin):
    """A suggested or executed re-slotting of a SKU between two bins.

    `score` captures how good the suggester thinks the move is (higher =
    better) — used to rank suggestions and surface the best ones first.
    `applied_at` is set when the inventory transfer happens.
    """

    __tablename__ = "slotting_moves"

    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sku_id: Mapped[UUID] = mapped_column(
        ForeignKey("skus.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_bin_id: Mapped[UUID] = mapped_column(
        ForeignKey("bins.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_bin_id: Mapped[UUID] = mapped_column(
        ForeignKey("bins.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="suggested", index=True)
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
