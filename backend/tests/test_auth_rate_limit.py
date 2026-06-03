import pytest

from app.core.config import settings
from app.core.rate_limit import LoginRateLimiter


async def _register(client, email: str, password: str) -> None:
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "name": "RL"},
    )
    assert r.status_code == 201


@pytest.mark.asyncio
async def test_login_throttles_after_repeated_failures(real_auth_client):
    await _register(real_auth_client, "lockme@example.com", "rightpw!")

    # Burn through the per-client failed-attempt budget.
    for _ in range(settings.login_rate_limit_attempts):
        r = await real_auth_client.post(
            "/api/v1/auth/login",
            json={"email": "lockme@example.com", "password": "WRONG"},
        )
        assert r.status_code == 401

    # The next attempt is throttled — even with the *correct* password.
    blocked = await real_auth_client.post(
        "/api/v1/auth/login",
        json={"email": "lockme@example.com", "password": "rightpw!"},
    )
    assert blocked.status_code == 429
    assert "retry-after" in {k.lower() for k in blocked.headers}


@pytest.mark.asyncio
async def test_successful_login_resets_failure_counter(real_auth_client):
    await _register(real_auth_client, "reset@example.com", "rightpw!")

    # Fail just under the threshold, then succeed (which clears the counter).
    for _ in range(settings.login_rate_limit_attempts - 1):
        r = await real_auth_client.post(
            "/api/v1/auth/login",
            json={"email": "reset@example.com", "password": "WRONG"},
        )
        assert r.status_code == 401

    ok = await real_auth_client.post(
        "/api/v1/auth/login",
        json={"email": "reset@example.com", "password": "rightpw!"},
    )
    assert ok.status_code == 200

    # Budget was reset, so a fresh failure is still 401 (not 429).
    again = await real_auth_client.post(
        "/api/v1/auth/login",
        json={"email": "reset@example.com", "password": "WRONG"},
    )
    assert again.status_code == 401


@pytest.mark.asyncio
async def test_throttle_is_per_client_ip(real_auth_client):
    await _register(real_auth_client, "shared@example.com", "rightpw!")
    attacker = {"X-Forwarded-For": "10.0.0.1"}
    bystander = {"X-Forwarded-For": "10.0.0.2"}

    for _ in range(settings.login_rate_limit_attempts):
        r = await real_auth_client.post(
            "/api/v1/auth/login",
            json={"email": "shared@example.com", "password": "WRONG"},
            headers=attacker,
        )
        assert r.status_code == 401

    blocked = await real_auth_client.post(
        "/api/v1/auth/login",
        json={"email": "shared@example.com", "password": "WRONG"},
        headers=attacker,
    )
    assert blocked.status_code == 429

    # A different client IP is unaffected and can still log in.
    other = await real_auth_client.post(
        "/api/v1/auth/login",
        json={"email": "shared@example.com", "password": "rightpw!"},
        headers=bystander,
    )
    assert other.status_code == 200


def test_limiter_window_expiry_with_fake_clock():
    now = {"t": 0.0}
    limiter = LoginRateLimiter(max_attempts=3, window_seconds=10, clock=lambda: now["t"])

    for _ in range(3):
        limiter.register_failure("1.2.3.4")
    assert limiter.is_blocked("1.2.3.4")

    # Once the window passes, the old failures age out and the client is freed.
    now["t"] = 10.1
    assert not limiter.is_blocked("1.2.3.4")
