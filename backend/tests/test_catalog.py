import pytest


@pytest.mark.asyncio
async def test_sku_crud(client):
    r = await client.post(
        "/api/v1/skus",
        json={"code": "SKU-1", "name": "Widget", "unit_of_measure": "EA"},
    )
    assert r.status_code == 201
    sid = r.json()["id"]

    r2 = await client.patch(f"/api/v1/skus/{sid}", json={"velocity_class": "A"})
    assert r2.status_code == 200
    assert r2.json()["velocity_class"] == "A"

    dup = await client.post("/api/v1/skus", json={"code": "SKU-1", "name": "Dup"})
    assert dup.status_code == 409


@pytest.mark.asyncio
async def test_lot_creation(client):
    s = await client.post("/api/v1/skus", json={"code": "SKU-L", "name": "Lotted"})
    sid = s.json()["id"]

    r = await client.post(
        "/api/v1/lots",
        json={"sku_id": sid, "lot_code": "LOT-A"},
    )
    assert r.status_code == 201

    dup = await client.post("/api/v1/lots", json={"sku_id": sid, "lot_code": "LOT-A"})
    assert dup.status_code == 409
