from datetime import datetime
from typing import Any

from psycopg import AsyncConnection


class RefreshTokenRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def create(self, user_id: str, token_hash: str, expires_at: datetime) -> None:
        await self._conn.execute(
            "INSERT INTO refresh_tokens (user_id, token_hash, expires_at) VALUES (%s, %s, %s)",
            (user_id, token_hash, expires_at),
        )

    async def find_by_hash(self, token_hash: str) -> dict[str, Any] | None:
        result = await self._conn.execute(
            "SELECT * FROM refresh_tokens WHERE token_hash = %s",
            (token_hash,),
        )
        row = await result.fetchone()
        return dict(row) if row else None

    async def revoke(self, token_hash: str) -> None:
        await self._conn.execute(
            "DELETE FROM refresh_tokens WHERE token_hash = %s",
            (token_hash,),
        )

    async def revoke_all_for_user(self, user_id: str) -> None:
        await self._conn.execute(
            "DELETE FROM refresh_tokens WHERE user_id = %s",
            (user_id,),
        )

    async def delete_expired_for_user(self, user_id: str) -> None:
        # Called on every token issue so expired rows never accumulate.
        await self._conn.execute(
            "DELETE FROM refresh_tokens WHERE user_id = %s AND expires_at < NOW()",
            (user_id,),
        )
