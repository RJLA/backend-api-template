from uuid import UUID

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import AsyncConnection

from app.db.dependencies import get_connection
from app.features.auth.service import AuthService
from app.features.users.repository import UserRepository
from app.features.users.schemas import UserRow
from app.shared.exceptions import UnauthorizedError

_bearer = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    conn: AsyncConnection = Depends(get_connection),  # type: ignore[type-arg]
) -> UserRow:
    service = AuthService(conn)
    user_id = await service.decode_access_token(credentials.credentials)

    repo = UserRepository(conn)
    user = await repo.find_by_id(UUID(user_id))
    if not user or not user.is_active:
        raise UnauthorizedError("User not found or inactive")
    return user
