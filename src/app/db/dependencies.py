from collections.abc import AsyncGenerator

from fastapi import Request
from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool


def get_pool(request: Request) -> AsyncConnectionPool:  # type: ignore[type-arg]
    return request.app.state.pool  # type: ignore[no-any-return]


async def get_connection(
    request: Request,
) -> AsyncGenerator[AsyncConnection, None]:  # type: ignore[type-arg]
    pool: AsyncConnectionPool = get_pool(request)  # type: ignore[type-arg]
    async with pool.connection() as conn:
        yield conn
