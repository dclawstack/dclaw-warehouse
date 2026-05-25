from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDPKMixin


class CartonType(Base, UUIDPKMixin, TimestampMixin):
    """A standardised box / packaging type the warehouse stocks."""

    __tablename__ = "carton_types"

    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    length_cm: Mapped[int] = mapped_column(Integer, nullable=False)
    width_cm: Mapped[int] = mapped_column(Integer, nullable=False)
    height_cm: Mapped[int] = mapped_column(Integer, nullable=False)
    max_weight_g: Mapped[int] = mapped_column(Integer, nullable=False)
    cost_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class PackageMeasurement(Base, UUIDPKMixin, TimestampMixin):
    """One captured shipping-package measurement. Persists the dim-weight
    calculation so we can audit billing later."""

    __tablename__ = "package_measurements"

    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    carton_type_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("carton_types.id", ondelete="SET NULL"), nullable=True
    )
    length_cm: Mapped[int] = mapped_column(Integer, nullable=False)
    width_cm: Mapped[int] = mapped_column(Integer, nullable=False)
    height_cm: Mapped[int] = mapped_column(Integer, nullable=False)
    actual_weight_g: Mapped[int] = mapped_column(Integer, nullable=False)
    divisor: Mapped[int] = mapped_column(Integer, nullable=False, default=5000)
    """cm³ per kg. Carrier conventions:
        5000  = standard metric (DHL/FedEx international)
        6000  = USPS and some European tariffs
        139   = US domestic in³/lb (caller pre-converts to cm³/kg if used)
    """
    dim_weight_g: Mapped[int] = mapped_column(Integer, nullable=False)
    billable_weight_g: Mapped[int] = mapped_column(Integer, nullable=False)
    captured_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
