import pytest


@pytest.mark.asyncio
async def test_create_and_get_warehouse(client):
    r = await client.post("/api/v1/warehouses", json={"code": "WH-001", "name": "Main"})
    assert r.status_code == 201
    wh = r.json()
    assert wh["code"] == "WH-001"
    assert wh["name"] == "Main"

    r2 = await client.get(f"/api/v1/warehouses/{wh['id']}")
    assert r2.status_code == 200
    assert r2.json()["id"] == wh["id"]


@pytest.mark.asyncio
async def test_warehouse_duplicate_code(client):
    await client.post("/api/v1/warehouses", json={"code": "WH-DUP", "name": "A"})
    r = await client.post("/api/v1/warehouses", json={"code": "WH-DUP", "name": "B"})
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_warehouse_not_found(client):
    r = await client.get("/api/v1/warehouses/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_warehouse_update_and_delete(client):
    r = await client.post("/api/v1/warehouses", json={"code": "WH-U", "name": "Old"})
    wid = r.json()["id"]

    r2 = await client.patch(f"/api/v1/warehouses/{wid}", json={"name": "New"})
    assert r2.status_code == 200
    assert r2.json()["name"] == "New"

    r3 = await client.delete(f"/api/v1/warehouses/{wid}")
    assert r3.status_code == 204
    assert (await client.get(f"/api/v1/warehouses/{wid}")).status_code == 404
