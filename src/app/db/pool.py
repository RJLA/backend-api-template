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
        kwargs={"row_factory": dict_row},
        open=False,
    )
    await app.state.pool.open()
    logger.info("db_pool_opened", min_size=settings.db_min_size, max_size=settings.db_max_size)


async def close_pool(app: FastAPI) -> None:
    await app.state.pool.close()
    logger.info("db_pool_closed")
