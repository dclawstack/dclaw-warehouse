import pytest

from app.services import copilot as copilot_service
from app.services.llm import LLMResponse, LLMUnavailable


@pytest.mark.asyncio
async def test_context_empty(client):
    r = await client.get("/api/v1/copilot/context")
    assert r.status_code == 200
    body = r.json()
    assert body["warehouse_count"] == 0
    assert body["open_orders"] == 0
    assert body["low_stock_skus"] == []


@pytest.mark.asyncio
async def test_context_reflects_populated_state(client):
    wh = (
        await client.post("/api/v1/warehouses", json={"code": "WH-AI", "name": "AI"})
    ).json()
    zn = (
        await client.post(
            "/api/v1/zones", json={"warehouse_id": wh["id"], "code": "Z1", "name": "Z1"}
        )
    ).json()
    bn = (
        await client.post("/api/v1/bins", json={"zone_id": zn["id"], "code": "B1"})
    ).json()
    sk = (await client.post("/api/v1/skus", json={"code": "LOW-SKU", "name": "Low"})).json()
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sk["id"], "bin_id": bn["id"], "quantity_delta": 3},
    )
    await client.post(
        "/api/v1/orders",
        json={
            "order_number": "ORD-AI-1",
            "warehouse_id": wh["id"],
            "customer_name": "C",
            "lines": [{"sku_id": sk["id"], "quantity_ordered": 1}],
        },
    )

    r = await client.get("/api/v1/copilot/context")
    body = r.json()
    assert body["warehouse_count"] == 1
    assert body["open_orders"] == 1
    assert any(s["code"] == "LOW-SKU" for s in body["low_stock_skus"])
    assert body["low_stock_skus"][0]["total_quantity"] == 3


@pytest.mark.asyncio
async def test_chat_parses_structured_response(client, monkeypatch):
    async def fake_chat(messages):
        return LLMResponse(
            text='{"answer":"All clear.","suggestions":[{"title":"Run cycle count","rationale":"No low stock detected."}]}',
            provider="openrouter",
            model="moonshotai/kimi-k2",
        )

    monkeypatch.setattr(copilot_service, "chat", fake_chat)

    r = await client.post("/api/v1/copilot/chat", json={"message": "How are we doing?"})
    assert r.status_code == 200
    body = r.json()
    assert body["answer"] == "All clear."
    assert body["provider"] == "openrouter"
    assert len(body["suggestions"]) == 1
    assert body["suggestions"][0]["title"] == "Run cycle count"


@pytest.mark.asyncio
async def test_chat_handles_unparseable_response(client, monkeypatch):
    async def fake_chat(messages):
        return LLMResponse(text="not json at all", provider="ollama", model="llama3.2")

    monkeypatch.setattr(copilot_service, "chat", fake_chat)

    r = await client.post("/api/v1/copilot/chat", json={"message": "Hi"})
    assert r.status_code == 200
    body = r.json()
    assert body["answer"] == "not json at all"
    assert body["suggestions"] == []
    assert body["provider"] == "ollama"


@pytest.mark.asyncio
async def test_chat_offline_fallback(client, monkeypatch):
    async def boom(messages):
        raise LLMUnavailable("no providers reachable")

    monkeypatch.setattr(copilot_service, "chat", boom)

    r = await client.post("/api/v1/copilot/chat", json={"message": "anyone home?"})
    assert r.status_code == 200
    body = r.json()
    assert body["provider"] == "stub"
    assert "offline" in body["answer"].lower()
    assert body["suggestions"] == []


@pytest.mark.asyncio
async def test_chat_suggestions_capped_at_three(client, monkeypatch):
    async def fake_chat(messages):
        return LLMResponse(
            text='{"answer":"ok","suggestions":[{"title":"A"},{"title":"B"},{"title":"C"},{"title":"D"},{"title":"E"}]}',
            provider="ollama",
            model="llama3.2",
        )

    monkeypatch.setattr(copilot_service, "chat", fake_chat)
    r = await client.post("/api/v1/copilot/chat", json={"message": "?"})
    assert len(r.json()["suggestions"]) == 3
