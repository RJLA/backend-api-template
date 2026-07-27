import structlog
from fastapi import FastAPI
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.config import settings

logger = structlog.get_logger()


async def open_pool(app: FastAPI) -> None:
    app.state.pool = AsyncConnectionPool(
        conninfo=settings.database_url,
        min_size=settings.db_min_size,
        max_size=settings.db_max_size,
        # autocommit means every statement commits before the response is sent.
        # Without it, psycopg commits when the connection returns to the pool —
        # which FastAPI runs AFTER the response, so a failed commit would follow
        # a 2xx already delivered to the client. Multi-statement writes use
        # explicit `async with conn.transaction()` in the service layer.
        # See docs/adr/0006-autocommit-explicit-transactions.md.
        kwargs={"row_factory": dict_row, "autocommit": True},
        open=False,
    )
    await app.state.pool.open()
    logger.info("db_pool_opened", min_size=settings.db_min_size, max_size=settings.db_max_size)


async def close_pool(app: FastAPI) -> None:
    await app.state.pool.close()
    logger.info("db_pool_closed")
