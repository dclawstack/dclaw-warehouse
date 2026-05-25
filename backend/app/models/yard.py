from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPKMixin

DOCK_KINDS = ("inbound", "outbound", "any")
DOCK_STATUSES = ("available", "occupied", "maintenance")
TRAILER_KINDS = ("dry", "reefer", "flatbed", "container", "other")
APPOINTMENT_KINDS = ("inbound", "outbound")
APPOINTMENT_STATUSES = ("scheduled", "checked_in", "at_dock", "departed", "no_show", "cancelled")


class DockDoor(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "dock_doors"
    __table_args__ = (UniqueConstraint("warehouse_id", "number", name="uq_dock_warehouse_number"),)

    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    number: Mapped[str] = mapped_column(String(16), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="any")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="available", index=True)


class Trailer(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "trailers"

    license_plate: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    carrier: Mapped[str | None] = mapped_column(String(128), nullable=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="dry")


class YardAppointment(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "yard_appointments"

    trailer_id: Mapped[UUID] = mapped_column(
        ForeignKey("trailers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    dock_door_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("dock_doors.id", ondelete="SET NULL"), nullable=True, index=True
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    asn_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("asns.id", ondelete="SET NULL"), nullable=True
    )
    order_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL"), nullable=True
    )
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="scheduled", index=True)
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    docked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    departed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)

    trailer: Mapped[Trailer] = relationship()
    dock_door: Mapped[DockDoor | None] = relationship()
