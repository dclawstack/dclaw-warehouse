from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_or_404
from app.core.database import get_db
from app.models.picking import PickList, PickListLine
from app.models.sku import SKU
from app.models.voice import VoiceSession, VoiceTurn
from app.models.warehouse import Bin
from app.schemas.voice import (
    VoiceInstruction,
    VoiceRespond,
    VoiceRespondResult,
    VoiceSessionRead,
    VoiceSessionStart,
    VoiceTurnRead,
)
from app.services.voice import build_instruction, parse_reply, verify_reply

router = APIRouter()


async def _load_picklist(db: AsyncSession, picklist_id: UUID) -> PickList:
    stmt = (
        select(PickList)
        .where(PickList.id == picklist_id)
        .options(selectinload(PickList.lines))
    )
    pl = (await db.execute(stmt)).scalar_one_or_none()
    if pl is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "PickList not found")
    return pl


async def _instruction_for(
    db: AsyncSession, session: VoiceSession, line: PickListLine
) -> tuple[str, str | None]:
    sku = (await db.execute(select(SKU).where(SKU.id == line.sku_id))).scalar_one()
    bin_ = None
    if line.bin_id:
        bin_ = (await db.execute(select(Bin).where(Bin.id == line.bin_id))).scalar_one_or_none()
    return build_instruction(
        language=session.language,
        aisle=bin_.aisle if bin_ else None,
        bin_code=bin_.code if bin_ else None,
        sku_code=sku.code,
        quantity=line.quantity,
    )


@router.post(
    "/voice/sessions", response_model=VoiceSessionRead, status_code=status.HTTP_201_CREATED
)
async def start_session(
    payload: VoiceSessionStart, db: AsyncSession = Depends(get_db)
) -> VoiceSession:
    await _load_picklist(db, payload.picklist_id)
    sess = VoiceSession(
        worker_code=payload.worker_code,
        picklist_id=payload.picklist_id,
        language=payload.language,
    )
    db.add(sess)
    await db.commit()
    await db.refresh(sess)
    return sess


@router.get("/voice/sessions", response_model=list[VoiceSessionRead])
async def list_sessions(
    worker_code: str | None = None,
    status_filter: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> list[VoiceSession]:
    stmt = select(VoiceSession).order_by(VoiceSession.created_at.desc())
    if worker_code is not None:
        stmt = stmt.where(VoiceSession.worker_code == worker_code)
    if status_filter is not None:
        stmt = stmt.where(VoiceSession.status == status_filter)
    return list((await db.execute(stmt)).scalars().all())


@router.get("/voice/sessions/{session_id}", response_model=VoiceSessionRead)
async def get_session(session_id: UUID, db: AsyncSession = Depends(get_db)) -> VoiceSession:
    return await get_or_404(db, VoiceSession, session_id, "Voice session")


@router.get("/voice/sessions/{session_id}/turns", response_model=list[VoiceTurnRead])
async def list_turns(session_id: UUID, db: AsyncSession = Depends(get_db)) -> list[VoiceTurn]:
    await get_or_404(db, VoiceSession, session_id, "Voice session")
    stmt = (
        select(VoiceTurn)
        .where(VoiceTurn.session_id == session_id)
        .order_by(VoiceTurn.created_at.asc())
    )
    return list((await db.execute(stmt)).scalars().all())


@router.get("/voice/sessions/{session_id}/next", response_model=VoiceInstruction)
async def next_instruction(
    session_id: UUID, db: AsyncSession = Depends(get_db)
) -> VoiceInstruction:
    session = await get_or_404(db, VoiceSession, session_id, "Voice session")
    if session.status != "active":
        raise HTTPException(status.HTTP_409_CONFLICT, f"Session is {session.status}")
    pl = await _load_picklist(db, session.picklist_id)
    lines = sorted(pl.lines, key=lambda l: l.sequence)
    if session.current_line_index >= len(lines):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No more lines on this picklist")
    line = lines[session.current_line_index]
    text, check = await _instruction_for(db, session, line)
    return VoiceInstruction(
        session_id=session.id,
        line_index=session.current_line_index,
        picklist_line_id=line.id,
        instruction_text=text,
        expected_check_digit=check,
        expected_quantity=line.quantity,
        has_next=session.current_line_index + 1 < len(lines),
    )


@router.post("/voice/sessions/{session_id}/respond", response_model=VoiceRespondResult)
async def respond(
    session_id: UUID, payload: VoiceRespond, db: AsyncSession = Depends(get_db)
) -> VoiceRespondResult:
    session = await get_or_404(db, VoiceSession, session_id, "Voice session")
    if session.status != "active":
        raise HTTPException(status.HTTP_409_CONFLICT, f"Session is {session.status}")
    pl = await _load_picklist(db, session.picklist_id)
    lines = sorted(pl.lines, key=lambda l: l.sequence)
    if session.current_line_index >= len(lines):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nothing to respond to")
    line = lines[session.current_line_index]
    text, check = await _instruction_for(db, session, line)

    parsed = parse_reply(payload.picker_said, session.language)
    accepted, reason = verify_reply(
        parsed,
        expected_quantity=line.quantity,
        expected_check_digit=check,
    )

    turn = VoiceTurn(
        session_id=session.id,
        picklist_line_id=line.id,
        instruction_text=text,
        expected_check_digit=check,
        expected_quantity=line.quantity,
        picker_said=payload.picker_said,
        parsed_command=parsed.command,
        parsed_quantity=parsed.quantity,
        parsed_check_digit=parsed.check_digit,
        accepted=accepted,
        rejection_reason=reason,
        responded_at=datetime.now(timezone.utc),
    )
    db.add(turn)

    if accepted:
        if parsed.command == "confirm":
            line.picked_quantity = line.quantity
            if all(l.picked_quantity >= l.quantity for l in lines):
                pl.status = "complete"
            elif any(l.picked_quantity > 0 for l in lines):
                pl.status = "in_progress"
        session.current_line_index += 1
        if session.current_line_index >= len(lines):
            session.status = "complete"
            session.ended_at = datetime.now(timezone.utc)

    await db.commit()
    await db.refresh(turn)
    await db.refresh(session)

    next_inst: VoiceInstruction | None = None
    if session.status == "active" and session.current_line_index < len(lines):
        next_line = lines[session.current_line_index]
        text, check = await _instruction_for(db, session, next_line)
        next_inst = VoiceInstruction(
            session_id=session.id,
            line_index=session.current_line_index,
            picklist_line_id=next_line.id,
            instruction_text=text,
            expected_check_digit=check,
            expected_quantity=next_line.quantity,
            has_next=session.current_line_index + 1 < len(lines),
        )

    return VoiceRespondResult(
        turn=VoiceTurnRead.model_validate(turn, from_attributes=True),
        next=next_inst,
    )


@router.post("/voice/sessions/{session_id}/end", response_model=VoiceSessionRead)
async def end_session(session_id: UUID, db: AsyncSession = Depends(get_db)) -> VoiceSession:
    session = await get_or_404(db, VoiceSession, session_id, "Voice session")
    if session.status in ("complete", "abandoned"):
        return session
    session.status = "abandoned"
    session.ended_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(session)
    return session
