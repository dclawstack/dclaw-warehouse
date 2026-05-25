from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPKMixin

WORKER_ROLES = ("picker", "packer", "receiver", "putaway", "supervisor", "manager")
SHIFT_STATUSES = ("scheduled", "active", "complete", "missed", "cancelled")


class Worker(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "workers"

    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    """Stable handle used as `assigned_to` on PickList / PutawayTask."""
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="picker")
    hire_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    hourly_rate_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    shifts: Mapped[list["Shift"]] = relationship(
        back_populates="worker", cascade="all, delete-orphan"
    )


class Shift(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "shifts"

    worker_id: Mapped[UUID] = mapped_column(
        ForeignKey("workers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="picker")
    scheduled_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    scheduled_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    actual_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="scheduled", index=True)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)

    worker: Mapped[Worker] = relationship(back_populates="shifts")
