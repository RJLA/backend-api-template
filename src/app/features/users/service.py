from uuid import UUID

from psycopg import AsyncConnection

from app.features.users.repository import UserRepository
from app.features.users.schemas import UpdateUserRequest, UserRow
from app.shared.exceptions import ForbiddenError, NotFoundError


class UserService:
    def __init__(self, conn: AsyncConnection) -> None:  # type: ignore[type-arg]
        self._repo = UserRepository(conn)

    async def get_by_id(self, user_id: UUID) -> UserRow:
        user = await self._repo.find_by_id(user_id)
        if not user:
            raise NotFoundError("User", str(user_id))
        return user

    async def list_users(self, page: int, limit: int) -> tuple[list[UserRow], int]:
        offset = (page - 1) * limit
        users = await self._repo.find_all(limit=limit, offset=offset)
        total = await self._repo.count()
        return users, total

    async def update(
        self, user_id: UUID, requester_id: UUID, body: UpdateUserRequest
    ) -> UserRow:
        if user_id != requester_id:
            raise ForbiddenError("You can only update your own profile")
        fields = body.model_dump(exclude_none=True)
        user = await self._repo.update(user_id, **fields)
        if not user:
            raise NotFoundError("User", str(user_id))
        return user
