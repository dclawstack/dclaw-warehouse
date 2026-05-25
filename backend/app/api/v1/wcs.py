from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.sku import SKU
from app.models.warehouse import Warehouse
from app.models.wcs import SortationRule, WCSCommand, WCSDevice, WCSEvent
from app.schemas.wcs import (
    SortationRuleCreate,
    SortationRuleRead,
    SortQuery,
    SortResult,
    WCSCommandAck,
    WCSCommandCreate,
    WCSCommandRead,
    WCSDeviceCreate,
    WCSDeviceRead,
    WCSDeviceUpdate,
    WCSEventCreate,
    WCSEventRead,
)
from app.services.wcs import dispatch_command, record_event, resolve_sort_lane

router = APIRouter()


# ── Devices ───────────────────────────────────────────────────────────────
@router.post("/wcs/devices", response_model=WCSDeviceRead, status_code=status.HTTP_201_CREATED)
async def create_device(payload: WCSDeviceCreate, db: AsyncSession = Depends(get_db)) -> WCSDevice:
    await get_or_404(db, Warehouse, payload.warehouse_id, "Warehouse")
    obj = WCSDevice(**payload.model_dump())
    db.add(obj)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Device code already exists in this warehouse")
    await db.refresh(obj)
    return obj


@router.get("/wcs/devices", response_model=list[WCSDeviceRead])
async def list_devices(
    warehouse_id: UUID | None = None,
    kind: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[WCSDevice]:
    stmt = select(WCSDevice).order_by(WCSDevice.code)
    if warehouse_id is not None:
        stmt = stmt.where(WCSDevice.warehouse_id == warehouse_id)
    if kind is not None:
        stmt = stmt.where(WCSDevice.kind == kind)
    return list((await db.execute(stmt)).scalars().all())


@router.patch("/wcs/devices/{device_id}", response_model=WCSDeviceRead)
async def update_device(
    device_id: UUID, payload: WCSDeviceUpdate, db: AsyncSession = Depends(get_db)
) -> WCSDevice:
    obj = await get_or_404(db, WCSDevice, device_id, "Device")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    await db.refresh(obj)
    return obj


# ── Commands ──────────────────────────────────────────────────────────────
@router.post(
    "/wcs/commands", response_model=WCSCommandRead, status_code=status.HTTP_201_CREATED
)
async def queue_command(
    payload: WCSCommandCreate, db: AsyncSession = Depends(get_db)
) -> WCSCommand:
    await get_or_404(db, WCSDevice, payload.device_id, "Device")
    cmd = WCSCommand(**payload.model_dump())
    db.add(cmd)
    await db.flush()
    await dispatch_command(db, cmd)
    await db.commit()
    await db.refresh(cmd)
    return cmd


@router.get("/wcs/commands", response_model=list[WCSCommandRead])
async def list_commands(
    device_id: UUID | None = None,
    status_filter: str | None = None,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
) -> list[WCSCommand]:
    stmt = select(WCSCommand).order_by(WCSCommand.created_at.desc()).limit(min(limit, 500))
    if device_id is not None:
        stmt = stmt.where(WCSCommand.device_id == device_id)
    if status_filter is not None:
        stmt = stmt.where(WCSCommand.status == status_filter)
    return list((await db.execute(stmt)).scalars().all())


@router.post("/wcs/commands/{command_id}/ack", response_model=WCSCommandRead)
async def ack_command(
    command_id: UUID, payload: WCSCommandAck, db: AsyncSession = Depends(get_db)
) -> WCSCommand:
    cmd = await get_or_404(db, WCSCommand, command_id, "Command")
    if cmd.status not in ("dispatched", "queued"):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot ack from {cmd.status}")
    if payload.success:
        cmd.status = "acknowledged"
        cmd.acknowledged_at = datetime.now(timezone.utc)
    else:
        cmd.status = "failed"
        cmd.error = payload.error or "device reported failure"
    await db.commit()
    await db.refresh(cmd)
    return cmd


# ── Events ────────────────────────────────────────────────────────────────
@router.post("/wcs/events", response_model=WCSEventRead, status_code=status.HTTP_201_CREATED)
async def ingest_event(
    payload: WCSEventCreate, db: AsyncSession = Depends(get_db)
) -> WCSEvent:
    await get_or_404(db, WCSDevice, payload.device_id, "Device")
    event = await record_event(
        db,
        device_id=payload.device_id,
        kind=payload.kind,
        payload=payload.payload,
        occurred_at=payload.occurred_at,
    )
    await db.commit()
    await db.refresh(event)
    return event


@router.get("/wcs/events", response_model=list[WCSEventRead])
async def list_events(
    device_id: UUID | None = None,
    kind: str | None = None,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
) -> list[WCSEvent]:
    stmt = select(WCSEvent).order_by(WCSEvent.occurred_at.desc()).limit(min(limit, 500))
    if device_id is not None:
        stmt = stmt.where(WCSEvent.device_id == device_id)
    if kind is not None:
        stmt = stmt.where(WCSEvent.kind == kind)
    return list((await db.execute(stmt)).scalars().all())


# ── Sortation rules ───────────────────────────────────────────────────────
@router.post(
    "/wcs/sortation-rules",
    response_model=SortationRuleRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_rule(
    payload: SortationRuleCreate, db: AsyncSession = Depends(get_db)
) -> SortationRule:
    device = await get_or_404(db, WCSDevice, payload.device_id, "Device")
    if device.kind != "sorter":
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Sortation rules require a sorter device"
        )
    if payload.lane > device.lanes_count:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Lane {payload.lane} exceeds device lanes_count={device.lanes_count}",
        )
    if payload.sku_id is None and payload.sku_code_pattern is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Provide sku_id or sku_code_pattern",
        )
    if payload.sku_id is not None:
        await get_or_404(db, SKU, payload.sku_id, "SKU")
    obj = SortationRule(**payload.model_dump())
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/wcs/sortation-rules", response_model=list[SortationRuleRead])
async def list_rules(
    device_id: UUID | None = None, db: AsyncSession = Depends(get_db)
) -> list[SortationRule]:
    stmt = select(SortationRule).order_by(SortationRule.priority.desc())
    if device_id is not None:
        stmt = stmt.where(SortationRule.device_id == device_id)
    return list((await db.execute(stmt)).scalars().all())


@router.post("/wcs/sort", response_model=SortResult)
async def sort_query(payload: SortQuery, db: AsyncSession = Depends(get_db)) -> SortResult:
    await get_or_404(db, WCSDevice, payload.device_id, "Device")
    await get_or_404(db, SKU, payload.sku_id, "SKU")
    lane = await resolve_sort_lane(db, payload.device_id, payload.sku_id)
    return SortResult(device_id=payload.device_id, sku_id=payload.sku_id, lane=lane)
