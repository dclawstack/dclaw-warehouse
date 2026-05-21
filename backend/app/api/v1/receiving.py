from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.inventory import InventoryLevel
from app.models.receiving import ASN, ASNLine, PutawayTask, Receipt, ReceiptLine
from app.models.sku import SKU
from app.models.warehouse import Bin, Warehouse
from app.schemas.receiving import (
    ASNCreate,
    ASNRead,
    ASNUpdate,
    BinSuggestion,
    GenerateTasksRequest,
    PutawayCompleteRequest,
    PutawayHoldRequest,
    PutawayTaskRead,
    ReceiptCreate,
    ReceiptRead,
    ReceiptUpdate,
    SuggestBinRequest,
)
from app.services.putaway_suggester import suggest_bins
from app.services.receiving_workflow import generate_putaway_tasks

router = APIRouter()


async def _load_asn(db: AsyncSession, asn_id: UUID) -> ASN:
    stmt = select(ASN).where(ASN.id == asn_id).options(selectinload(ASN.lines))
    result = await db.execute(stmt)
    obj = result.scalar_one_or_none()
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "ASN not found")
    return obj


async def _load_receipt(db: AsyncSession, receipt_id: UUID) -> Receipt:
    stmt = (
        select(Receipt)
        .where(Receipt.id == receipt_id)
        .options(selectinload(Receipt.lines))
    )
    result = await db.execute(stmt)
    obj = result.scalar_one_or_none()
    if obj is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Receipt not found")
    return obj


# ── ASNs ──────────────────────────────────────────────────────────────────
@router.post("/asns", response_model=ASNRead, status_code=status.HTTP_201_CREATED)
async def create_asn(payload: ASNCreate, db: AsyncSession = Depends(get_db)) -> ASN:
    await get_or_404(db, Warehouse, payload.warehouse_id, "Warehouse")
    for line in payload.lines:
        await get_or_404(db, SKU, line.sku_id, "SKU")

    asn = ASN(
        reference=payload.reference,
        supplier_name=payload.supplier_name,
        warehouse_id=payload.warehouse_id,
        expected_at=payload.expected_at,
    )
    for line in payload.lines:
        asn.lines.append(ASNLine(sku_id=line.sku_id, expected_quantity=line.expected_quantity))
    db.add(asn)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "ASN reference already exists")
    return await _load_asn(db, asn.id)


@router.get("/asns", response_model=list[ASNRead])
async def list_asns(db: AsyncSession = Depends(get_db)) -> list[ASN]:
    stmt = select(ASN).order_by(ASN.created_at.desc()).options(selectinload(ASN.lines))
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/asns/{asn_id}", response_model=ASNRead)
async def get_asn(asn_id: UUID, db: AsyncSession = Depends(get_db)) -> ASN:
    return await _load_asn(db, asn_id)


@router.patch("/asns/{asn_id}", response_model=ASNRead)
async def update_asn(
    asn_id: UUID, payload: ASNUpdate, db: AsyncSession = Depends(get_db)
) -> ASN:
    obj = await _load_asn(db, asn_id)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    return await _load_asn(db, asn_id)


# ── Receipts ──────────────────────────────────────────────────────────────
@router.post("/receipts", response_model=ReceiptRead, status_code=status.HTTP_201_CREATED)
async def create_receipt(
    payload: ReceiptCreate, db: AsyncSession = Depends(get_db)
) -> Receipt:
    await get_or_404(db, Warehouse, payload.warehouse_id, "Warehouse")
    if payload.asn_id is not None:
        await get_or_404(db, ASN, payload.asn_id, "ASN")
    for line in payload.lines:
        await get_or_404(db, SKU, line.sku_id, "SKU")

    receipt = Receipt(
        reference=payload.reference,
        warehouse_id=payload.warehouse_id,
        asn_id=payload.asn_id,
    )
    for line in payload.lines:
        receipt.lines.append(
            ReceiptLine(
                sku_id=line.sku_id,
                lot_id=line.lot_id,
                bin_id=line.bin_id,
                quantity=line.quantity,
            )
        )
    db.add(receipt)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Receipt reference already exists")
    return await _load_receipt(db, receipt.id)


@router.get("/receipts", response_model=list[ReceiptRead])
async def list_receipts(db: AsyncSession = Depends(get_db)) -> list[Receipt]:
    stmt = (
        select(Receipt)
        .order_by(Receipt.created_at.desc())
        .options(selectinload(Receipt.lines))
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/receipts/{receipt_id}", response_model=ReceiptRead)
async def get_receipt(receipt_id: UUID, db: AsyncSession = Depends(get_db)) -> Receipt:
    return await _load_receipt(db, receipt_id)


@router.patch("/receipts/{receipt_id}", response_model=ReceiptRead)
async def update_receipt(
    receipt_id: UUID, payload: ReceiptUpdate, db: AsyncSession = Depends(get_db)
) -> Receipt:
    obj = await _load_receipt(db, receipt_id)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    await db.commit()
    return await _load_receipt(db, receipt_id)


# ── Putaway ───────────────────────────────────────────────────────────────
@router.post(
    "/receipts/{receipt_id}/generate-tasks",
    response_model=list[PutawayTaskRead],
    status_code=status.HTTP_201_CREATED,
)
async def generate_tasks(
    receipt_id: UUID,
    payload: GenerateTasksRequest,
    db: AsyncSession = Depends(get_db),
) -> list[PutawayTask]:
    receipt = await _load_receipt(db, receipt_id)
    existing = (
        await db.execute(
            select(PutawayTask).where(
                PutawayTask.receipt_line_id.in_([l.id for l in receipt.lines])
            )
        )
    ).scalars().all()
    if existing:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Putaway tasks already generated for this receipt",
        )
    tasks = await generate_putaway_tasks(
        db, receipt, hold_line_ids=set(payload.hold_line_ids)
    )
    receipt.status = "in_progress"
    await db.commit()
    for t in tasks:
        await db.refresh(t)
    return tasks


@router.get("/putaway-tasks", response_model=list[PutawayTaskRead])
async def list_putaway_tasks(
    status_filter: str | None = None,
    assigned_to: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[PutawayTask]:
    stmt = select(PutawayTask).order_by(PutawayTask.created_at.asc())
    if status_filter is not None:
        stmt = stmt.where(PutawayTask.status == status_filter)
    if assigned_to is not None:
        stmt = stmt.where(PutawayTask.assigned_to == assigned_to)
    return list((await db.execute(stmt)).scalars().all())


@router.get("/putaway-tasks/{task_id}", response_model=PutawayTaskRead)
async def get_putaway_task(task_id: UUID, db: AsyncSession = Depends(get_db)) -> PutawayTask:
    return await get_or_404(db, PutawayTask, task_id, "Putaway task")


@router.post("/putaway-tasks/{task_id}/complete", response_model=PutawayTaskRead)
async def complete_putaway_task(
    task_id: UUID,
    payload: PutawayCompleteRequest,
    db: AsyncSession = Depends(get_db),
) -> PutawayTask:
    task = await get_or_404(db, PutawayTask, task_id, "Putaway task")
    if task.status == "complete":
        raise HTTPException(status.HTTP_409_CONFLICT, "Task already complete")
    if task.is_on_hold:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Task is on hold — clear the hold first"
        )
    await get_or_404(db, Bin, payload.assigned_bin_id, "Bin")

    level_stmt = select(InventoryLevel).where(
        InventoryLevel.sku_id == task.sku_id,
        InventoryLevel.bin_id == payload.assigned_bin_id,
        InventoryLevel.lot_id == task.lot_id,
    )
    level = (await db.execute(level_stmt)).scalar_one_or_none()
    if level is None:
        level = InventoryLevel(
            sku_id=task.sku_id,
            bin_id=payload.assigned_bin_id,
            lot_id=task.lot_id,
            quantity=task.quantity,
        )
        db.add(level)
    else:
        level.quantity += task.quantity

    task.assigned_bin_id = payload.assigned_bin_id
    task.notes = payload.notes
    task.status = "complete"
    await db.commit()
    await db.refresh(task)
    return task


@router.post("/putaway-tasks/{task_id}/hold", response_model=PutawayTaskRead)
async def hold_putaway_task(
    task_id: UUID,
    payload: PutawayHoldRequest,
    db: AsyncSession = Depends(get_db),
) -> PutawayTask:
    task = await get_or_404(db, PutawayTask, task_id, "Putaway task")
    if task.status == "complete":
        raise HTTPException(status.HTTP_409_CONFLICT, "Cannot hold a completed task")
    task.is_on_hold = True
    task.status = "on_hold"
    if payload.notes:
        task.notes = payload.notes
    await db.commit()
    await db.refresh(task)
    return task


@router.post("/receiving/suggest-bin", response_model=list[BinSuggestion])
async def suggest_bin(
    payload: SuggestBinRequest, db: AsyncSession = Depends(get_db)
) -> list[BinSuggestion]:
    await get_or_404(db, Warehouse, payload.warehouse_id, "Warehouse")
    await get_or_404(db, SKU, payload.sku_id, "SKU")
    candidates = await suggest_bins(
        db,
        warehouse_id=payload.warehouse_id,
        sku_id=payload.sku_id,
        quantity=payload.quantity,
        cross_dock=payload.cross_dock,
    )
    return [BinSuggestion(**c.__dict__) for c in candidates]
