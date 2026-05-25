from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPKMixin

ROBOT_KINDS = ("amr", "agv", "arm", "drone")
ROBOT_STATUSES = ("idle", "busy", "charging", "fault", "offline")
ROBOT_TASK_KINDS = ("move", "pick", "putaway", "charge")
ROBOT_TASK_STATUSES = ("queued", "dispatched", "in_progress", "complete", "failed", "cancelled")


class Robot(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "robots"
    __table_args__ = (UniqueConstraint("warehouse_id", "code", name="uq_robot_warehouse_code"),)

    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="offline", index=True)
    battery_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    payload_capacity_kg: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    current_bin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("bins.id", ondelete="SET NULL"), nullable=True
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RobotTask(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "robot_tasks"

    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    source_bin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("bins.id", ondelete="SET NULL"), nullable=True
    )
    destination_bin_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("bins.id", ondelete="SET NULL"), nullable=True
    )
    sku_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("skus.id", ondelete="SET NULL"), nullable=True
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=0, index=True)
    required_kind: Mapped[str | None] = mapped_column(String(16), nullable=True)
    """Optional robot kind required (e.g. 'arm' for picking). NULL = any."""
    assigned_robot_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("robots.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued", index=True)
    error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
