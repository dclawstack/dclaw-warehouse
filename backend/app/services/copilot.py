"""Warehouse Copilot — gathers live context and routes user messages to the LLM.

Implements PRD §9: contextually-aware, suggests next actions, accessible everywhere,
falls back to local Ollama when cloud is unavailable.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory import InventoryLevel
from app.models.order import Order
from app.models.picking import PickList
from app.models.receiving import ASN
from app.models.sku import SKU
from app.models.warehouse import Warehouse
from app.services.llm import ChatMessage, LLMUnavailable, chat, parse_json_response

logger = logging.getLogger(__name__)

LOW_STOCK_THRESHOLD = 10
CONTEXT_SAMPLE_LIMIT = 5


@dataclass
class WarehouseSnapshot:
    warehouse_count: int
    open_orders: int
    in_progress_picklists: int
    pending_asns: int
    low_stock_skus: list[dict[str, Any]] = field(default_factory=list)
    sample_open_orders: list[dict[str, Any]] = field(default_factory=list)
    sample_pending_asns: list[dict[str, Any]] = field(default_factory=list)

    def to_prompt_block(self) -> str:
        lines = [
            "=== CURRENT WAREHOUSE STATE ===",
            f"warehouses: {self.warehouse_count}",
            f"open_orders: {self.open_orders}",
            f"in_progress_picklists: {self.in_progress_picklists}",
            f"pending_asns: {self.pending_asns}",
            f"low_stock_skus_total: {len(self.low_stock_skus)}",
        ]
        if self.low_stock_skus:
            lines.append("low_stock_examples:")
            for s in self.low_stock_skus[:CONTEXT_SAMPLE_LIMIT]:
                lines.append(f"  - {s['code']}: {s['total_quantity']} on-hand")
        if self.sample_open_orders:
            lines.append("open_order_examples:")
            for o in self.sample_open_orders[:CONTEXT_SAMPLE_LIMIT]:
                lines.append(
                    f"  - {o['order_number']} status={o['status']} priority={o['priority']}"
                )
        if self.sample_pending_asns:
            lines.append("pending_asn_examples:")
            for a in self.sample_pending_asns[:CONTEXT_SAMPLE_LIMIT]:
                lines.append(f"  - {a['reference']} from {a['supplier_name']}")
        return "\n".join(lines)


async def gather_snapshot(db: AsyncSession) -> WarehouseSnapshot:
    warehouse_count = (await db.execute(select(func.count(Warehouse.id)))).scalar_one()
    open_orders_count = (
        await db.execute(
            select(func.count(Order.id)).where(Order.status.in_(("new", "released", "picking")))
        )
    ).scalar_one()
    in_progress = (
        await db.execute(
            select(func.count(PickList.id)).where(PickList.status == "in_progress")
        )
    ).scalar_one()
    pending_asns = (
        await db.execute(
            select(func.count(ASN.id)).where(ASN.status.in_(("pending", "in_transit")))
        )
    ).scalar_one()

    low_stock_rows = (
        await db.execute(
            select(SKU.code, func.coalesce(func.sum(InventoryLevel.quantity), 0).label("qty"))
            .join(InventoryLevel, InventoryLevel.sku_id == SKU.id, isouter=True)
            .group_by(SKU.id, SKU.code)
            .having(func.coalesce(func.sum(InventoryLevel.quantity), 0) < LOW_STOCK_THRESHOLD)
            .order_by("qty")
            .limit(CONTEXT_SAMPLE_LIMIT)
        )
    ).all()
    low_stock = [{"code": code, "total_quantity": int(qty)} for code, qty in low_stock_rows]

    open_order_rows = (
        await db.execute(
            select(Order.order_number, Order.status, Order.priority)
            .where(Order.status.in_(("new", "released", "picking")))
            .order_by(Order.priority.desc(), Order.created_at.desc())
            .limit(CONTEXT_SAMPLE_LIMIT)
        )
    ).all()
    open_order_examples = [
        {"order_number": n, "status": s, "priority": p} for n, s, p in open_order_rows
    ]

    asn_rows = (
        await db.execute(
            select(ASN.reference, ASN.supplier_name)
            .where(ASN.status.in_(("pending", "in_transit")))
            .order_by(ASN.created_at.desc())
            .limit(CONTEXT_SAMPLE_LIMIT)
        )
    ).all()
    asn_examples = [{"reference": r, "supplier_name": s} for r, s in asn_rows]

    return WarehouseSnapshot(
        warehouse_count=warehouse_count,
        open_orders=open_orders_count,
        in_progress_picklists=in_progress,
        pending_asns=pending_asns,
        low_stock_skus=low_stock,
        sample_open_orders=open_order_examples,
        sample_pending_asns=asn_examples,
    )


SYSTEM_PROMPT = """You are the DClaw Warehouse Copilot — an operations advisor for warehouse managers.

You will be given the CURRENT WAREHOUSE STATE as a context block and a user question.
You must respond ONLY with a JSON object matching this exact shape:

{
  "answer": "concise natural-language answer for the user",
  "suggestions": [
    { "title": "short imperative action", "rationale": "1-2 sentences why" }
  ]
}

Rules:
- Suggestions must be concrete, actionable next steps tied to the warehouse state shown.
- Up to 3 suggestions. Omit the list entirely if none are appropriate.
- Do not invent SKUs, orders, or ASNs that are not in the context.
- If the context is empty (no warehouses yet), tell the user that and suggest creating one.
- Never wrap the JSON in markdown fences.
"""


@dataclass
class CopilotReply:
    answer: str
    suggestions: list[dict[str, str]]
    provider: str
    model: str


async def answer(db: AsyncSession, user_message: str) -> CopilotReply:
    snapshot = await gather_snapshot(db)
    messages = [
        ChatMessage(role="system", content=SYSTEM_PROMPT),
        ChatMessage(role="user", content=f"{snapshot.to_prompt_block()}\n\nQUESTION: {user_message}"),
    ]
    try:
        llm = await chat(messages)
    except LLMUnavailable:
        return CopilotReply(
            answer="The Copilot is currently offline — no cloud or local LLM is reachable. Operations are unaffected; try again later.",
            suggestions=[],
            provider="stub",
            model="offline",
        )

    parsed = parse_json_response(llm.text)
    answer_text = parsed.get("answer") or llm.text.strip() or "(no answer generated)"
    raw_suggestions = parsed.get("suggestions") or []
    suggestions: list[dict[str, str]] = []
    for s in raw_suggestions[:3]:
        if isinstance(s, dict) and s.get("title"):
            suggestions.append(
                {"title": str(s["title"]), "rationale": str(s.get("rationale", ""))}
            )
    return CopilotReply(
        answer=answer_text,
        suggestions=suggestions,
        provider=llm.provider,
        model=llm.model,
    )
