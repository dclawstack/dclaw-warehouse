import pytest


async def _seed(client):
    wh = (await client.post("/api/v1/warehouses", json={"code": "WH-P", "name": "P"})).json()
    zn = (
        await client.post(
            "/api/v1/zones", json={"warehouse_id": wh["id"], "code": "Z", "name": "Z"}
        )
    ).json()
    bn = (await client.post("/api/v1/bins", json={"zone_id": zn["id"], "code": "B"})).json()
    sk = (await client.post("/api/v1/skus", json={"code": "SKU-P", "name": "P"})).json()
    return wh["id"], bn["id"], sk["id"]


@pytest.mark.asyncio
async def test_picklist_create_and_record(client):
    wh_id, bin_id, sku_id = await _seed(client)
    r = await client.post(
        "/api/v1/picklists",
        json={
            "reference": "PL-1",
            "warehouse_id": wh_id,
            "lines": [{"sku_id": sku_id, "bin_id": bin_id, "quantity": 5}],
        },
    )
    assert r.status_code == 201
    body = r.json()
    line_id = body["lines"][0]["id"]
    assert body["status"] == "open"

    partial = await client.post(
        f"/api/v1/picklists/{body['id']}/record",
        json={"picklist_line_id": line_id, "picked_quantity": 2},
    )
    assert partial.json()["status"] == "in_progress"

    full = await client.post(
        f"/api/v1/picklists/{body['id']}/record",
        json={"picklist_line_id": line_id, "picked_quantity": 5},
    )
    assert full.json()["status"] == "complete"


@pytest.mark.asyncio
async def test_pick_cannot_exceed_requested(client):
    wh_id, bin_id, sku_id = await _seed(client)
    pl = (
        await client.post(
            "/api/v1/picklists",
            json={
                "reference": "PL-2",
                "warehouse_id": wh_id,
                "lines": [{"sku_id": sku_id, "bin_id": bin_id, "quantity": 3}],
            },
        )
    ).json()
    line_id = pl["lines"][0]["id"]

    bad = await client.post(
        f"/api/v1/picklists/{pl['id']}/record",
        json={"picklist_line_id": line_id, "picked_quantity": 10},
    )
    assert bad.status_code == 400
