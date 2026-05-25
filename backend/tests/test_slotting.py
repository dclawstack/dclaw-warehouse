import pytest


async def _seed_warehouse(client, code="WH-SLOT"):
    wh = (await client.post("/api/v1/warehouses", json={"code": code, "name": "S"})).json()
    storage = (
        await client.post(
            "/api/v1/zones",
            json={"warehouse_id": wh["id"], "code": "STORE", "name": "Storage", "kind": "storage"},
        )
    ).json()
    bins = {}
    for code, aisle, cap in [
        ("F-A1", "1", 200),
        ("F-A2", "2", 200),
        ("D-A9", "9", 200),
        ("D-A10", "10", 200),
    ]:
        b = (
            await client.post(
                "/api/v1/bins",
                json={
                    "zone_id": storage["id"],
                    "code": code,
                    "aisle": aisle,
                    "capacity_units": cap,
                },
            )
        ).json()
        bins[code] = b
    return wh, bins


@pytest.mark.asyncio
async def test_analyze_with_no_picks_classifies_all_as_c(client):
    for code in ("SKU-X", "SKU-Y"):
        await client.post("/api/v1/skus", json={"code": code, "name": code})
    r = await client.post("/api/v1/slotting/analyze", json={"lookback_days": 30})
    body = r.json()
    assert body["total_skus"] == 2
    assert body["c_count"] == 2
    assert body["a_count"] == 0
    assert body["b_count"] == 0


@pytest.mark.asyncio
async def test_analyze_classifies_by_pick_volume(client):
    wh, bins = await _seed_warehouse(client)
    skus = []
    for code in ("FAST", "MID-1", "MID-2", "SLOW-1", "SLOW-2"):
        s = (await client.post("/api/v1/skus", json={"code": code, "name": code})).json()
        skus.append(s)
    fast, mid1, mid2, slow1, slow2 = skus

    # Set up + complete a picklist for FAST with high quantity.
    pl = (
        await client.post(
            "/api/v1/picklists",
            json={
                "reference": "PL-S-1",
                "warehouse_id": wh["id"],
                "lines": [
                    {"sku_id": fast["id"], "bin_id": bins["D-A10"]["id"], "quantity": 100},
                    {"sku_id": mid1["id"], "bin_id": bins["F-A1"]["id"], "quantity": 20},
                ],
            },
        )
    ).json()
    for line in pl["lines"]:
        await client.post(
            f"/api/v1/picklists/{pl['id']}/record",
            json={"picklist_line_id": line["id"], "picked_quantity": line["quantity"]},
        )

    r = (
        await client.post("/api/v1/slotting/analyze", json={"lookback_days": 30})
    ).json()
    assert r["a_count"] >= 1
    assert r["c_count"] >= 2  # slow ones

    dist = (await client.get("/api/v1/slotting/distribution")).json()
    assert dist["a_count"] + dist["b_count"] + dist["c_count"] + dist["unclassified"] == 5
    assert dist["a_count"] >= 1


@pytest.mark.asyncio
async def test_suggest_moves_for_misplaced_a_sku(client):
    wh, bins = await _seed_warehouse(client)
    fast = (
        await client.post(
            "/api/v1/skus",
            json={"code": "FAST-AT-BACK", "name": "F", "velocity_class": "A"},
        )
    ).json()
    # Stock FAST in deep storage (aisle 10) — wrong place for A class.
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": fast["id"], "bin_id": bins["D-A10"]["id"], "quantity_delta": 5},
    )

    r = await client.post(f"/api/v1/slotting/suggest?warehouse_id={wh['id']}")
    assert r.status_code == 201
    moves = r.json()
    assert len(moves) == 1
    move = moves[0]
    assert move["source_bin_id"] == bins["D-A10"]["id"]
    assert move["target_bin_id"] in (bins["F-A1"]["id"], bins["F-A2"]["id"])
    assert move["score"] > 0


@pytest.mark.asyncio
async def test_suggest_moves_for_misplaced_c_sku(client):
    wh, bins = await _seed_warehouse(client, "WH-CSLO")
    slow = (
        await client.post(
            "/api/v1/skus",
            json={"code": "SLOW-AT-FRONT", "name": "S", "velocity_class": "C"},
        )
    ).json()
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": slow["id"], "bin_id": bins["F-A1"]["id"], "quantity_delta": 3},
    )

    r = (await client.post(f"/api/v1/slotting/suggest?warehouse_id={wh['id']}")).json()
    assert len(r) == 1
    assert r[0]["source_bin_id"] == bins["F-A1"]["id"]
    assert r[0]["target_bin_id"] in (bins["D-A9"]["id"], bins["D-A10"]["id"])


@pytest.mark.asyncio
async def test_suggest_skips_well_placed_skus(client):
    wh, bins = await _seed_warehouse(client, "WH-OK")
    fast = (
        await client.post(
            "/api/v1/skus",
            json={"code": "FAST-OK", "name": "F", "velocity_class": "A"},
        )
    ).json()
    # Stock at aisle 1 (front) — already well placed for A.
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": fast["id"], "bin_id": bins["F-A1"]["id"], "quantity_delta": 5},
    )
    r = (await client.post(f"/api/v1/slotting/suggest?warehouse_id={wh['id']}")).json()
    assert r == []


@pytest.mark.asyncio
async def test_apply_move_transfers_inventory(client):
    wh, bins = await _seed_warehouse(client, "WH-APP")
    fast = (
        await client.post(
            "/api/v1/skus",
            json={"code": "FAST-MV", "name": "F", "velocity_class": "A"},
        )
    ).json()
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": fast["id"], "bin_id": bins["D-A10"]["id"], "quantity_delta": 7},
    )
    suggestions = (
        await client.post(f"/api/v1/slotting/suggest?warehouse_id={wh['id']}")
    ).json()
    move = suggestions[0]

    applied = await client.post(f"/api/v1/slotting/moves/{move['id']}/apply")
    assert applied.status_code == 200
    body = applied.json()
    assert body["status"] == "applied"
    assert body["applied_at"] is not None

    # Source bin should be empty (or zero); target bin should hold the stock.
    by_src = (await client.get(f"/api/v1/inventory/by-bin/{bins['D-A10']['id']}")).json()
    src_qty = sum(r["quantity"] for r in by_src if r["sku_id"] == fast["id"])
    assert src_qty == 0
    by_dst = (await client.get(f"/api/v1/inventory/by-bin/{move['target_bin_id']}")).json()
    dst_qty = sum(r["quantity"] for r in by_dst if r["sku_id"] == fast["id"])
    assert dst_qty == 7


@pytest.mark.asyncio
async def test_dismiss_move(client):
    wh, bins = await _seed_warehouse(client, "WH-DS")
    fast = (
        await client.post(
            "/api/v1/skus", json={"code": "F-DS", "name": "F", "velocity_class": "A"}
        )
    ).json()
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": fast["id"], "bin_id": bins["D-A10"]["id"], "quantity_delta": 5},
    )
    move = (
        await client.post(f"/api/v1/slotting/suggest?warehouse_id={wh['id']}")
    ).json()[0]
    r = await client.post(f"/api/v1/slotting/moves/{move['id']}/dismiss")
    assert r.json()["status"] == "dismissed"

    # Inventory untouched.
    src = (await client.get(f"/api/v1/inventory/by-bin/{bins['D-A10']['id']}")).json()
    assert sum(r["quantity"] for r in src if r["sku_id"] == fast["id"]) == 5


@pytest.mark.asyncio
async def test_apply_then_apply_conflicts(client):
    wh, bins = await _seed_warehouse(client, "WH-2A")
    fast = (
        await client.post(
            "/api/v1/skus", json={"code": "F-2A", "name": "F", "velocity_class": "A"}
        )
    ).json()
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": fast["id"], "bin_id": bins["D-A10"]["id"], "quantity_delta": 5},
    )
    move = (
        await client.post(f"/api/v1/slotting/suggest?warehouse_id={wh['id']}")
    ).json()[0]
    await client.post(f"/api/v1/slotting/moves/{move['id']}/apply")
    r = await client.post(f"/api/v1/slotting/moves/{move['id']}/apply")
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_resuggest_clears_prior_suggestions(client):
    wh, bins = await _seed_warehouse(client, "WH-RS")
    fast = (
        await client.post(
            "/api/v1/skus", json={"code": "F-RS", "name": "F", "velocity_class": "A"}
        )
    ).json()
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": fast["id"], "bin_id": bins["D-A10"]["id"], "quantity_delta": 5},
    )
    first = (
        await client.post(f"/api/v1/slotting/suggest?warehouse_id={wh['id']}")
    ).json()
    assert len(first) == 1
    second = (
        await client.post(f"/api/v1/slotting/suggest?warehouse_id={wh['id']}")
    ).json()
    assert len(second) == 1
    # Re-suggestion creates a new row; old suggested rows are deleted.
    all_moves = (
        await client.get(f"/api/v1/slotting/moves?warehouse_id={wh['id']}")
    ).json()
    assert len(all_moves) == 1
    assert all_moves[0]["id"] == second[0]["id"]
