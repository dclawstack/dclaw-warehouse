from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPKMixin

WCS_DEVICE_KINDS = ("conveyor", "sorter", "agv", "amr", "pick_to_light", "scale")
WCS_DEVICE_STATUSES = ("offline", "online", "fault", "maintenance")
WCS_COMMAND_STATUSES = ("queued", "dispatched", "acknowledged", "failed", "cancelled")


class WCSDevice(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "wcs_devices"
    __table_args__ = (UniqueConstraint("warehouse_id", "code", name="uq_wcs_device_warehouse_code"),)

    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="offline", index=True)
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    """IP / host / MQTT topic — the driver figures out how to reach the device."""
    lanes_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    """Only relevant for sorters; ignored for other kinds."""


class WCSCommand(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "wcs_commands"

    device_id: Mapped[UUID] = mapped_column(
        ForeignKey("wcs_devices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    """e.g. start, stop, sort_to_lane, dispatch_to_bin, calibrate."""
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued", index=True)
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[str | None] = mapped_column(String(500), nullable=True)


class WCSEvent(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "wcs_events"

    device_id: Mapped[UUID] = mapped_column(
        ForeignKey("wcs_devices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    """e.g. status_change, item_sorted, fault, payload_delivered."""
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SortationRule(Base, UUIDPKMixin, TimestampMixin):
    """Match an incoming SKU to a sorter lane.

    `sku_id` matches exactly when set; otherwise `sku_code_pattern` is a SQL
    LIKE pattern applied to SKU.code. Highest priority wins; ties broken by
    creation order.
    """

    __tablename__ = "wcs_sortation_rules"

    device_id: Mapped[UUID] = mapped_column(
        ForeignKey("wcs_devices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sku_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("skus.id", ondelete="CASCADE"), nullable=True, index=True
    )
    sku_code_pattern: Mapped[str | None] = mapped_column(String(64), nullable=True)
    lane: Mapped[int] = mapped_column(Integer, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=0, index=True)
