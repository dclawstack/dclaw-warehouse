from datetime import datetime, timezone

import pytest


async def _wh(client, code="WH-YRD"):
    return (await client.post("/api/v1/warehouses", json={"code": code, "name": "Y"})).json()


async def _trailer(client, plate="ABC-001"):
    return (
        await client.post(
            "/api/v1/trailers", json={"license_plate": plate, "carrier": "Acme"}
        )
    ).json()


@pytest.mark.asyncio
async def test_dock_door_unique_per_warehouse(client):
    wh = await _wh(client, "WH-D1")
    r = await client.post(
        "/api/v1/dock-doors", json={"warehouse_id": wh["id"], "number": "1", "kind": "inbound"}
    )
    assert r.status_code == 201

    dup = await client.post(
        "/api/v1/dock-doors", json={"warehouse_id": wh["id"], "number": "1"}
    )
    assert dup.status_code == 409


@pytest.mark.asyncio
async def test_trailer_duplicate_plate(client):
    await client.post("/api/v1/trailers", json={"license_plate": "DUP-1"})
    r = await client.post("/api/v1/trailers", json={"license_plate": "DUP-1"})
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_appointment_lifecycle_with_auto_assign(client):
    wh = await _wh(client, "WH-AP")
    t = await _trailer(client, "PLT-AP-1")
    # Two inbound docks; #1 occupied, #2 available — auto-assign should pick #2.
    d1 = (
        await client.post(
            "/api/v1/dock-doors",
            json={"warehouse_id": wh["id"], "number": "1", "kind": "inbound"},
        )
    ).json()
    d2 = (
        await client.post(
            "/api/v1/dock-doors",
            json={"warehouse_id": wh["id"], "number": "2", "kind": "inbound"},
        )
    ).json()
    await client.patch(f"/api/v1/dock-doors/{d1['id']}", json={"status": "occupied"})

    appt = (
        await client.post(
            "/api/v1/appointments",
            json={
                "trailer_id": t["id"],
                "warehouse_id": wh["id"],
                "kind": "inbound",
                "scheduled_at": datetime.now(timezone.utc).isoformat(),
            },
        )
    ).json()
    assert appt["status"] == "scheduled"

    ci = await client.post(f"/api/v1/appointments/{appt['id']}/check-in")
    assert ci.json()["status"] == "checked_in"
    assert ci.json()["checked_in_at"] is not None

    assigned = await client.post(
        f"/api/v1/appointments/{appt['id']}/assign-dock", json={}
    )
    body = assigned.json()
    assert body["status"] == "at_dock"
    assert body["dock_door_id"] == d2["id"]
    assert body["docked_at"] is not None

    # Verify dock #2 is now occupied.
    docks = (await client.get(f"/api/v1/dock-doors?warehouse_id={wh['id']}")).json()
    d2_now = next(d for d in docks if d["id"] == d2["id"])
    assert d2_now["status"] == "occupied"

    departed = await client.post(f"/api/v1/appointments/{appt['id']}/depart")
    assert departed.json()["status"] == "departed"
    assert departed.json()["departed_at"] is not None

    # Dock #2 should be free again.
    docks2 = (await client.get(f"/api/v1/dock-doors?warehouse_id={wh['id']}")).json()
    d2_freed = next(d for d in docks2 if d["id"] == d2["id"])
    assert d2_freed["status"] == "available"


@pytest.mark.asyncio
async def test_explicit_dock_kind_mismatch_409(client):
    wh = await _wh(client, "WH-KM")
    t = await _trailer(client, "PLT-KM-1")
    dock = (
        await client.post(
            "/api/v1/dock-doors",
            json={"warehouse_id": wh["id"], "number": "1", "kind": "outbound"},
        )
    ).json()
    appt = (
        await client.post(
            "/api/v1/appointments",
            json={
                "trailer_id": t["id"],
                "warehouse_id": wh["id"],
                "kind": "inbound",
                "scheduled_at": datetime.now(timezone.utc).isoformat(),
            },
        )
    ).json()
    r = await client.post(
        f"/api/v1/appointments/{appt['id']}/assign-dock",
        json={"dock_door_id": dock["id"]},
    )
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_assign_with_no_available_dock(client):
    wh = await _wh(client, "WH-NA")
    t = await _trailer(client, "PLT-NA-1")
    dock = (
        await client.post(
            "/api/v1/dock-doors",
            json={"warehouse_id": wh["id"], "number": "1", "kind": "inbound"},
        )
    ).json()
    await client.patch(f"/api/v1/dock-doors/{dock['id']}", json={"status": "occupied"})
    appt = (
        await client.post(
            "/api/v1/appointments",
            json={
                "trailer_id": t["id"],
                "warehouse_id": wh["id"],
                "kind": "inbound",
                "scheduled_at": datetime.now(timezone.utc).isoformat(),
            },
        )
    ).json()
    r = await client.post(f"/api/v1/appointments/{appt['id']}/assign-dock", json={})
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_check_in_blocked_when_not_scheduled(client):
    wh = await _wh(client, "WH-BL")
    t = await _trailer(client, "PLT-BL")
    appt = (
        await client.post(
            "/api/v1/appointments",
            json={
                "trailer_id": t["id"],
                "warehouse_id": wh["id"],
                "kind": "outbound",
                "scheduled_at": datetime.now(timezone.utc).isoformat(),
            },
        )
    ).json()
    await client.post(f"/api/v1/appointments/{appt['id']}/check-in")
    r = await client.post(f"/api/v1/appointments/{appt['id']}/check-in")
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_yard_status_snapshot(client):
    wh = await _wh(client, "WH-SN")
    t = await _trailer(client, "PLT-SN")
    d1 = (
        await client.post(
            "/api/v1/dock-doors", json={"warehouse_id": wh["id"], "number": "1"}
        )
    ).json()
    appt = (
        await client.post(
            "/api/v1/appointments",
            json={
                "trailer_id": t["id"],
                "warehouse_id": wh["id"],
                "kind": "inbound",
                "scheduled_at": datetime.now(timezone.utc).isoformat(),
            },
        )
    ).json()
    await client.post(f"/api/v1/appointments/{appt['id']}/check-in")
    await client.post(f"/api/v1/appointments/{appt['id']}/assign-dock", json={})

    snap = (await client.get(f"/api/v1/yard/status?warehouse_id={wh['id']}")).json()
    assert snap["docks_occupied"] == 1
    assert snap["docks_available"] == 0
    assert snap["trailers_in_yard"] == 1
    assert len(snap["appointments_today"]) == 1
    assert snap["appointments_today"][0]["dock_door_id"] == d1["id"]
