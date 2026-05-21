from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.copilot import (
    CopilotChatRequest,
    CopilotChatResponse,
    CopilotContext,
    CopilotSuggestion,
)
from app.services.copilot import answer, gather_snapshot

router = APIRouter()


@router.post("/copilot/chat", response_model=CopilotChatResponse)
async def copilot_chat(
    payload: CopilotChatRequest, db: AsyncSession = Depends(get_db)
) -> CopilotChatResponse:
    reply = await answer(db, payload.message)
    return CopilotChatResponse(
        answer=reply.answer,
        suggestions=[CopilotSuggestion(**s) for s in reply.suggestions],
        provider=reply.provider,
        model=reply.model,
    )


@router.get("/copilot/context", response_model=CopilotContext)
async def copilot_context(db: AsyncSession = Depends(get_db)) -> CopilotContext:
    snap = await gather_snapshot(db)
    return CopilotContext(
        warehouse_count=snap.warehouse_count,
        open_orders=snap.open_orders,
        in_progress_picklists=snap.in_progress_picklists,
        pending_asns=snap.pending_asns,
        low_stock_skus=snap.low_stock_skus,
        sample_open_orders=snap.sample_open_orders,
        sample_pending_asns=snap.sample_pending_asns,
    )
