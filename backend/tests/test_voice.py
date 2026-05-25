import pytest

from app.services.voice import (
    build_instruction,
    check_digit_for,
    parse_reply,
    verify_reply,
)


# ── unit tests on the parser ──────────────────────────────────────────────
def test_check_digit_extraction():
    assert check_digit_for("A-12-04-37") == "37"
    assert check_digit_for("BIN-005") == "05"
    assert check_digit_for("X") is None
    assert check_digit_for(None) is None


def test_parse_english_confirm():
    p = parse_reply("picked 5 confirm 37", "en")
    assert p.command == "confirm"
    assert p.quantity == 5
    assert p.check_digit == "37"


def test_parse_english_short():
    p = parse_reply("short on this one", "en")
    assert p.command == "short"


def test_parse_spanish_confirm():
    p = parse_reply("listo tres confirmar 04", "es")
    assert p.command == "confirm"
    assert p.quantity == 3
    assert p.check_digit == "04"


def test_parse_french_skip():
    p = parse_reply("passer au suivant", "fr")
    assert p.command == "skip"


def test_parse_german_repeat():
    p = parse_reply("bitte wiederholen", "de")
    assert p.command == "repeat"


def test_parse_quantity_only_treated_as_confirm():
    p = parse_reply("5", "en")
    assert p.command == "confirm"
    assert p.quantity == 5


def test_verify_accepts_correct_confirm():
    p = parse_reply("picked 3 confirm 42", "en")
    ok, reason = verify_reply(p, expected_quantity=3, expected_check_digit="42")
    assert ok is True
    assert reason is None


def test_verify_rejects_wrong_quantity():
    p = parse_reply("picked 4 confirm 42", "en")
    ok, reason = verify_reply(p, expected_quantity=3, expected_check_digit="42")
    assert ok is False
    assert "quantity_mismatch" in reason


def test_verify_rejects_wrong_check_digit():
    p = parse_reply("picked 3 confirm 99", "en")
    ok, reason = verify_reply(p, expected_quantity=3, expected_check_digit="42")
    assert ok is False
    assert "check_digit_mismatch" in reason


def test_build_instruction_in_each_language():
    for lang, contains in (
        ("en", "aisle"),
        ("es", "pasillo"),
        ("fr", "allée"),
        ("de", "Gang"),
    ):
        text, check = build_instruction(
            language=lang,
            aisle="3",
            bin_code="A-3-12",
            sku_code="SKU-1",
            quantity=2,
        )
        assert contains in text
        assert check == "12"


# ── integration ───────────────────────────────────────────────────────────
async def _seed(client):
    wh = (await client.post("/api/v1/warehouses", json={"code": "WH-V", "name": "V"})).json()
    zone = (
        await client.post(
            "/api/v1/zones", json={"warehouse_id": wh["id"], "code": "Z", "name": "Z"}
        )
    ).json()
    bins = []
    for code, aisle in (("BIN-001", "1"), ("BIN-002", "2")):
        b = (
            await client.post(
                "/api/v1/bins",
                json={"zone_id": zone["id"], "code": code, "aisle": aisle},
            )
        ).json()
        bins.append(b)
    sku = (await client.post("/api/v1/skus", json={"code": "SKU-V", "name": "V"})).json()
    pl = (
        await client.post(
            "/api/v1/picklists",
            json={
                "reference": "PL-V-1",
                "warehouse_id": wh["id"],
                "lines": [
                    {"sku_id": sku["id"], "bin_id": bins[0]["id"], "quantity": 2, "sequence": 0},
                    {"sku_id": sku["id"], "bin_id": bins[1]["id"], "quantity": 3, "sequence": 1},
                ],
            },
        )
    ).json()
    return wh, pl, bins, sku


@pytest.mark.asyncio
async def test_full_session_happy_path(client):
    _, pl, bins, _ = await _seed(client)

    sess = (
        await client.post(
            "/api/v1/voice/sessions",
            json={"worker_code": "W-V", "picklist_id": pl["id"], "language": "en"},
        )
    ).json()
    assert sess["status"] == "active"

    nxt = (await client.get(f"/api/v1/voice/sessions/{sess['id']}/next")).json()
    assert nxt["expected_quantity"] == 2
    # BIN-001 → last 2 digits "01"
    assert nxt["expected_check_digit"] == "01"
    assert "BIN-001" in nxt["instruction_text"]

    r1 = await client.post(
        f"/api/v1/voice/sessions/{sess['id']}/respond",
        json={"picker_said": "two confirm 01"},
    )
    body = r1.json()
    assert body["turn"]["accepted"] is True
    assert body["turn"]["parsed_quantity"] == 2
    assert body["next"] is not None
    assert body["next"]["expected_check_digit"] == "02"  # BIN-002

    r2 = await client.post(
        f"/api/v1/voice/sessions/{sess['id']}/respond",
        json={"picker_said": "three confirm 02"},
    )
    body2 = r2.json()
    assert body2["turn"]["accepted"] is True
    assert body2["next"] is None

    sess_now = (await client.get(f"/api/v1/voice/sessions/{sess['id']}")).json()
    assert sess_now["status"] == "complete"
    assert sess_now["ended_at"] is not None

    pl_now = (await client.get(f"/api/v1/picklists/{pl['id']}")).json()
    assert pl_now["status"] == "complete"


@pytest.mark.asyncio
async def test_session_rejects_wrong_check_digit(client):
    _, pl, _, _ = await _seed(client)
    sess = (
        await client.post(
            "/api/v1/voice/sessions",
            json={"worker_code": "W-X", "picklist_id": pl["id"]},
        )
    ).json()
    r = await client.post(
        f"/api/v1/voice/sessions/{sess['id']}/respond",
        json={"picker_said": "two confirm 99"},
    )
    body = r.json()
    assert body["turn"]["accepted"] is False
    assert "check_digit_mismatch" in body["turn"]["rejection_reason"]
    # session does NOT advance.
    sess_now = (await client.get(f"/api/v1/voice/sessions/{sess['id']}")).json()
    assert sess_now["current_line_index"] == 0


@pytest.mark.asyncio
async def test_session_handles_short_command(client):
    _, pl, _, _ = await _seed(client)
    sess = (
        await client.post(
            "/api/v1/voice/sessions",
            json={"worker_code": "W-S", "picklist_id": pl["id"]},
        )
    ).json()
    r = await client.post(
        f"/api/v1/voice/sessions/{sess['id']}/respond",
        json={"picker_said": "short empty bin"},
    )
    body = r.json()
    assert body["turn"]["accepted"] is True
    assert body["turn"]["parsed_command"] == "short"
    # short advances past the line.
    sess_now = (await client.get(f"/api/v1/voice/sessions/{sess['id']}")).json()
    assert sess_now["current_line_index"] == 1


@pytest.mark.asyncio
async def test_session_spanish_language(client):
    _, pl, _, _ = await _seed(client)
    sess = (
        await client.post(
            "/api/v1/voice/sessions",
            json={"worker_code": "W-ES", "picklist_id": pl["id"], "language": "es"},
        )
    ).json()
    nxt = (await client.get(f"/api/v1/voice/sessions/{sess['id']}/next")).json()
    assert "pasillo" in nxt["instruction_text"]

    r = await client.post(
        f"/api/v1/voice/sessions/{sess['id']}/respond",
        json={"picker_said": "listo dos confirmar 01"},
    )
    assert r.json()["turn"]["accepted"] is True


@pytest.mark.asyncio
async def test_end_session(client):
    _, pl, _, _ = await _seed(client)
    sess = (
        await client.post(
            "/api/v1/voice/sessions",
            json={"worker_code": "W-E", "picklist_id": pl["id"]},
        )
    ).json()
    end = await client.post(f"/api/v1/voice/sessions/{sess['id']}/end")
    assert end.json()["status"] == "abandoned"
    assert end.json()["ended_at"] is not None

    nxt = await client.get(f"/api/v1/voice/sessions/{sess['id']}/next")
    assert nxt.status_code == 409
