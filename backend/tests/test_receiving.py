import pytest


async def _seed(client):
    wh = (await client.post("/api/v1/warehouses", json={"code": "WH-R", "name": "R"})).json()
    sk = (await client.post("/api/v1/skus", json={"code": "SKU-R", "name": "R"})).json()
    return wh["id"], sk["id"]


@pytest.mark.asyncio
async def test_asn_with_lines(client):
    wh_id, sku_id = await _seed(client)
    r = await client.post(
        "/api/v1/asns",
        json={
            "reference": "ASN-1",
            "supplier_name": "Acme",
            "warehouse_id": wh_id,
            "lines": [{"sku_id": sku_id, "expected_quantity": 100}],
        },
    )
    assert r.status_code == 201
    body = r.json()
    assert len(body["lines"]) == 1
    assert body["lines"][0]["expected_quantity"] == 100


@pytest.mark.asyncio
async def test_receipt_against_asn(client):
    wh_id, sku_id = await _seed(client)
    asn = (
        await client.post(
            "/api/v1/asns",
            json={
                "reference": "ASN-2",
                "supplier_name": "Acme",
                "warehouse_id": wh_id,
                "lines": [{"sku_id": sku_id, "expected_quantity": 50}],
            },
        )
    ).json()

    r = await client.post(
        "/api/v1/receipts",
        json={
            "reference": "RCV-1",
            "warehouse_id": wh_id,
            "asn_id": asn["id"],
            "lines": [{"sku_id": sku_id, "quantity": 50}],
        },
    )
    assert r.status_code == 201
    assert r.json()["asn_id"] == asn["id"]


@pytest.mark.asyncio
async def test_receipt_duplicate_reference(client):
    wh_id, sku_id = await _seed(client)
    await client.post(
        "/api/v1/receipts",
        json={
            "reference": "RCV-DUP",
            "warehouse_id": wh_id,
            "lines": [{"sku_id": sku_id, "quantity": 1}],
        },
    )
    r = await client.post(
        "/api/v1/receipts",
        json={
            "reference": "RCV-DUP",
            "warehouse_id": wh_id,
            "lines": [{"sku_id": sku_id, "quantity": 2}],
        },
    )
    assert r.status_code == 409
