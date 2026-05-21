import pytest


async def _seed(client):
    wh = (await client.post("/api/v1/warehouses", json={"code": "WH-O", "name": "O"})).json()
    sk = (await client.post("/api/v1/skus", json={"code": "SKU-O", "name": "O"})).json()
    return wh["id"], sk["id"]


@pytest.mark.asyncio
async def test_create_order_with_lines(client):
    wh_id, sku_id = await _seed(client)
    r = await client.post(
        "/api/v1/orders",
        json={
            "order_number": "ORD-1",
            "warehouse_id": wh_id,
            "customer_name": "Bob",
            "lines": [{"sku_id": sku_id, "quantity_ordered": 3}],
        },
    )
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "new"
    assert body["lines"][0]["quantity_ordered"] == 3


@pytest.mark.asyncio
async def test_order_status_filter(client):
    wh_id, sku_id = await _seed(client)
    order = (
        await client.post(
            "/api/v1/orders",
            json={
                "order_number": "ORD-2",
                "warehouse_id": wh_id,
                "customer_name": "Bob",
                "lines": [{"sku_id": sku_id, "quantity_ordered": 1}],
            },
        )
    ).json()
    await client.patch(f"/api/v1/orders/{order['id']}", json={"status": "released"})

    released = (await client.get("/api/v1/orders?status_filter=released")).json()
    assert any(o["id"] == order["id"] for o in released)
    new_orders = (await client.get("/api/v1/orders?status_filter=new")).json()
    assert all(o["id"] != order["id"] for o in new_orders)
