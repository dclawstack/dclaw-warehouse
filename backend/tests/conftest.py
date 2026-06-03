import os
from uuid import uuid4

import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.pool import NullPool

from app.api.main import app
from app.core.database import get_db
from app.core.rate_limit import login_rate_limiter
from app.models.base import Base
from app.models.user import User
from app.services.auth import get_current_user

TEST_DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/dclaw_app_test",
)

test_engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)


async def override_get_db():
    async with AsyncSession(test_engine, expire_on_commit=False) as session:
        try:
            yield session
        finally:
            await session.close()


def _fake_authenticated_user() -> User:
    """Bypass JWT validation for the default test client — the auth path
    itself is exercised by tests/test_auth.py which deletes this override."""
    return User(
        id=uuid4(),
        email="test@example.com",
        password_hash="not-used",
        name="Test User",
        role="admin",
        is_active=True,
    )


app.dependency_overrides[get_db] = override_get_db
app.dependency_overrides[get_current_user] = _fake_authenticated_user


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    # Login limiter is process-global state; reset it so failures from one
    # test don't bleed into the next.
    login_rate_limiter.clear()
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def real_auth_client():
    """Client with the auth bypass removed — exercises the real JWT path."""
    app.dependency_overrides.pop(get_current_user, None)
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as ac:
            yield ac
    finally:
        app.dependency_overrides[get_current_user] = _fake_authenticated_user
