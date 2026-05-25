import pytest


async def _wh(client, code="WH-RB"):
    return (await client.post("/api/v1/warehouses", json={"code": code, "name": "R"})).json()


async def _bin(client, wh):
    zone = (
        await client.post(
            "/api/v1/zones", json={"warehouse_id": wh["id"], "code": "Z", "name": "Z"}
        )
    ).json()
    return (
        await client.post("/api/v1/bins", json={"zone_id": zone["id"], "code": "B-RB"})
    ).json()


async def _robot(client, wh, code, kind="amr", status="idle", battery=100):
    r = (
        await client.post(
            "/api/v1/robots",
            json={"warehouse_id": wh["id"], "code": code, "kind": kind},
        )
    ).json()
    await client.patch(
        f"/api/v1/robots/{r['id']}", json={"status": status, "battery_pct": battery}
    )
    return r


@pytest.mark.asyncio
async def test_robot_unique_code_per_warehouse(client):
    wh = await _wh(client, "WH-DUP-RB")
    await client.post(
        "/api/v1/robots",
        json={"warehouse_id": wh["id"], "code": "R1", "kind": "amr"},
    )
    dup = await client.post(
        "/api/v1/robots",
        json={"warehouse_id": wh["id"], "code": "R1", "kind": "agv"},
    )
    assert dup.status_code == 409


@pytest.mark.asyncio
async def test_allocation_picks_idle_charged_correct_kind(client):
    wh = await _wh(client, "WH-AL")
    bin_ = await _bin(client, wh)
    # AMR low battery, AMR fault, AMR good — third should win.
    await _robot(client, wh, "R-LOW", kind="amr", battery=10)
    await _robot(client, wh, "R-FAULT", kind="amr", status="fault", battery=100)
    good = await _robot(client, wh, "R-GOOD", kind="amr", battery=95)
    # Also: an arm (wrong kind for required_kind=amr).
    await _robot(client, wh, "R-ARM", kind="arm", battery=100)

    task = (
        await client.post(
            "/api/v1/robot-tasks",
            json={
                "warehouse_id": wh["id"],
                "kind": "move",
                "source_bin_id": bin_["id"],
                "destination_bin_id": bin_["id"],
                "required_kind": "amr",
            },
        )
    ).json()
    assert task["status"] == "dispatched"
    assert task["assigned_robot_id"] == good["id"]
    assert task["dispatched_at"] is not None

    # Good robot now busy.
    refreshed = (await client.get(f"/api/v1/robots?warehouse_id={wh['id']}")).json()
    good_now = next(r for r in refreshed if r["id"] == good["id"])
    assert good_now["status"] == "busy"


@pytest.mark.asyncio
async def test_no_eligible_robot(client):
    wh = await _wh(client, "WH-NO")
    bin_ = await _bin(client, wh)
    await _robot(client, wh, "R-FAULT", kind="amr", status="fault", battery=100)

    task = (
        await client.post(
            "/api/v1/robot-tasks",
            json={
                "warehouse_id": wh["id"],
                "kind": "move",
                "source_bin_id": bin_["id"],
                "required_kind": "amr",
            },
        )
    ).json()
    assert task["status"] == "failed"
    assert "no eligible robot" in (task["error"] or "")


@pytest.mark.asyncio
async def test_telemetry_updates_robot(client):
    wh = await _wh(client, "WH-TM")
    r = await _robot(client, wh, "R-TM", battery=80, status="idle")

    upd = await client.post(
        f"/api/v1/robots/{r['id']}/telemetry",
        json={"battery_pct": 42, "status": "charging"},
    )
    body = upd.json()
    assert body["battery_pct"] == 42
    assert body["status"] == "charging"
    assert body["last_seen_at"] is not None


@pytest.mark.asyncio
async def test_move_task_transfers_inventory_on_ack(client):
    wh = await _wh(client, "WH-MV")
    zone = (
        await client.post(
            "/api/v1/zones", json={"warehouse_id": wh["id"], "code": "Z", "name": "Z"}
        )
    ).json()
    src = (
        await client.post("/api/v1/bins", json={"zone_id": zone["id"], "code": "SRC"})
    ).json()
    dst = (
        await client.post("/api/v1/bins", json={"zone_id": zone["id"], "code": "DST"})
    ).json()
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-MV", "name": "M"})).json()
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku["id"], "bin_id": src["id"], "quantity_delta": 10},
    )
    await _robot(client, wh, "R-MV", battery=100, status="idle")

    task = (
        await client.post(
            "/api/v1/robot-tasks",
            json={
                "warehouse_id": wh["id"],
                "kind": "move",
                "source_bin_id": src["id"],
                "destination_bin_id": dst["id"],
                "sku_id": sku["id"],
                "quantity": 4,
            },
        )
    ).json()
    assert task["status"] == "dispatched"

    ack = await client.post(
        f"/api/v1/robot-tasks/{task['id']}/ack", json={"success": True}
    )
    assert ack.json()["status"] == "complete"
    assert ack.json()["completed_at"] is not None

    src_inv = (await client.get(f"/api/v1/inventory/by-bin/{src['id']}")).json()
    dst_inv = (await client.get(f"/api/v1/inventory/by-bin/{dst['id']}")).json()
    assert sum(r["quantity"] for r in src_inv if r["sku_id"] == sku["id"]) == 6
    assert sum(r["quantity"] for r in dst_inv if r["sku_id"] == sku["id"]) == 4


@pytest.mark.asyncio
async def test_failed_ack_frees_robot(client):
    wh = await _wh(client, "WH-FA")
    bin_ = await _bin(client, wh)
    r = await _robot(client, wh, "R-FA", battery=100)
    task = (
        await client.post(
            "/api/v1/robot-tasks",
            json={
                "warehouse_id": wh["id"],
                "kind": "move",
                "source_bin_id": bin_["id"],
                "destination_bin_id": bin_["id"],
            },
        )
    ).json()
    ack = await client.post(
        f"/api/v1/robot-tasks/{task['id']}/ack",
        json={"success": False, "error": "stuck"},
    )
    assert ack.json()["status"] == "failed"
    assert ack.json()["error"] == "stuck"
    refreshed = (await client.get(f"/api/v1/robots?warehouse_id={wh['id']}")).json()
    me = next(x for x in refreshed if x["id"] == r["id"])
    assert me["status"] == "idle"


@pytest.mark.asyncio
async def test_charge_task_sets_robot_charging(client):
    wh = await _wh(client, "WH-CH")
    bin_ = await _bin(client, wh)
    r = await _robot(client, wh, "R-CH", battery=20)
    task = (
        await client.post(
            "/api/v1/robot-tasks",
            json={
                "warehouse_id": wh["id"],
                "kind": "charge",
                "destination_bin_id": bin_["id"],
            },
        )
    ).json()
    await client.post(f"/api/v1/robot-tasks/{task['id']}/ack", json={"success": True})
    refreshed = (await client.get(f"/api/v1/robots?warehouse_id={wh['id']}")).json()
    me = next(x for x in refreshed if x["id"] == r["id"])
    assert me["status"] == "charging"


@pytest.mark.asyncio
async def test_fleet_snapshot(client):
    wh = await _wh(client, "WH-FL")
    await _robot(client, wh, "R-1", battery=90, status="idle")
    await _robot(client, wh, "R-2", battery=50, status="charging")
    snap = (await client.get(f"/api/v1/robotics/fleet?warehouse_id={wh['id']}")).json()
    assert len(snap["robots"]) == 2
    assert snap["by_status"] == {"idle": 1, "charging": 1}
    assert snap["avg_battery_pct"] == 70.0
