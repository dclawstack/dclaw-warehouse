import pytest

from app.services.returns import suggest_disposition


# ── Unit tests on the disposition tree ─────────────────────────────────────
def test_sealed_always_restocks():
    assert suggest_disposition("new", "no_longer_wanted") == "restock"
    assert suggest_disposition("sealed", "damaged") == "restock"


def test_like_new_branches_by_reason():
    assert suggest_disposition("like_new", "did_not_fit") == "restock"
    assert suggest_disposition("like_new", "damaged") == "dispose"


def test_opened_resaleable_returns_only():
    assert suggest_disposition("opened", "wrong_item") == "restock"
    assert suggest_disposition("opened", "no_longer_wanted") == "dispose"


def test_damaged_routed_to_repair():
    assert suggest_disposition("damaged", "defective") == "repair"


def test_destroyed_always_disposed():
    assert suggest_disposition("destroyed", "damaged") == "dispose"


def test_unknown_condition_falls_back_to_dispose():
    assert suggest_disposition(None, "wrong_item") == "dispose"


# ── Integration ────────────────────────────────────────────────────────────
async def _seed(client, code="WH-RET"):
    wh = (await client.post("/api/v1/warehouses", json={"code": code, "name": "R"})).json()
    zn = (
        await client.post(
            "/api/v1/zones",
            json={"warehouse_id": wh["id"], "code": "STORE", "name": "Storage", "kind": "storage"},
        )
    ).json()
    bin_ = (
        await client.post("/api/v1/bins", json={"zone_id": zn["id"], "code": "RET-B1"})
    ).json()
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-RET", "name": "R"})).json()
    return wh, bin_, sku


@pytest.mark.asyncio
async def test_create_return_and_duplicate_409(client):
    wh, _, sku = await _seed(client, "WH-RC")
    r = await client.post(
        "/api/v1/returns",
        json={
            "reference": "RTN-001",
            "warehouse_id": wh["id"],
            "customer_name": "Bob",
            "lines": [
                {"sku_id": sku["id"], "quantity": 2, "return_reason": "did_not_fit",
                 "condition_reported": "like_new"}
            ],
        },
    )
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "open"
    assert len(body["lines"]) == 1

    dup = await client.post(
        "/api/v1/returns",
        json={
            "reference": "RTN-001",
            "warehouse_id": wh["id"],
            "lines": [{"sku_id": sku["id"], "quantity": 1}],
        },
    )
    assert dup.status_code == 409


@pytest.mark.asyncio
async def test_inspect_uses_suggester_when_disposition_omitted(client):
    wh, _, sku = await _seed(client, "WH-INS")
    ret = (
        await client.post(
            "/api/v1/returns",
            json={
                "reference": "RTN-INS",
                "warehouse_id": wh["id"],
                "lines": [
                    {"sku_id": sku["id"], "quantity": 1, "return_reason": "did_not_fit"}
                ],
            },
        )
    ).json()
    line_id = ret["lines"][0]["id"]
    r = await client.post(
        f"/api/v1/returns/{ret['id']}/inspect",
        json={"lines": [{"line_id": line_id, "condition_assessed": "sealed"}]},
    )
    body = r.json()
    assert body["status"] == "inspecting"
    assert body["lines"][0]["condition_assessed"] == "sealed"
    assert body["lines"][0]["disposition"] == "restock"


@pytest.mark.asyncio
async def test_apply_restock_increments_inventory(client):
    wh, bin_, sku = await _seed(client, "WH-APP-R")
    ret = (
        await client.post(
            "/api/v1/returns",
            json={
                "reference": "RTN-APP-R",
                "warehouse_id": wh["id"],
                "lines": [
                    {"sku_id": sku["id"], "quantity": 5, "return_reason": "wrong_item"}
                ],
            },
        )
    ).json()
    line_id = ret["lines"][0]["id"]
    await client.post(
        f"/api/v1/returns/{ret['id']}/inspect",
        json={
            "lines": [
                {
                    "line_id": line_id,
                    "condition_assessed": "sealed",
                    "restock_bin_id": bin_["id"],
                }
            ]
        },
    )

    applied = await client.post(f"/api/v1/returns/{ret['id']}/apply")
    assert applied.status_code == 200
    body = applied.json()
    assert body["status"] == "applied"
    assert body["restocked_units"] == 5
    assert body["lines_skipped"] == 0

    # Inventory level reflects the restocked 5 units at our bin.
    summary = (await client.get(f"/api/v1/inventory/summary/{sku['id']}")).json()
    assert summary["total_quantity"] == 5


@pytest.mark.asyncio
async def test_apply_dispose_leaves_inventory_alone(client):
    wh, _, sku = await _seed(client, "WH-APP-D")
    ret = (
        await client.post(
            "/api/v1/returns",
            json={
                "reference": "RTN-APP-D",
                "warehouse_id": wh["id"],
                "lines": [
                    {"sku_id": sku["id"], "quantity": 3, "return_reason": "damaged"}
                ],
            },
        )
    ).json()
    line_id = ret["lines"][0]["id"]
    await client.post(
        f"/api/v1/returns/{ret['id']}/inspect",
        json={
            "lines": [
                {
                    "line_id": line_id,
                    "condition_assessed": "destroyed",
                }
            ]
        },
    )
    applied = (await client.post(f"/api/v1/returns/{ret['id']}/apply")).json()
    assert applied["status"] == "applied"
    assert applied["restocked_units"] == 0
    summary = (await client.get(f"/api/v1/inventory/summary/{sku['id']}")).json()
    assert summary["total_quantity"] == 0


@pytest.mark.asyncio
async def test_apply_without_disposition_400(client):
    wh, _, sku = await _seed(client, "WH-NO-INS")
    ret = (
        await client.post(
            "/api/v1/returns",
            json={
                "reference": "RTN-NO-INS",
                "warehouse_id": wh["id"],
                "lines": [{"sku_id": sku["id"], "quantity": 1}],
            },
        )
    ).json()
    r = await client.post(f"/api/v1/returns/{ret['id']}/apply")
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_apply_twice_409(client):
    wh, bin_, sku = await _seed(client, "WH-2X")
    ret = (
        await client.post(
            "/api/v1/returns",
            json={
                "reference": "RTN-2X",
                "warehouse_id": wh["id"],
                "lines": [{"sku_id": sku["id"], "quantity": 1, "return_reason": "wrong_item"}],
            },
        )
    ).json()
    await client.post(
        f"/api/v1/returns/{ret['id']}/inspect",
        json={
            "lines": [
                {
                    "line_id": ret["lines"][0]["id"],
                    "condition_assessed": "sealed",
                    "restock_bin_id": bin_["id"],
                }
            ]
        },
    )
    await client.post(f"/api/v1/returns/{ret['id']}/apply")
    r = await client.post(f"/api/v1/returns/{ret['id']}/apply")
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_apply_falls_back_to_default_restock_bin(client):
    wh, _, sku = await _seed(client, "WH-DEF")
    ret = (
        await client.post(
            "/api/v1/returns",
            json={
                "reference": "RTN-DEF",
                "warehouse_id": wh["id"],
                "lines": [
                    {"sku_id": sku["id"], "quantity": 4, "return_reason": "wrong_item"}
                ],
            },
        )
    ).json()
    # Inspect without specifying restock_bin_id — apply should pick the
    # storage bin we seeded.
    await client.post(
        f"/api/v1/returns/{ret['id']}/inspect",
        json={
            "lines": [
                {"line_id": ret["lines"][0]["id"], "condition_assessed": "sealed"}
            ]
        },
    )
    applied = (await client.post(f"/api/v1/returns/{ret['id']}/apply")).json()
    assert applied["restocked_units"] == 4


@pytest.mark.asyncio
async def test_suggest_disposition_endpoint(client):
    r = await client.post(
        "/api/v1/returns/suggest-disposition",
        json={"condition": "damaged", "reason": "defective"},
    )
    assert r.json()["disposition"] == "repair"


@pytest.mark.asyncio
async def test_stats_after_apply(client):
    wh, bin_, sku = await _seed(client, "WH-ST")
    for ref, qty, reason in (
        ("RTN-ST-1", 5, "wrong_item"),
        ("RTN-ST-2", 2, "damaged"),
        ("RTN-ST-3", 1, "damaged"),
    ):
        r = (
            await client.post(
                "/api/v1/returns",
                json={
                    "reference": ref,
                    "warehouse_id": wh["id"],
                    "lines": [{"sku_id": sku["id"], "quantity": qty, "return_reason": reason}],
                },
            )
        ).json()
        cond = "sealed" if reason == "wrong_item" else "destroyed"
        await client.post(
            f"/api/v1/returns/{r['id']}/inspect",
            json={
                "lines": [
                    {
                        "line_id": r["lines"][0]["id"],
                        "condition_assessed": cond,
                        "restock_bin_id": bin_["id"] if cond == "sealed" else None,
                    }
                ]
            },
        )
        await client.post(f"/api/v1/returns/{r['id']}/apply")

    s = (await client.get(f"/api/v1/returns/stats/summary?warehouse_id={wh['id']}")).json()
    assert s["total_lines"] == 3
    assert s["total_units"] == 8
    assert s["restock_units"] == 5
    assert s["restock_rate"] == 0.625  # 5 / 8
    assert s["by_disposition"]["restock"] == 1
    assert s["by_disposition"]["dispose"] == 2
    reasons = {x["reason"]: x["count"] for x in s["top_reasons"]}
    assert reasons["damaged"] == 2
    assert reasons["wrong_item"] == 1
