from collections.abc import AsyncGenerator

from fastapi import Request
from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool


def get_pool(request: Request) -> AsyncConnectionPool:
    return request.app.state.pool  # type: ignore[no-any-return]


async def get_connection(
    request: Request,
) -> AsyncGenerator[AsyncConnection, None]:
    pool: AsyncConnectionPool = get_pool(request)
    async with pool.connection() as conn:
        yield conn
