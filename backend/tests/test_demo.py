import pytest

from app.core.config import settings


@pytest.fixture(autouse=True)
def enable_demo(monkeypatch):
    monkeypatch.setattr(settings, "enable_demo_mode", True)
    yield


@pytest.mark.asyncio
async def test_status_disabled_returns_200(client, monkeypatch):
    monkeypatch.setattr(settings, "enable_demo_mode", False)
    r = await client.get("/api/v1/demo/status")
    assert r.status_code == 200
    body = r.json()
    assert body["enabled"] is False
    assert body["seeded"] is False


@pytest.mark.asyncio
async def test_seed_blocked_when_disabled(client, monkeypatch):
    monkeypatch.setattr(settings, "enable_demo_mode", False)
    r = await client.post("/api/v1/demo/seed")
    assert r.status_code == 403


@pytest.mark.asyncio
async def test_seed_creates_full_dataset(client):
    r = await client.post("/api/v1/demo/seed")
    assert r.status_code == 200
    body = r.json()
    assert body["enabled"] is True
    assert body["seeded"] is True
    assert body["counts"]["skus"] == 4
    assert body["counts"]["orders"] == 3
    assert body["counts"]["workers"] == 3
    assert body["counts"]["picklists"] == 1
    # Spot-check that downstream endpoints see the data.
    skus = (await client.get("/api/v1/skus")).json()
    assert any(s["code"] == "DEMO-SKU-WIDGET" for s in skus)
    cartons = (await client.get("/api/v1/carton-types")).json()
    assert any(c["code"] == "DEMO-CTN-M" for c in cartons)


@pytest.mark.asyncio
async def test_seed_is_idempotent(client):
    first = (await client.post("/api/v1/demo/seed")).json()
    second = (await client.post("/api/v1/demo/seed")).json()
    assert first["counts"] == second["counts"]
    assert first["warehouse_id"] != second["warehouse_id"]  # reseeded


@pytest.mark.asyncio
async def test_reset_only_touches_demo_rows(client):
    # Seed real, non-demo data first.
    real_wh = (await client.post("/api/v1/warehouses",
                                  json={"code": "PROD-1", "name": "Real"})).json()
    real_sku = (await client.post("/api/v1/skus",
                                   json={"code": "PROD-SKU", "name": "Real"})).json()
    real_worker = (await client.post("/api/v1/workers",
                                      json={"code": "PROD-W", "name": "Real Picker"})).json()

    await client.post("/api/v1/demo/seed")
    r = await client.delete("/api/v1/demo/reset")
    assert r.status_code == 200
    body = r.json()
    assert body["seeded"] is False
    assert body["counts"] == {}

    # Real rows survived.
    skus = (await client.get("/api/v1/skus")).json()
    assert any(s["id"] == real_sku["id"] for s in skus)
    assert not any(s["code"].startswith("DEMO-") for s in skus)

    workers = (await client.get("/api/v1/workers")).json()
    assert any(w["id"] == real_worker["id"] for w in workers)
    assert not any(w["code"].startswith("DEMO-") for w in workers)

    whs = (await client.get("/api/v1/warehouses")).json()
    assert any(w["id"] == real_wh["id"] for w in whs)
    assert not any(w["code"].startswith("DEMO-") for w in whs)


@pytest.mark.asyncio
async def test_reset_on_empty_is_safe(client):
    r = await client.delete("/api/v1/demo/reset")
    assert r.status_code == 200
    assert r.json()["seeded"] is False
