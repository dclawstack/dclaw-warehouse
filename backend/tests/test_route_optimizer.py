from uuid import uuid4

import pytest

from app.services.route_optimizer import BinNode, _coord, optimize_bins


def _node(aisle: int, rack: int, shelf: int = 1) -> BinNode:
    return BinNode(bin_id=uuid4(), aisle=aisle, rack=rack, shelf=shelf)


def test_coord_parses_numbers_and_letters():
    assert _coord("12") == 12
    assert _coord("A-03") == 3
    assert _coord("B") == 2
    assert _coord(None) == 0
    assert _coord("") == 0


def test_optimize_empty_returns_zero():
    r = optimize_bins([])
    assert r.ordered_bin_ids == []
    assert r.total_distance == 0


def test_optimize_single_node():
    n = _node(1, 1)
    r = optimize_bins([n])
    assert r.ordered_bin_ids == [n.bin_id]
    assert r.total_distance == 0


def test_optimize_orders_collinear_path_efficiently():
    # 4 bins in a line on the same aisle: distance should be 6 (1→2→3→4 spans 3 racks @ weight 2).
    a, b, c, d = _node(1, 1), _node(1, 2), _node(1, 3), _node(1, 4)
    # Feed them out of order; optimizer should restore monotonic order.
    r = optimize_bins([c, a, d, b])
    assert r.total_distance == 6
    # Path is either ascending or descending.
    positions = {n.bin_id: i for i, n in enumerate([a, b, c, d])}
    pos_seq = [positions[bid] for bid in r.ordered_bin_ids]
    assert pos_seq == sorted(pos_seq) or pos_seq == sorted(pos_seq, reverse=True)


def test_optimizer_improves_on_random_input():
    # Cluster A around aisle 1 and cluster B around aisle 10; interleaved input
    # should be improved by 2-opt to keep clusters together.
    a1, a2, a3 = _node(1, 1), _node(1, 2), _node(1, 3)
    b1, b2, b3 = _node(10, 1), _node(10, 2), _node(10, 3)
    interleaved = [a1, b1, a2, b2, a3, b3]
    r = optimize_bins(interleaved)
    # Adversarial seed walks ~5 aisle-jumps × 10 weight = 90+, optimized should be ≤ ~110 with refinements.
    assert r.total_distance < r.seed_distance or r.seed_distance == r.total_distance
    # The optimal path keeps each cluster contiguous; verify by counting aisle changes.
    aisles = []
    node_by_id = {n.bin_id: n for n in interleaved}
    for bid in r.ordered_bin_ids:
        aisles.append(node_by_id[bid].aisle)
    # Count flips between aisle 1 and aisle 10 — optimal is 1, worst is 5.
    flips = sum(1 for i in range(1, len(aisles)) if aisles[i] != aisles[i - 1])
    assert flips <= 2


@pytest.mark.asyncio
async def test_picklist_route_endpoint(client):
    wh = (await client.post("/api/v1/warehouses", json={"code": "WH-RT", "name": "RT"})).json()
    zn = (
        await client.post(
            "/api/v1/zones", json={"warehouse_id": wh["id"], "code": "Z", "name": "Z"}
        )
    ).json()
    bins = []
    for code, aisle in [("B1", "1"), ("B2", "2"), ("B3", "3")]:
        b = (
            await client.post(
                "/api/v1/bins",
                json={"zone_id": zn["id"], "code": code, "aisle": aisle, "rack": "1"},
            )
        ).json()
        bins.append(b)
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-RT", "name": "RT"})).json()

    pl = (
        await client.post(
            "/api/v1/picklists",
            json={
                "reference": "PL-RT-1",
                "warehouse_id": wh["id"],
                "lines": [
                    {"sku_id": sku["id"], "bin_id": bins[2]["id"], "quantity": 1},
                    {"sku_id": sku["id"], "bin_id": bins[0]["id"], "quantity": 1},
                    {"sku_id": sku["id"], "bin_id": bins[1]["id"], "quantity": 1},
                ],
            },
        )
    ).json()

    r = await client.get(f"/api/v1/picklists/{pl['id']}/route")
    assert r.status_code == 200
    body = r.json()
    assert len(body["stops"]) == 3
    aisles = [s["aisle"] for s in body["stops"]]
    assert aisles in (["1", "2", "3"], ["3", "2", "1"])


@pytest.mark.asyncio
async def test_optimize_persists_sequence(client):
    wh = (await client.post("/api/v1/warehouses", json={"code": "WH-OPT", "name": "O"})).json()
    zn = (
        await client.post(
            "/api/v1/zones", json={"warehouse_id": wh["id"], "code": "Z", "name": "Z"}
        )
    ).json()
    bins = []
    for code, aisle in [("B1", "1"), ("B2", "5"), ("B3", "2")]:
        b = (
            await client.post(
                "/api/v1/bins",
                json={"zone_id": zn["id"], "code": code, "aisle": aisle},
            )
        ).json()
        bins.append(b)
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-OPT", "name": "O"})).json()

    pl = (
        await client.post(
            "/api/v1/picklists",
            json={
                "reference": "PL-OPT-1",
                "warehouse_id": wh["id"],
                "lines": [
                    {"sku_id": sku["id"], "bin_id": bins[0]["id"], "quantity": 1, "sequence": 0},
                    {"sku_id": sku["id"], "bin_id": bins[1]["id"], "quantity": 1, "sequence": 1},
                    {"sku_id": sku["id"], "bin_id": bins[2]["id"], "quantity": 1, "sequence": 2},
                ],
            },
        )
    ).json()

    opt = await client.post(f"/api/v1/picklists/{pl['id']}/optimize")
    assert opt.status_code == 200
    pl2 = (await client.get(f"/api/v1/picklists/{pl['id']}")).json()
    seqs_by_aisle = {}
    for line in pl2["lines"]:
        bin_info = next(b for b in bins if b["id"] == line["bin_id"])
        seqs_by_aisle[int(bin_info["aisle"])] = line["sequence"]
    # Aisle 1, then 2, then 5 (or reverse) — adjacent aisles should be adjacent sequences.
    ordered_aisles = sorted(seqs_by_aisle, key=seqs_by_aisle.get)
    assert ordered_aisles in ([1, 2, 5], [5, 2, 1])


@pytest.mark.asyncio
async def test_picklist_from_order(client):
    wh = (await client.post("/api/v1/warehouses", json={"code": "WH-FO", "name": "FO"})).json()
    zn = (
        await client.post(
            "/api/v1/zones", json={"warehouse_id": wh["id"], "code": "Z", "name": "Z"}
        )
    ).json()
    b1 = (
        await client.post(
            "/api/v1/bins",
            json={"zone_id": zn["id"], "code": "B1", "aisle": "1"},
        )
    ).json()
    b2 = (
        await client.post(
            "/api/v1/bins",
            json={"zone_id": zn["id"], "code": "B2", "aisle": "2"},
        )
    ).json()
    sku_a = (await client.post("/api/v1/skus", json={"code": "SKU-A", "name": "A"})).json()
    sku_b = (await client.post("/api/v1/skus", json={"code": "SKU-B", "name": "B"})).json()
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku_a["id"], "bin_id": b1["id"], "quantity_delta": 5},
    )
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku_b["id"], "bin_id": b2["id"], "quantity_delta": 5},
    )

    order = (
        await client.post(
            "/api/v1/orders",
            json={
                "order_number": "ORD-FO-1",
                "warehouse_id": wh["id"],
                "customer_name": "C",
                "lines": [
                    {"sku_id": sku_a["id"], "quantity_ordered": 2},
                    {"sku_id": sku_b["id"], "quantity_ordered": 3},
                ],
            },
        )
    ).json()

    r = await client.post(
        f"/api/v1/picking/picklists/from-order/{order['id']}",
        json={"reference": "PL-FO-1"},
    )
    # Path is /api/v1/picklists/from-order/{order_id}
    assert r.status_code == 404

    r = await client.post(
        f"/api/v1/picklists/from-order/{order['id']}",
        json={"reference": "PL-FO-1"},
    )
    assert r.status_code == 201
    body = r.json()
    assert len(body["picklist"]["lines"]) == 2
    assert body["route"]["total_distance"] >= 0
    assert body["unfulfilled"] == []


@pytest.mark.asyncio
async def test_picklist_from_order_partial(client):
    wh = (await client.post("/api/v1/warehouses", json={"code": "WH-PF", "name": "PF"})).json()
    zn = (
        await client.post(
            "/api/v1/zones", json={"warehouse_id": wh["id"], "code": "Z", "name": "Z"}
        )
    ).json()
    bin_ = (
        await client.post("/api/v1/bins", json={"zone_id": zn["id"], "code": "B"})
    ).json()
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-PF", "name": "PF"})).json()
    await client.post(
        "/api/v1/inventory/adjust",
        json={"sku_id": sku["id"], "bin_id": bin_["id"], "quantity_delta": 2},
    )

    order = (
        await client.post(
            "/api/v1/orders",
            json={
                "order_number": "ORD-PF",
                "warehouse_id": wh["id"],
                "customer_name": "C",
                "lines": [{"sku_id": sku["id"], "quantity_ordered": 5}],
            },
        )
    ).json()

    r = await client.post(
        f"/api/v1/picklists/from-order/{order['id']}",
        json={"reference": "PL-PF-1"},
    )
    assert r.status_code == 201
    body = r.json()
    assert len(body["unfulfilled"]) == 1
    assert body["unfulfilled"][0]["missing_quantity"] == 3
