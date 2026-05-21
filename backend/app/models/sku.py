from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPKMixin


class SKU(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "skus"

    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    unit_of_measure: Mapped[str] = mapped_column(String(16), nullable=False, default="EA")
    length_cm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    width_cm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height_cm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    weight_g: Mapped[int | None] = mapped_column(Integer, nullable=True)
    velocity_class: Mapped[str | None] = mapped_column(String(1), nullable=True)
    """ABC slotting class — A, B, or C; nullable until analysis runs."""

    lots: Mapped[list["Lot"]] = relationship(
        back_populates="sku", cascade="all, delete-orphan"
    )


class Lot(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "lots"
    __table_args__ = (UniqueConstraint("sku_id", "lot_code", name="uq_lot_sku_code"),)

    sku_id: Mapped[UUID] = mapped_column(
        ForeignKey("skus.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lot_code: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    sku: Mapped[SKU] = relationship(back_populates="lots")
