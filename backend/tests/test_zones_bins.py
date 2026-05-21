import pytest


async def _make_warehouse(client, code="WH-Z"):
    r = await client.post("/api/v1/warehouses", json={"code": code, "name": "T"})
    return r.json()["id"]


@pytest.mark.asyncio
async def test_create_zone_requires_warehouse(client):
    r = await client.post(
        "/api/v1/zones",
        json={
            "warehouse_id": "00000000-0000-0000-0000-000000000000",
            "code": "Z1",
            "name": "Storage",
        },
    )
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_zone_and_bin_lifecycle(client):
    wid = await _make_warehouse(client, "WH-ZB")

    rz = await client.post(
        "/api/v1/zones",
        json={"warehouse_id": wid, "code": "STORE", "name": "Storage", "kind": "storage"},
    )
    assert rz.status_code == 201
    zid = rz.json()["id"]

    rl = await client.get(f"/api/v1/zones?warehouse_id={wid}")
    assert rl.status_code == 200
    assert len(rl.json()) == 1

    rb = await client.post(
        "/api/v1/bins",
        json={"zone_id": zid, "code": "A-01-01", "capacity_units": 10},
    )
    assert rb.status_code == 201
    bin_id = rb.json()["id"]

    dup = await client.post(
        "/api/v1/bins", json={"zone_id": zid, "code": "A-01-01"}
    )
    assert dup.status_code == 409

    rbl = await client.get(f"/api/v1/bins?zone_id={zid}")
    assert len(rbl.json()) == 1
    assert rbl.json()[0]["id"] == bin_id
