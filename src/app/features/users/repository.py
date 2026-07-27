from uuid import UUID

from psycopg import AsyncConnection, errors

from app.features.users.schemas import UserRow
from app.shared.exceptions import ConflictError


class UserRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def find_by_email(self, email: str) -> UserRow | None:
        result = await self._conn.execute(
            "SELECT * FROM users WHERE email = %s AND is_active = true",
            (email,),
        )
        row = await result.fetchone()
        return UserRow.model_validate(dict(row)) if row else None

    async def find_by_id(self, user_id: UUID) -> UserRow | None:
        result = await self._conn.execute(
            "SELECT * FROM users WHERE id = %s",
            (user_id,),
        )
        row = await result.fetchone()
        return UserRow.model_validate(dict(row)) if row else None

    async def create(self, email: str, full_name: str, hashed_password: str) -> UserRow:
        # Guards against a race between the service's find_by_email check and this insert.
        try:
            result = await self._conn.execute(
                """
                INSERT INTO users (email, full_name, hashed_password)
                VALUES (%s, %s, %s)
                RETURNING *
                """,
                (email, full_name, hashed_password),
            )
        except errors.UniqueViolation as exc:
            raise ConflictError(f"An account with email '{email}' already exists") from exc
        row = await result.fetchone()
        assert row is not None  # INSERT ... RETURNING always yields a row
        return UserRow.model_validate(dict(row))

    async def update(self, user_id: UUID, **fields: object) -> UserRow | None:
        if not fields:
            return await self.find_by_id(user_id)

        # Keys come from Pydantic model_dump — never from raw user input, so safe to interpolate.
        set_clause = ", ".join(f"{k} = %s" for k in fields)
        values = [*fields.values(), user_id]

        try:
            result = await self._conn.execute(
                f"UPDATE users SET {set_clause}, updated_at = NOW() WHERE id = %s RETURNING *",
                values,
            )
        except errors.UniqueViolation as exc:
            raise ConflictError("Email is already in use") from exc
        row = await result.fetchone()
        return UserRow.model_validate(dict(row)) if row else None

    async def find_all(self, limit: int = 20, offset: int = 0) -> list[UserRow]:
        result = await self._conn.execute(
            "SELECT * FROM users ORDER BY created_at DESC LIMIT %s OFFSET %s",
            (limit, offset),
        )
        rows = await result.fetchall()
        return [UserRow.model_validate(dict(r)) for r in rows]

    async def count(self) -> int:
        result = await self._conn.execute("SELECT COUNT(*) AS count FROM users")
        row = await result.fetchone()
        return int(dict(row)["count"]) if row else 0
