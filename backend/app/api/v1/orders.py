from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.order import Order, OrderLine
from app.models.sku import SKU
from app.models.warehouse import Warehouse
from app.schemas.order import OrderCreate, OrderRead, OrderUpdate

router = APIRouter()


async def _load_order(db: AsyncSession, order_id: UUID) -> Order:
    stmt = select(Order).where(Order.id == order_id).options(selectinload(Order.lines))
    result = await db.execute(stmt)
    obj = result.scalar_one_or_none()
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Order not found")
    return obj


@router.post("/orders", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
async def create_order(payload: OrderCreate, db: AsyncSession = Depends(get_db)) -> Order:
    await get_or_404(db, Warehouse, payload.warehouse_id, "Warehouse")
    for line in payload.lines:
        await get_or_404(db, SKU, line.sku_id, "SKU")

    order = Order(
        order_number=payload.order_number,
        warehouse_id=payload.warehouse_id,
        customer_name=payload.customer_name,
        customer_address=payload.customer_address,
        priority=payload.priority,
    )
    for line in payload.lines:
        order.lines.append(
            OrderLine(sku_id=line.sku_id, quantity_ordered=line.quantity_ordered)
        )
    db.add(order)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Order number already exists")
    return await _load_order(db, order.id)


@router.get("/orders", response_model=list[OrderRead])
async def list_orders(
    status_filter: str | None = None, db: AsyncSession = Depends(get_db)
) -> list[Order]:
    stmt = select(Order).order_by(Order.created_at.desc()).options(selectinload(Order.lines))
    if status_filter is not None:
        stmt = stmt.where(Order.status == status_filter)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/orders/{order_id}", response_model=OrderRead)
async def get_order(order_id: UUID, db: AsyncSession = Depends(get_db)) -> Order:
    return await _load_order(db, order_id)


@router.patch("/orders/{order_id}", response_model=OrderRead)
async def update_order(
    order_id: UUID, payload: OrderUpdate, db: AsyncSession = Depends(get_db)
) -> Order:
    obj = await _load_order(db, order_id)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    return await _load_order(db, order_id)


@router.delete("/orders/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_order(order_id: UUID, db: AsyncSession = Depends(get_db)) -> None:
    obj = await _load_order(db, order_id)
    await db.delete(obj)
    await db.commit()
