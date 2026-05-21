import pytest


async def _seed_warehouse(client):
    wh = (await client.post("/api/v1/warehouses", json={"code": "WH-PUT", "name": "P"})).json()
    storage = (
        await client.post(
            "/api/v1/zones",
            json={"warehouse_id": wh["id"], "code": "STORE", "name": "Storage", "kind": "storage"},
        )
    ).json()
    staging = (
        await client.post(
            "/api/v1/zones",
            json={"warehouse_id": wh["id"], "code": "STAGE", "name": "Staging", "kind": "staging"},
        )
    ).json()
    bins = {}
    for code, aisle, zone in [
        ("S-A1", "1", storage),
        ("S-A5", "5", storage),
        ("S-A10", "10", storage),
        ("STAGE-1", "0", staging),
    ]:
        b = (
            await client.post(
                "/api/v1/bins",
                json={
                    "zone_id": zone["id"],
                    "code": code,
                    "aisle": aisle,
                    "capacity_units": 100,
                },
            )
        ).json()
        bins[code] = b
    return wh, bins


@pytest.mark.asyncio
async def test_suggest_bin_prefers_consolidation(client):
    wh, bins = await _seed_warehouse(client)
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-CONS", "name": "C"})).json()
    # Seed existing stock of this SKU in S-A5.
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku["id"], "bin_id": bins["S-A5"]["id"], "quantity_delta": 10},
    )

    r = await client.post(
        "/api/v1/receiving/suggest-bin",
        json={"warehouse_id": wh["id"], "sku_id": sku["id"], "quantity": 5},
    )
    assert r.status_code == 200
    body = r.json()
    assert body[0]["bin_code"] == "S-A5"
    assert body[0]["has_same_sku"] is True


@pytest.mark.asyncio
async def test_suggest_bin_velocity_a_prefers_low_aisle(client):
    wh, bins = await _seed_warehouse(client)
    sku = (
        await client.post(
            "/api/v1/skus",
            json={"code": "SKU-A", "name": "FastMover", "velocity_class": "A"},
        )
    ).json()
    r = await client.post(
        "/api/v1/receiving/suggest-bin",
        json={"warehouse_id": wh["id"], "sku_id": sku["id"], "quantity": 5},
    )
    body = r.json()
    storage_picks = [b for b in body if b["zone_kind"] == "storage"]
    assert storage_picks[0]["bin_code"] == "S-A1"


@pytest.mark.asyncio
async def test_suggest_bin_cross_dock_prefers_staging(client):
    wh, bins = await _seed_warehouse(client)
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-XD", "name": "XD"})).json()
    r = await client.post(
        "/api/v1/receiving/suggest-bin",
        json={
            "warehouse_id": wh["id"],
            "sku_id": sku["id"],
            "quantity": 5,
            "cross_dock": True,
        },
    )
    body = r.json()
    assert body[0]["bin_code"] == "STAGE-1"
    assert body[0]["zone_kind"] == "staging"


@pytest.mark.asyncio
async def test_generate_tasks_and_complete_increments_inventory(client):
    wh, bins = await _seed_warehouse(client)
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-RCV", "name": "R"})).json()

    receipt = (
        await client.post(
            "/api/v1/receipts",
            json={
                "reference": "RCV-PUT-1",
                "warehouse_id": wh["id"],
                "lines": [{"sku_id": sku["id"], "quantity": 20}],
            },
        )
    ).json()

    gen = await client.post(
        f"/api/v1/receipts/{receipt['id']}/generate-tasks",
        json={"hold_line_ids": []},
    )
    assert gen.status_code == 201
    tasks = gen.json()
    assert len(tasks) == 1
    task = tasks[0]
    assert task["status"] == "pending"
    assert task["suggested_bin_id"] is not None
    assert task["is_cross_dock"] is False

    complete = await client.post(
        f"/api/v1/putaway-tasks/{task['id']}/complete",
        json={"assigned_bin_id": task["suggested_bin_id"]},
    )
    assert complete.status_code == 200
    assert complete.json()["status"] == "complete"

    summary = (await client.get(f"/api/v1/inventory/summary/{sku['id']}")).json()
    assert summary["total_quantity"] == 20


@pytest.mark.asyncio
async def test_generate_tasks_detects_cross_dock(client):
    wh, bins = await _seed_warehouse(client)
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-XD2", "name": "X"})).json()
    # Create an open order needing this SKU at this warehouse.
    await client.post(
        "/api/v1/orders",
        json={
            "order_number": "ORD-XD-1",
            "warehouse_id": wh["id"],
            "customer_name": "C",
            "lines": [{"sku_id": sku["id"], "quantity_ordered": 5}],
        },
    )

    receipt = (
        await client.post(
            "/api/v1/receipts",
            json={
                "reference": "RCV-XD-1",
                "warehouse_id": wh["id"],
                "lines": [{"sku_id": sku["id"], "quantity": 10}],
            },
        )
    ).json()

    gen = await client.post(
        f"/api/v1/receipts/{receipt['id']}/generate-tasks",
        json={"hold_line_ids": []},
    )
    task = gen.json()[0]
    assert task["is_cross_dock"] is True


@pytest.mark.asyncio
async def test_generate_tasks_honors_hold(client):
    wh, _ = await _seed_warehouse(client)
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-HLD", "name": "H"})).json()
    receipt = (
        await client.post(
            "/api/v1/receipts",
            json={
                "reference": "RCV-HLD-1",
                "warehouse_id": wh["id"],
                "lines": [{"sku_id": sku["id"], "quantity": 3}],
            },
        )
    ).json()
    line_id = receipt["lines"][0]["id"]

    gen = await client.post(
        f"/api/v1/receipts/{receipt['id']}/generate-tasks",
        json={"hold_line_ids": [line_id]},
    )
    task = gen.json()[0]
    assert task["is_on_hold"] is True
    assert task["status"] == "on_hold"

    fail = await client.post(
        f"/api/v1/putaway-tasks/{task['id']}/complete",
        json={"assigned_bin_id": "00000000-0000-0000-0000-000000000000"},
    )
    assert fail.status_code == 409


@pytest.mark.asyncio
async def test_generate_tasks_twice_conflicts(client):
    wh, _ = await _seed_warehouse(client)
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-DUP", "name": "D"})).json()
    receipt = (
        await client.post(
            "/api/v1/receipts",
            json={
                "reference": "RCV-DUP-1",
                "warehouse_id": wh["id"],
                "lines": [{"sku_id": sku["id"], "quantity": 1}],
            },
        )
    ).json()
    await client.post(
        f"/api/v1/receipts/{receipt['id']}/generate-tasks", json={"hold_line_ids": []}
    )
    r = await client.post(
        f"/api/v1/receipts/{receipt['id']}/generate-tasks", json={"hold_line_ids": []}
    )
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_hold_endpoint_marks_task(client):
    wh, _ = await _seed_warehouse(client)
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-HLD2", "name": "H"})).json()
    receipt = (
        await client.post(
            "/api/v1/receipts",
            json={
                "reference": "RCV-HLD-2",
                "warehouse_id": wh["id"],
                "lines": [{"sku_id": sku["id"], "quantity": 1}],
            },
        )
    ).json()
    gen = await client.post(
        f"/api/v1/receipts/{receipt['id']}/generate-tasks", json={"hold_line_ids": []}
    )
    task = gen.json()[0]
    hold = await client.post(
        f"/api/v1/putaway-tasks/{task['id']}/hold", json={"notes": "damaged"}
    )
    assert hold.json()["status"] == "on_hold"
    assert hold.json()["notes"] == "damaged"
