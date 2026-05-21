from uuid import UUID

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPKMixin


class Warehouse(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "warehouses"

    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)

    zones: Mapped[list["Zone"]] = relationship(
        back_populates="warehouse", cascade="all, delete-orphan"
    )


class Zone(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "zones"
    __table_args__ = (UniqueConstraint("warehouse_id", "code", name="uq_zone_warehouse_code"),)

    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False, default="storage")
    """One of: receiving, storage, picking, shipping, returns, staging."""

    warehouse: Mapped[Warehouse] = relationship(back_populates="zones")
    bins: Mapped[list["Bin"]] = relationship(
        back_populates="zone", cascade="all, delete-orphan"
    )


class Bin(Base, UUIDPKMixin, TimestampMixin):
    __tablename__ = "bins"
    __table_args__ = (UniqueConstraint("zone_id", "code", name="uq_bin_zone_code"),)

    zone_id: Mapped[UUID] = mapped_column(
        ForeignKey("zones.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    aisle: Mapped[str | None] = mapped_column(String(16), nullable=True)
    rack: Mapped[str | None] = mapped_column(String(16), nullable=True)
    shelf: Mapped[str | None] = mapped_column(String(16), nullable=True)
    position: Mapped[str | None] = mapped_column(String(16), nullable=True)
    capacity_units: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    zone: Mapped[Zone] = relationship(back_populates="bins")
