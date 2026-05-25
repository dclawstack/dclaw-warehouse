import pytest

from app.services.packaging import billable_weight_g, dim_weight_g


def test_dim_weight_metric_divisor_5000():
    # 30 × 20 × 20 = 12 000 cm³. /5000 cm³/kg = 2.4 kg = 2400 g.
    assert dim_weight_g(30, 20, 20, 5000) == 2400
    # 50 × 40 × 30 = 60 000 cm³ = 12 kg = 12 000 g.
    assert dim_weight_g(50, 40, 30, 5000) == 12000


def test_dim_weight_rounds_up():
    # 11 × 11 × 11 = 1331 cm³ → /5000 = 0.2662 kg → 266.2 g → ceil 267.
    assert dim_weight_g(11, 11, 11, 5000) == 267


def test_dim_weight_invalid_divisor():
    with pytest.raises(ValueError):
        dim_weight_g(10, 10, 10, 0)


def test_billable_picks_max():
    assert billable_weight_g(actual_weight_g=8000, dim_g=12000) == 12000
    assert billable_weight_g(actual_weight_g=15000, dim_g=12000) == 15000


async def _wh(client, code="WH-PK"):
    return (await client.post("/api/v1/warehouses", json={"code": code, "name": "P"})).json()


@pytest.mark.asyncio
async def test_carton_crud(client):
    r = await client.post(
        "/api/v1/carton-types",
        json={
            "code": "C-SMALL",
            "name": "Small",
            "length_cm": 20,
            "width_cm": 15,
            "height_cm": 10,
            "max_weight_g": 5000,
            "cost_cents": 75,
        },
    )
    assert r.status_code == 201
    dup = await client.post(
        "/api/v1/carton-types",
        json={
            "code": "C-SMALL",
            "name": "X",
            "length_cm": 1,
            "width_cm": 1,
            "height_cm": 1,
            "max_weight_g": 1,
        },
    )
    assert dup.status_code == 409


@pytest.mark.asyncio
async def test_measure_records_dim_and_billable(client):
    wh = await _wh(client, "WH-MS")
    r = await client.post(
        "/api/v1/packaging/measure",
        json={
            "warehouse_id": wh["id"],
            "length_cm": 50,
            "width_cm": 40,
            "height_cm": 30,
            "actual_weight_g": 8000,
            "divisor": 5000,
        },
    )
    assert r.status_code == 201
    body = r.json()
    assert body["dim_weight_g"] == 12000
    assert body["billable_weight_g"] == 12000  # dim wins
    assert body["divisor"] == 5000

    r2 = await client.post(
        "/api/v1/packaging/measure",
        json={
            "warehouse_id": wh["id"],
            "length_cm": 50,
            "width_cm": 40,
            "height_cm": 30,
            "actual_weight_g": 15000,
            "divisor": 5000,
        },
    )
    assert r2.json()["billable_weight_g"] == 15000  # actual wins


@pytest.mark.asyncio
async def test_suggest_carton_picks_smallest_fit(client):
    wh = await _wh(client, "WH-SG")
    sku = (
        await client.post(
            "/api/v1/skus",
            json={
                "code": "SKU-SG",
                "name": "S",
                "length_cm": 10,
                "width_cm": 8,
                "height_cm": 5,
                "weight_g": 200,
            },
        )
    ).json()
    order = (
        await client.post(
            "/api/v1/orders",
            json={
                "order_number": "ORD-SG",
                "warehouse_id": wh["id"],
                "customer_name": "C",
                "lines": [{"sku_id": sku["id"], "quantity_ordered": 2}],
            },
        )
    ).json()
    # Order = 2 × 400 cm³ = 800 cm³, 400 g
    small = (
        await client.post(
            "/api/v1/carton-types",
            json={
                "code": "C-S",
                "name": "S",
                "length_cm": 12,
                "width_cm": 10,
                "height_cm": 8,
                "max_weight_g": 2000,
            },
        )
    ).json()
    medium = (
        await client.post(
            "/api/v1/carton-types",
            json={
                "code": "C-M",
                "name": "M",
                "length_cm": 25,
                "width_cm": 20,
                "height_cm": 15,
                "max_weight_g": 5000,
            },
        )
    ).json()
    too_small = (
        await client.post(
            "/api/v1/carton-types",
            json={
                "code": "C-TINY",
                "name": "T",
                "length_cm": 5,
                "width_cm": 5,
                "height_cm": 5,
                "max_weight_g": 100,
            },
        )
    ).json()
    weight_capped = (
        await client.post(
            "/api/v1/carton-types",
            json={
                "code": "C-LIGHT",
                "name": "L",
                "length_cm": 30,
                "width_cm": 30,
                "height_cm": 30,
                "max_weight_g": 100,  # too light
            },
        )
    ).json()

    r = await client.post(f"/api/v1/packaging/suggest-carton?order_id={order['id']}")
    assert r.status_code == 200
    body = r.json()
    assert body["requirements"]["total_volume_cm3"] == 800
    assert body["requirements"]["total_weight_g"] == 400

    codes = [s["code"] for s in body["suggestions"]]
    assert "C-S" in codes
    assert "C-M" in codes
    assert "C-TINY" not in codes
    assert "C-LIGHT" not in codes
    # Small carton has smaller dim weight → ranked first.
    assert body["suggestions"][0]["code"] == "C-S"


@pytest.mark.asyncio
async def test_suggest_unsized_sku_listed(client):
    wh = await _wh(client, "WH-UN")
    sku = (
        await client.post("/api/v1/skus", json={"code": "SKU-UN", "name": "U"})
    ).json()
    order = (
        await client.post(
            "/api/v1/orders",
            json={
                "order_number": "ORD-UN",
                "warehouse_id": wh["id"],
                "customer_name": "C",
                "lines": [{"sku_id": sku["id"], "quantity_ordered": 1}],
            },
        )
    ).json()
    r = await client.post(f"/api/v1/packaging/suggest-carton?order_id={order['id']}")
    body = r.json()
    assert "SKU-UN" in body["requirements"]["unsized_skus"]
    assert body["requirements"]["total_volume_cm3"] == 0


@pytest.mark.asyncio
async def test_measurement_list_filters(client):
    wh = await _wh(client, "WH-LF")
    sku = (
        await client.post(
            "/api/v1/skus",
            json={
                "code": "SKU-LF",
                "name": "L",
                "length_cm": 5,
                "width_cm": 5,
                "height_cm": 5,
                "weight_g": 100,
            },
        )
    ).json()
    order = (
        await client.post(
            "/api/v1/orders",
            json={
                "order_number": "ORD-LF",
                "warehouse_id": wh["id"],
                "customer_name": "C",
                "lines": [{"sku_id": sku["id"], "quantity_ordered": 1}],
            },
        )
    ).json()
    await client.post(
        "/api/v1/packaging/measure",
        json={
            "warehouse_id": wh["id"],
            "order_id": order["id"],
            "length_cm": 20,
            "width_cm": 15,
            "height_cm": 10,
            "actual_weight_g": 500,
        },
    )
    r = (await client.get(f"/api/v1/packaging/measurements?order_id={order['id']}")).json()
    assert len(r) == 1
