"""Integration fixtures — everything here needs Docker (Testcontainers).

Unit tests under tests/unit/ deliberately do not share these fixtures,
so `pytest tests/unit` runs without Docker.
"""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from testcontainers.postgres import PostgresContainer
from yoyo import get_backend, read_migrations

from app.main import app
from app.middleware.rate_limit import limiter


@pytest.fixture(scope="session")
def postgres():
    with PostgresContainer("postgres:16-alpine") as container:
        yield container


@pytest.fixture(scope="session")
def db_url(postgres: PostgresContainer) -> str:
    host = postgres.get_container_host_ip()
    port = postgres.get_exposed_port(5432)
    return f"postgresql://{postgres.username}:{postgres.password}@{host}:{port}/{postgres.dbname}"


@pytest.fixture(scope="session")
def apply_migrations(db_url: str) -> None:
    backend = get_backend(db_url)
    migrations = read_migrations("migrations")
    with backend.lock():
        backend.apply_migrations(backend.to_apply(migrations))


@pytest_asyncio.fixture(scope="session")
async def pool(db_url: str, apply_migrations: None) -> AsyncConnectionPool:  # type: ignore[type-arg]
    from urllib.parse import urlparse

    parsed = urlparse(db_url)
    psycopg_conninfo = (
        f"host={parsed.hostname} port={parsed.port} "
        f"dbname={parsed.path.lstrip('/')} "
        f"user={parsed.username} password={parsed.password}"
    )
    test_pool: AsyncConnectionPool = AsyncConnectionPool(  # type: ignore[type-arg]
        conninfo=psycopg_conninfo,
        min_size=1,
        max_size=5,
        # Mirrors the app pool (src/app/db/pool.py) — autocommit + dict rows.
        kwargs={"row_factory": dict_row, "autocommit": True},
        open=False,
    )
    await test_pool.open()
    yield test_pool
    await test_pool.close()


@pytest_asyncio.fixture
async def client(pool: AsyncConnectionPool) -> AsyncClient:  # type: ignore[type-arg]
    # Rate limiting is off by default so unrelated tests never trip 429s;
    # the dedicated rate-limit test re-enables it explicitly.
    limiter.enabled = False
    app.state.pool = pool
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


@pytest_asyncio.fixture(autouse=True)
async def clean_tables(pool: AsyncConnectionPool) -> None:  # type: ignore[type-arg]
    yield
    async with pool.connection() as conn:
        await conn.execute("DELETE FROM refresh_tokens")
        await conn.execute("DELETE FROM users")
