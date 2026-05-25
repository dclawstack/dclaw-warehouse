import pytest


async def _wh(client, code="WH-WCS"):
    return (await client.post("/api/v1/warehouses", json={"code": code, "name": "W"})).json()


async def _device(client, wh, code="CONV-1", kind="conveyor", status="online", lanes=1):
    d = (
        await client.post(
            "/api/v1/wcs/devices",
            json={
                "warehouse_id": wh["id"],
                "code": code,
                "kind": kind,
                "lanes_count": lanes,
            },
        )
    ).json()
    if status != "offline":
        await client.patch(f"/api/v1/wcs/devices/{d['id']}", json={"status": status})
    return d


@pytest.mark.asyncio
async def test_device_unique_code_per_warehouse(client):
    wh = await _wh(client, "WH-DV")
    await client.post(
        "/api/v1/wcs/devices",
        json={"warehouse_id": wh["id"], "code": "C1", "kind": "conveyor"},
    )
    dup = await client.post(
        "/api/v1/wcs/devices",
        json={"warehouse_id": wh["id"], "code": "C1", "kind": "sorter"},
    )
    assert dup.status_code == 409


@pytest.mark.asyncio
async def test_command_queue_dispatch_ack(client):
    wh = await _wh(client, "WH-CMD")
    d = await _device(client, wh)

    cmd = (
        await client.post(
            "/api/v1/wcs/commands",
            json={"device_id": d["id"], "kind": "start", "payload": {"speed": 100}},
        )
    ).json()
    assert cmd["status"] == "dispatched"
    assert cmd["dispatched_at"] is not None

    acked = await client.post(
        f"/api/v1/wcs/commands/{cmd['id']}/ack", json={"success": True}
    )
    assert acked.json()["status"] == "acknowledged"
    assert acked.json()["acknowledged_at"] is not None


@pytest.mark.asyncio
async def test_command_to_offline_device_fails(client):
    wh = await _wh(client, "WH-OFF")
    d = await _device(client, wh, status="offline")
    cmd = (
        await client.post(
            "/api/v1/wcs/commands", json={"device_id": d["id"], "kind": "start"}
        )
    ).json()
    assert cmd["status"] == "failed"
    assert "offline" in (cmd["error"] or "")


@pytest.mark.asyncio
async def test_event_status_change_updates_device(client):
    wh = await _wh(client, "WH-EV")
    d = await _device(client, wh, status="online")
    await client.post(
        "/api/v1/wcs/events",
        json={
            "device_id": d["id"],
            "kind": "status_change",
            "payload": {"status": "fault"},
        },
    )
    refreshed = (await client.get(f"/api/v1/wcs/devices?warehouse_id={wh['id']}")).json()
    assert refreshed[0]["status"] == "fault"


@pytest.mark.asyncio
async def test_sort_lane_exact_sku_match(client):
    wh = await _wh(client, "WH-S1")
    sorter = await _device(client, wh, code="SRT-1", kind="sorter", lanes=10)
    sku = (await client.post("/api/v1/skus", json={"code": "FAST-X", "name": "F"})).json()

    # Set up two rules: pattern (priority 1, lane 5) and exact (priority 0, lane 7).
    # Exact should always win regardless of priority.
    await client.post(
        "/api/v1/wcs/sortation-rules",
        json={
            "device_id": sorter["id"],
            "sku_code_pattern": "FAST-%",
            "lane": 5,
            "priority": 10,
        },
    )
    await client.post(
        "/api/v1/wcs/sortation-rules",
        json={"device_id": sorter["id"], "sku_id": sku["id"], "lane": 7, "priority": 0},
    )

    r = await client.post(
        "/api/v1/wcs/sort", json={"device_id": sorter["id"], "sku_id": sku["id"]}
    )
    assert r.json()["lane"] == 7


@pytest.mark.asyncio
async def test_sort_lane_pattern_match(client):
    wh = await _wh(client, "WH-S2")
    sorter = await _device(client, wh, code="SRT-2", kind="sorter", lanes=10)
    sku = (await client.post("/api/v1/skus", json={"code": "FOO-42", "name": "F"})).json()
    await client.post(
        "/api/v1/wcs/sortation-rules",
        json={
            "device_id": sorter["id"],
            "sku_code_pattern": "FOO-%",
            "lane": 3,
            "priority": 5,
        },
    )
    r = await client.post(
        "/api/v1/wcs/sort", json={"device_id": sorter["id"], "sku_id": sku["id"]}
    )
    assert r.json()["lane"] == 3


@pytest.mark.asyncio
async def test_sort_lane_no_match_returns_null(client):
    wh = await _wh(client, "WH-S3")
    sorter = await _device(client, wh, code="SRT-3", kind="sorter", lanes=5)
    sku = (await client.post("/api/v1/skus", json={"code": "ORPHAN", "name": "O"})).json()
    r = await client.post(
        "/api/v1/wcs/sort", json={"device_id": sorter["id"], "sku_id": sku["id"]}
    )
    assert r.json()["lane"] is None


@pytest.mark.asyncio
async def test_rule_requires_sorter(client):
    wh = await _wh(client, "WH-CN")
    conveyor = await _device(client, wh, code="CV-1", kind="conveyor")
    r = await client.post(
        "/api/v1/wcs/sortation-rules",
        json={"device_id": conveyor["id"], "lane": 1, "sku_code_pattern": "%"},
    )
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_rule_lane_exceeds_count(client):
    wh = await _wh(client, "WH-LX")
    sorter = await _device(client, wh, code="SRT-LX", kind="sorter", lanes=3)
    r = await client.post(
        "/api/v1/wcs/sortation-rules",
        json={"device_id": sorter["id"], "lane": 5, "sku_code_pattern": "%"},
    )
    assert r.status_code == 400
