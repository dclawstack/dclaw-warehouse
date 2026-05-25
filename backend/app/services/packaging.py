"""Dim-weight calculator + carton suggester.

Carriers bill `max(actual_weight, dim_weight)`. Dim weight is volume / divisor.
Industry convention is `divisor` in **cm³ per kg** (default 5000 — DHL/FedEx
international metric tariff). We store weights in grams internally, so:

    dim_weight_g = ceil(L_cm * W_cm * H_cm * 1000 / divisor)

For US domestic carriers using in³/lb the caller can pre-convert the divisor
to its cm³/kg equivalent (e.g. 139 in³/lb ≈ 5000 cm³/kg).

The suggester computes the order's total SKU volume + total SKU weight from
the SKU.{length,width,height,weight_g} fields already in the catalog, then
ranks active carton types that can fit the order by volume **and** weight.
Best score = lowest billable weight (which usually = smallest internal volume).
Ties broken by lowest `cost_cents`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.order import Order, OrderLine
from app.models.packaging import CartonType
from app.models.sku import SKU

DEFAULT_DIVISOR = 5000


def dim_weight_g(length_cm: int, width_cm: int, height_cm: int, divisor: int = DEFAULT_DIVISOR) -> int:
    if divisor <= 0:
        raise ValueError("divisor must be positive")
    volume_cm3 = length_cm * width_cm * height_cm
    return math.ceil(volume_cm3 * 1000 / divisor)


def billable_weight_g(actual_weight_g: int, dim_g: int) -> int:
    return max(actual_weight_g, dim_g)


@dataclass
class OrderPackagingRequirements:
    total_volume_cm3: int
    total_weight_g: int
    line_count: int
    unsized_skus: list[str]
    """SKU codes missing dimension or weight data — these can't be checked."""


async def order_requirements(db: AsyncSession, order: Order) -> OrderPackagingRequirements:
    lines = (
        await db.execute(
            select(OrderLine, SKU)
            .join(SKU, SKU.id == OrderLine.sku_id)
            .where(OrderLine.order_id == order.id)
        )
    ).all()
    total_volume = 0
    total_weight = 0
    unsized: list[str] = []
    for ol, sku in lines:
        if (
            sku.length_cm is None
            or sku.width_cm is None
            or sku.height_cm is None
            or sku.weight_g is None
        ):
            unsized.append(sku.code)
            continue
        total_volume += sku.length_cm * sku.width_cm * sku.height_cm * ol.quantity_ordered
        total_weight += sku.weight_g * ol.quantity_ordered
    return OrderPackagingRequirements(
        total_volume_cm3=total_volume,
        total_weight_g=total_weight,
        line_count=len(lines),
        unsized_skus=unsized,
    )


@dataclass
class CartonSuggestion:
    carton_type_id: UUID
    code: str
    name: str
    internal_volume_cm3: int
    max_weight_g: int
    dim_weight_g: int
    billable_weight_g: int
    cost_cents: int
    reason: str


async def suggest_cartons(
    db: AsyncSession,
    order: Order,
    *,
    divisor: int = DEFAULT_DIVISOR,
    limit: int = 5,
) -> tuple[list[CartonSuggestion], OrderPackagingRequirements]:
    req = await order_requirements(db, order)
    cartons = (
        await db.execute(select(CartonType).where(CartonType.is_active.is_(True)))
    ).scalars().all()

    out: list[CartonSuggestion] = []
    for c in cartons:
        internal_vol = c.length_cm * c.width_cm * c.height_cm
        if internal_vol < req.total_volume_cm3:
            continue
        if c.max_weight_g < req.total_weight_g:
            continue
        carton_dim = dim_weight_g(c.length_cm, c.width_cm, c.height_cm, divisor)
        billable = billable_weight_g(req.total_weight_g, carton_dim)
        slack = internal_vol - req.total_volume_cm3
        out.append(
            CartonSuggestion(
                carton_type_id=c.id,
                code=c.code,
                name=c.name,
                internal_volume_cm3=internal_vol,
                max_weight_g=c.max_weight_g,
                dim_weight_g=carton_dim,
                billable_weight_g=billable,
                cost_cents=c.cost_cents,
                reason=f"fits with {slack} cm³ headroom",
            )
        )

    out.sort(key=lambda s: (s.billable_weight_g, s.cost_cents, s.internal_volume_cm3))
    return out[:limit], req
