from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.receiving import ASN, ASNLine, Receipt, ReceiptLine
from app.models.sku import SKU
from app.models.warehouse import Warehouse
from app.schemas.receiving import (
    ASNCreate,
    ASNRead,
    ASNUpdate,
    ReceiptCreate,
    ReceiptRead,
    ReceiptUpdate,
)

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
