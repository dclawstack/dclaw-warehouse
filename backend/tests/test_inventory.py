import pytest


async def _seed(client):
    wh = (await client.post("/api/v1/warehouses", json={"code": "WH-INV", "name": "I"})).json()
    zn = (
        await client.post(
            "/api/v1/zones",
            json={"warehouse_id": wh["id"], "code": "Z1", "name": "Z1"},
        )
    ).json()
    bn = (
        await client.post("/api/v1/bins", json={"zone_id": zn["id"], "code": "B1"})
    ).json()
    sk = (await client.post("/api/v1/skus", json={"code": "SKU-X", "name": "X"})).json()
    return sk["id"], bn["id"]


@pytest.mark.asyncio
async def test_inventory_adjust_creates_and_increments(client):
    sku_id, bin_id = await _seed(client)
    r = await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku_id, "bin_id": bin_id, "quantity_delta": 5},
    )
    assert r.status_code == 200
    assert r.json()["quantity"] == 5

    r2 = await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku_id, "bin_id": bin_id, "quantity_delta": 3},
    )
    assert r2.json()["quantity"] == 8


@pytest.mark.asyncio
async def test_inventory_cannot_go_negative(client):
    sku_id, bin_id = await _seed(client)
    bad = await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku_id, "bin_id": bin_id, "quantity_delta": -1},
    )
    assert bad.status_code == 400

    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku_id, "bin_id": bin_id, "quantity_delta": 2},
    )
    bad2 = await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku_id, "bin_id": bin_id, "quantity_delta": -10},
    )
    assert bad2.status_code == 400


@pytest.mark.asyncio
async def test_inventory_summary(client):
    sku_id, bin_id = await _seed(client)
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku_id, "bin_id": bin_id, "quantity_delta": 4},
    )
    s = await client.get(f"/api/v1/inventory/summary/{sku_id}")
    assert s.status_code == 200
    assert s.json()["total_quantity"] == 4
    assert s.json()["bin_count"] == 1
