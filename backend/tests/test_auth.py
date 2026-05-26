import pytest

from app.core.config import settings


@pytest.mark.asyncio
async def test_register_returns_token_and_user(real_auth_client):
    r = await real_auth_client.post(
        "/api/v1/auth/register",
        json={"email": "Alice@Example.com", "password": "passw0rd!", "name": "Alice"},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    # Email is normalised lowercase.
    assert body["user"]["email"] == "alice@example.com"
    assert body["user"]["role"] == "viewer"


@pytest.mark.asyncio
async def test_register_duplicate_email_conflicts(real_auth_client):
    payload = {"email": "dup@example.com", "password": "passw0rd!", "name": "Dup"}
    first = await real_auth_client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201
    second = await real_auth_client.post("/api/v1/auth/register", json=payload)
    assert second.status_code == 409


@pytest.mark.asyncio
async def test_login_with_correct_credentials(real_auth_client):
    await real_auth_client.post(
        "/api/v1/auth/register",
        json={"email": "bob@example.com", "password": "rightpw!", "name": "Bob"},
    )
    r = await real_auth_client.post(
        "/api/v1/auth/login",
        json={"email": "bob@example.com", "password": "rightpw!"},
    )
    assert r.status_code == 200
    assert r.json()["access_token"]


@pytest.mark.asyncio
async def test_login_wrong_password(real_auth_client):
    await real_auth_client.post(
        "/api/v1/auth/register",
        json={"email": "carol@example.com", "password": "rightpw!", "name": "Carol"},
    )
    r = await real_auth_client.post(
        "/api/v1/auth/login",
        json={"email": "carol@example.com", "password": "WRONG"},
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_login_unknown_email(real_auth_client):
    r = await real_auth_client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "whatever"},
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_me_requires_bearer(real_auth_client):
    no_token = await real_auth_client.get("/api/v1/auth/me")
    assert no_token.status_code == 401

    reg = (
        await real_auth_client.post(
            "/api/v1/auth/register",
            json={"email": "me@example.com", "password": "passw0rd!", "name": "Me"},
        )
    ).json()
    r = await real_auth_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {reg['access_token']}"},
    )
    assert r.status_code == 200
    assert r.json()["email"] == "me@example.com"


@pytest.mark.asyncio
async def test_invalid_token_rejected(real_auth_client):
    r = await real_auth_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not.a.real.jwt"},
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_protected_endpoint_blocks_anon(real_auth_client):
    r = await real_auth_client.get("/api/v1/warehouses")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_protected_endpoint_with_token_works(real_auth_client):
    reg = (
        await real_auth_client.post(
            "/api/v1/auth/register",
            json={"email": "dan@example.com", "password": "passw0rd!", "name": "Dan"},
        )
    ).json()
    h = {"Authorization": f"Bearer {reg['access_token']}"}
    create = await real_auth_client.post(
        "/api/v1/warehouses", json={"code": "AUTH-WH-1", "name": "OK"}, headers=h
    )
    assert create.status_code == 201
    listed = await real_auth_client.get("/api/v1/warehouses", headers=h)
    assert listed.status_code == 200
    assert any(w["code"] == "AUTH-WH-1" for w in listed.json())


@pytest.mark.asyncio
async def test_public_endpoints_stay_public(real_auth_client):
    assert (await real_auth_client.get("/health/")).status_code == 200
    assert (await real_auth_client.get("/api/v1/demo/status")).status_code == 200


@pytest.mark.asyncio
async def test_demo_seed_creates_user_and_returns_credentials(client, monkeypatch):
    monkeypatch.setattr(settings, "enable_demo_mode", True)
    r = await client.post("/api/v1/demo/seed")
    assert r.status_code == 200
    body = r.json()
    assert body["credentials"]["email"] == settings.demo_user_email
    assert body["credentials"]["password"] == settings.demo_user_password
    # Verify the user can log in with those credentials.
    login = await client.post(
        "/api/v1/auth/login",
        json={
            "email": settings.demo_user_email,
            "password": settings.demo_user_password,
        },
    )
    assert login.status_code == 200
    assert login.json()["user"]["email"] == settings.demo_user_email
