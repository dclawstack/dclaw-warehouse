import pytest


async def _seed(client, code="WH-DASH"):
    wh = (await client.post("/api/v1/warehouses", json={"code": code, "name": "D"})).json()
    storage = (
        await client.post(
            "/api/v1/zones",
            json={"warehouse_id": wh["id"], "code": "STORE", "name": "Storage", "kind": "storage"},
        )
    ).json()
    bins = {}
    for code, cap in (("B1", 100), ("B2", 50)):
        b = (
            await client.post(
                "/api/v1/bins",
                json={"zone_id": storage["id"], "code": code, "capacity_units": cap},
            )
        ).json()
        bins[code] = b
    return wh, storage, bins


@pytest.mark.asyncio
async def test_dashboard_empty(client):
    r = await client.get("/api/v1/inventory/dashboard")
    assert r.status_code == 200
    body = r.json()
    assert body["warehouse_count"] == 0
    assert body["inbound"]["open_asns"] == 0
    assert body["outbound"]["open_orders"] == 0
    assert body["inventory"]["total_skus"] == 0
    assert body["zones"] == []


@pytest.mark.asyncio
async def test_dashboard_reflects_seeded_state(client):
    wh, zone, bins = await _seed(client)
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-D1", "name": "D1"})).json()
    sku2 = (
        await client.post("/api/v1/skus", json={"code": "SKU-LOW", "name": "Low"})
    ).json()

    # Stock SKU-D1 well, SKU-LOW low.
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku["id"], "bin_id": bins["B1"]["id"], "quantity_delta": 50},
    )
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku2["id"], "bin_id": bins["B2"]["id"], "quantity_delta": 2},
    )

    # Open order needing 5 of SKU-D1.
    await client.post(
        "/api/v1/orders",
        json={
            "order_number": "ORD-D-1",
            "warehouse_id": wh["id"],
            "customer_name": "C",
            "lines": [{"sku_id": sku["id"], "quantity_ordered": 5}],
        },
    )

    # ASN for SKU-D1.
    await client.post(
        "/api/v1/asns",
        json={
            "reference": "ASN-D-1",
            "supplier_name": "S",
            "warehouse_id": wh["id"],
            "lines": [{"sku_id": sku["id"], "expected_quantity": 10}],
        },
    )

    r = (await client.get("/api/v1/inventory/dashboard")).json()
    assert r["warehouse_count"] == 1
    assert r["inbound"]["open_asns"] == 1
    assert r["inbound"]["open_asn_units"] == 10
    assert r["outbound"]["open_orders"] == 1
    assert r["outbound"]["open_order_units"] == 5
    assert r["inventory"]["total_units_on_hand"] == 52
    assert r["inventory"]["skus_in_stock"] == 2
    assert r["inventory"]["low_stock_skus"] >= 1
    low_codes = {x["code"] for x in r["inventory"]["low_stock_examples"]}
    assert "SKU-LOW" in low_codes

    zones = r["zones"]
    assert len(zones) == 1
    z = zones[0]
    assert z["bin_count"] == 2
    assert z["total_capacity"] == 150
    assert z["total_load"] == 52
    # 52 / 150 = 0.347
    assert 0.34 < z["fill_ratio"] < 0.35


@pytest.mark.asyncio
async def test_dashboard_warehouse_filter(client):
    wh_a, _, bins_a = await _seed(client, code="WH-A")
    wh_b, _, bins_b = await _seed(client, code="WH-B")
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-AB", "name": "AB"})).json()
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku["id"], "bin_id": bins_a["B1"]["id"], "quantity_delta": 7},
    )
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku["id"], "bin_id": bins_b["B1"]["id"], "quantity_delta": 30},
    )

    a = (await client.get(f"/api/v1/inventory/dashboard?warehouse_id={wh_a['id']}")).json()
    b = (await client.get(f"/api/v1/inventory/dashboard?warehouse_id={wh_b['id']}")).json()
    assert a["inventory"]["total_units_on_hand"] == 7
    assert b["inventory"]["total_units_on_hand"] == 30


@pytest.mark.asyncio
async def test_inventory_by_bin_and_zone(client):
    wh, zone, bins = await _seed(client, code="WH-BB")
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-BB", "name": "B"})).json()
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku["id"], "bin_id": bins["B1"]["id"], "quantity_delta": 4},
    )

    by_bin = (await client.get(f"/api/v1/inventory/by-bin/{bins['B1']['id']}")).json()
    assert by_bin == [{"sku_id": sku["id"], "lot_id": None, "quantity": 4}]

    by_zone = (await client.get(f"/api/v1/inventory/by-zone/{zone['id']}")).json()
    assert len(by_zone) == 2
    top = next(r for r in by_zone if r["bin_code"] == "B1")
    assert top["total_quantity"] == 4
    assert top["sku_count"] == 1


@pytest.mark.asyncio
async def test_cycle_count_records_variance(client):
    wh, _, bins = await _seed(client, code="WH-CC")
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-CC", "name": "C"})).json()
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku["id"], "bin_id": bins["B1"]["id"], "quantity_delta": 10},
    )

    cc = (
        await client.post(
            "/api/v1/cycle-counts",
            json={
                "warehouse_id": wh["id"],
                "bin_id": bins["B1"]["id"],
                "sku_id": sku["id"],
                "counted_quantity": 7,
                "counted_by": "alice",
            },
        )
    ).json()
    assert cc["expected_quantity"] == 10
    assert cc["counted_quantity"] == 7
    assert cc["variance"] == -3
    assert cc["status"] == "recorded"


@pytest.mark.asyncio
async def test_cycle_count_apply_updates_inventory(client):
    wh, _, bins = await _seed(client, code="WH-AP")
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-AP", "name": "AP"})).json()
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku["id"], "bin_id": bins["B1"]["id"], "quantity_delta": 10},
    )
    cc = (
        await client.post(
            "/api/v1/cycle-counts",
            json={
                "warehouse_id": wh["id"],
                "bin_id": bins["B1"]["id"],
                "sku_id": sku["id"],
                "counted_quantity": 7,
            },
        )
    ).json()

    applied = await client.post(f"/api/v1/cycle-counts/{cc['id']}/apply")
    assert applied.status_code == 200
    assert applied.json()["status"] == "applied"

    summary = (await client.get(f"/api/v1/inventory/summary/{sku['id']}")).json()
    assert summary["total_quantity"] == 7


@pytest.mark.asyncio
async def test_cycle_count_double_apply_conflicts(client):
    wh, _, bins = await _seed(client, code="WH-2A")
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-2A", "name": "2"})).json()
    cc = (
        await client.post(
            "/api/v1/cycle-counts",
            json={
                "warehouse_id": wh["id"],
                "bin_id": bins["B1"]["id"],
                "sku_id": sku["id"],
                "counted_quantity": 3,
            },
        )
    ).json()
    await client.post(f"/api/v1/cycle-counts/{cc['id']}/apply")
    r = await client.post(f"/api/v1/cycle-counts/{cc['id']}/apply")
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_cycle_count_dismiss(client):
    wh, _, bins = await _seed(client, code="WH-DM")
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-DM", "name": "D"})).json()
    cc = (
        await client.post(
            "/api/v1/cycle-counts",
            json={
                "warehouse_id": wh["id"],
                "bin_id": bins["B1"]["id"],
                "sku_id": sku["id"],
                "counted_quantity": 5,
            },
        )
    ).json()
    r = await client.post(f"/api/v1/cycle-counts/{cc['id']}/dismiss")
    assert r.json()["status"] == "dismissed"
