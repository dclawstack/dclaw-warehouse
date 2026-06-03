from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limit import client_key, login_rate_limiter
from app.models.user import User
from app.schemas.auth import TokenResponse, UserLogin, UserRead, UserRegister
from app.services.auth import (
    authenticate_user,
    create_access_token,
    get_current_user,
    hash_password,
)

router = APIRouter()


@router.post(
    "/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED
)
async def register(payload: UserRegister, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        name=payload.name,
        role=payload.role,
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    await db.refresh(user)
    return TokenResponse(
        access_token=create_access_token(user),
        user=UserRead.model_validate(user, from_attributes=True),
    )


@router.post("/auth/login", response_model=TokenResponse)
async def login(
    payload: UserLogin, request: Request, db: AsyncSession = Depends(get_db)
) -> TokenResponse:
    key = client_key(request)
    retry_after = login_rate_limiter.retry_after(key)
    if retry_after is not None:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many failed login attempts. Try again later.",
            headers={"Retry-After": str(int(retry_after) + 1)},
        )
    user = await authenticate_user(db, payload.email.lower(), payload.password)
    if user is None:
        login_rate_limiter.register_failure(key)
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    login_rate_limiter.reset(key)
    return TokenResponse(
        access_token=create_access_token(user),
        user=UserRead.model_validate(user, from_attributes=True),
    )


@router.get("/auth/me", response_model=UserRead)
async def me(current: User = Depends(get_current_user)) -> User:
    return current
