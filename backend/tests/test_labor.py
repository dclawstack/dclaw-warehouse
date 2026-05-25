from datetime import datetime, timedelta, timezone

import pytest


async def _wh(client, code="WH-LAB"):
    return (await client.post("/api/v1/warehouses", json={"code": code, "name": "L"})).json()


@pytest.mark.asyncio
async def test_worker_crud(client):
    r = await client.post(
        "/api/v1/workers", json={"code": "W-001", "name": "Alice", "role": "picker"}
    )
    assert r.status_code == 201
    wid = r.json()["id"]

    dup = await client.post("/api/v1/workers", json={"code": "W-001", "name": "Bob"})
    assert dup.status_code == 409

    upd = await client.patch(f"/api/v1/workers/{wid}", json={"is_active": False})
    assert upd.json()["is_active"] is False

    active = await client.get("/api/v1/workers?active=true")
    assert all(w["id"] != wid for w in active.json())


@pytest.mark.asyncio
async def test_shift_lifecycle_clock_in_out(client):
    wh = await _wh(client)
    w = (await client.post("/api/v1/workers", json={"code": "W-CL", "name": "Cleo"})).json()
    start = datetime.now(timezone.utc).replace(microsecond=0)
    end = start + timedelta(hours=8)
    shift = (
        await client.post(
            "/api/v1/shifts",
            json={
                "worker_id": w["id"],
                "warehouse_id": wh["id"],
                "scheduled_start": start.isoformat(),
                "scheduled_end": end.isoformat(),
            },
        )
    ).json()
    assert shift["status"] == "scheduled"

    ci = await client.post(f"/api/v1/shifts/{shift['id']}/clock-in", json={})
    assert ci.json()["status"] == "active"
    assert ci.json()["actual_start"] is not None

    co = await client.post(f"/api/v1/shifts/{shift['id']}/clock-out", json={})
    assert co.json()["status"] == "complete"
    assert co.json()["actual_end"] is not None


@pytest.mark.asyncio
async def test_shift_invalid_times(client):
    wh = await _wh(client, "WH-IV")
    w = (await client.post("/api/v1/workers", json={"code": "W-IV", "name": "I"})).json()
    now = datetime.now(timezone.utc)
    r = await client.post(
        "/api/v1/shifts",
        json={
            "worker_id": w["id"],
            "warehouse_id": wh["id"],
            "scheduled_start": now.isoformat(),
            "scheduled_end": now.isoformat(),
        },
    )
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_clock_out_requires_active(client):
    wh = await _wh(client, "WH-CO")
    w = (await client.post("/api/v1/workers", json={"code": "W-CO", "name": "C"})).json()
    start = datetime.now(timezone.utc)
    end = start + timedelta(hours=1)
    shift = (
        await client.post(
            "/api/v1/shifts",
            json={
                "worker_id": w["id"],
                "warehouse_id": wh["id"],
                "scheduled_start": start.isoformat(),
                "scheduled_end": end.isoformat(),
            },
        )
    ).json()
    r = await client.post(f"/api/v1/shifts/{shift['id']}/clock-out", json={})
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_leaderboard_reflects_completed_picks(client):
    wh = await _wh(client, "WH-LB")
    w = (
        await client.post("/api/v1/workers", json={"code": "W-LB", "name": "Leader"})
    ).json()

    # Set up a picklist completed by W-LB.
    zone = (
        await client.post(
            "/api/v1/zones", json={"warehouse_id": wh["id"], "code": "Z", "name": "Z"}
        )
    ).json()
    bin_ = (
        await client.post("/api/v1/bins", json={"zone_id": zone["id"], "code": "B"})
    ).json()
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-LB", "name": "L"})).json()
    pl = (
        await client.post(
            "/api/v1/picklists",
            json={
                "reference": "PL-LB-1",
                "warehouse_id": wh["id"],
                "assigned_to": "W-LB",
                "lines": [{"sku_id": sku["id"], "bin_id": bin_["id"], "quantity": 5}],
            },
        )
    ).json()
    line_id = pl["lines"][0]["id"]
    await client.post(
        f"/api/v1/picklists/{pl['id']}/record",
        json={"picklist_line_id": line_id, "picked_quantity": 5},
    )

    # Also record a completed shift so units_per_hour is computed.
    start = datetime.now(timezone.utc) - timedelta(hours=2)
    end = datetime.now(timezone.utc)
    shift = (
        await client.post(
            "/api/v1/shifts",
            json={
                "worker_id": w["id"],
                "warehouse_id": wh["id"],
                "scheduled_start": start.isoformat(),
                "scheduled_end": end.isoformat(),
            },
        )
    ).json()
    await client.post(
        f"/api/v1/shifts/{shift['id']}/clock-in", json={"at": start.isoformat()}
    )
    await client.post(
        f"/api/v1/shifts/{shift['id']}/clock-out", json={"at": end.isoformat()}
    )

    lb = (await client.get("/api/v1/labor/leaderboard")).json()
    me = next(r for r in lb if r["code"] == "W-LB")
    assert me["picks_completed"] == 1
    assert me["units_picked"] == 5
    assert me["shift_hours"] > 0
    assert me["units_per_hour"] > 0


@pytest.mark.asyncio
async def test_forecast_with_no_history(client):
    r = await client.get("/api/v1/labor/forecast")
    assert r.status_code == 200
    body = r.json()
    assert body["days_with_data"] == 0
    assert body["avg_daily_units"] == 0
    assert body["required_workers"] == 0
    assert body["capacity_gap"] == -body["scheduled_workers_today"]


@pytest.mark.asyncio
async def test_forecast_invalid_days(client):
    r = await client.get("/api/v1/labor/leaderboard?days=0")
    assert r.status_code == 400
    r2 = await client.get("/api/v1/labor/leaderboard?days=500")
    assert r2.status_code == 400
