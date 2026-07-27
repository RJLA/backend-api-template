from uuid import UUID

from fastapi import APIRouter, Depends, Query
from psycopg import AsyncConnection

from app.db.dependencies import get_connection
from app.features.auth.dependencies import get_current_user
from app.features.users.schemas import UpdateUserRequest, UserResponse, UserRow
from app.features.users.service import UserService
from app.shared.schemas import APIResponse, PaginatedAPIResponse

router = APIRouter()


@router.get("/me", response_model=APIResponse[UserResponse])
async def get_me(
    current_user: UserRow = Depends(get_current_user),
) -> APIResponse[UserResponse]:
    return APIResponse(success=True, data=UserResponse.model_validate(current_user.model_dump()))


@router.get("", response_model=PaginatedAPIResponse[UserResponse])
async def list_users(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    conn: AsyncConnection = Depends(get_connection),  # type: ignore[type-arg]
    _: UserRow = Depends(get_current_user),
) -> PaginatedAPIResponse[UserResponse]:
    users, total = await UserService(conn).list_users(page=page, limit=limit)
    return PaginatedAPIResponse(
        success=True,
        data=[UserResponse.model_validate(u.model_dump()) for u in users],
        total=total,
        page=page,
        limit=limit,
    )


@router.get("/{user_id}", response_model=APIResponse[UserResponse])
async def get_user(
    user_id: UUID,
    conn: AsyncConnection = Depends(get_connection),  # type: ignore[type-arg]
    _: UserRow = Depends(get_current_user),
) -> APIResponse[UserResponse]:
    user = await UserService(conn).get_by_id(user_id)
    return APIResponse(success=True, data=UserResponse.model_validate(user.model_dump()))


@router.patch("/{user_id}", response_model=APIResponse[UserResponse])
async def update_user(
    user_id: UUID,
    body: UpdateUserRequest,
    conn: AsyncConnection = Depends(get_connection),  # type: ignore[type-arg]
    current_user: UserRow = Depends(get_current_user),
) -> APIResponse[UserResponse]:
    user = await UserService(conn).update(user_id, current_user.id, body)
    return APIResponse(success=True, data=UserResponse.model_validate(user.model_dump()))
