from fastapi import APIRouter, Depends, status
from psycopg import AsyncConnection

from app.db.dependencies import get_connection
from app.features.auth.schemas import LoginRequest, RefreshRequest, RegisterRequest, TokenResponse
from app.features.auth.service import AuthService
from app.shared.schemas import APIResponse

router = APIRouter()


@router.post(
    "/register",
    response_model=APIResponse[TokenResponse],
    status_code=status.HTTP_201_CREATED,
)
async def register(
    body: RegisterRequest,
    conn: AsyncConnection = Depends(get_connection),  # type: ignore[type-arg]
) -> APIResponse[TokenResponse]:
    tokens = await AuthService(conn).register(body.email, body.full_name, body.password)
    return APIResponse(success=True, data=tokens)


@router.post("/login", response_model=APIResponse[TokenResponse])
async def login(
    body: LoginRequest,
    conn: AsyncConnection = Depends(get_connection),  # type: ignore[type-arg]
) -> APIResponse[TokenResponse]:
    tokens = await AuthService(conn).login(body.email, body.password)
    return APIResponse(success=True, data=tokens)


@router.post("/refresh", response_model=APIResponse[TokenResponse])
async def refresh(
    body: RefreshRequest,
    conn: AsyncConnection = Depends(get_connection),  # type: ignore[type-arg]
) -> APIResponse[TokenResponse]:
    tokens = await AuthService(conn).refresh(body.refresh_token)
    return APIResponse(success=True, data=tokens)
