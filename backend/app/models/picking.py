from uuid import UUID

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPKMixin

PICKLIST_STATUSES = ("open", "assigned", "in_progress", "complete", "cancelled")


class PickList(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "picklists"

    reference: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    assigned_to: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")
    strategy: Mapped[str] = mapped_column(String(32), nullable=False, default="single")
    """single | batch | wave | zone."""

    lines: Mapped[list["PickListLine"]] = relationship(
        back_populates="picklist", cascade="all, delete-orphan", order_by="PickListLine.sequence"
    )


class PickListLine(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "picklist_lines"

    picklist_id: Mapped[UUID] = mapped_column(
        ForeignKey("picklists.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_line_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("order_lines.id", ondelete="SET NULL"), nullable=True
    )
    sku_id: Mapped[UUID] = mapped_column(
        ForeignKey("skus.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    bin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("bins.id", ondelete="SET NULL"), nullable=True
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    picked_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    picklist: Mapped[PickList] = relationship(back_populates="lines")
