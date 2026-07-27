from fastapi import APIRouter, Depends, Request, status
from psycopg import AsyncConnection

from app.config import settings
from app.db.dependencies import get_connection
from app.features.auth.schemas import LoginRequest, RefreshRequest, RegisterRequest, TokenResponse
from app.features.auth.service import AuthService
from app.middleware.rate_limit import limiter
from app.shared.schemas import APIResponse

router = APIRouter()


@router.post(
    "/register",
    response_model=APIResponse[TokenResponse],
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit(settings.auth_rate_limit)
async def register(
    request: Request,
    body: RegisterRequest,
    conn: AsyncConnection = Depends(get_connection),
) -> APIResponse[TokenResponse]:
    tokens = await AuthService(conn).register(body.email, body.full_name, body.password)
    return APIResponse(success=True, data=tokens)


@router.post("/login", response_model=APIResponse[TokenResponse])
@limiter.limit(settings.auth_rate_limit)
async def login(
    request: Request,
    body: LoginRequest,
    conn: AsyncConnection = Depends(get_connection),
) -> APIResponse[TokenResponse]:
    tokens = await AuthService(conn).login(body.email, body.password)
    return APIResponse(success=True, data=tokens)


@router.post("/refresh", response_model=APIResponse[TokenResponse])
@limiter.limit(settings.auth_rate_limit)
async def refresh(
    request: Request,
    body: RefreshRequest,
    conn: AsyncConnection = Depends(get_connection),
) -> APIResponse[TokenResponse]:
    tokens = await AuthService(conn).refresh(body.refresh_token)
    return APIResponse(success=True, data=tokens)


@router.post("/logout", response_model=APIResponse[None])
async def logout(
    body: RefreshRequest,
    conn: AsyncConnection = Depends(get_connection),
) -> APIResponse[None]:
    await AuthService(conn).logout(body.refresh_token)
    return APIResponse(success=True, data=None)
