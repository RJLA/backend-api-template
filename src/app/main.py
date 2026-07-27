from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from app.config import settings
from app.db.pool import close_pool, open_pool
from app.features.health.router import router as health_router
from app.logging import configure_logging
from app.middleware.error_handler import register_exception_handlers
from app.middleware.rate_limit import register_rate_limiting
from app.middleware.request_id import register_request_context

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    configure_logging(settings.log_level)
    await open_pool(app)
    logger.info("startup_complete", app=settings.app_name)
    yield
    await close_pool(app)
    logger.info("shutdown_complete")


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    lifespan=lifespan,
)

register_exception_handlers(app)
register_rate_limiting(app)
register_request_context(app)

app.include_router(health_router, prefix="/health", tags=["health"])

# Feature routers registered after all features are implemented.
# See docs/recipes/add-a-feature.md for the registration pattern.
from app.features.auth.router import router as auth_router  # noqa: E402
from app.features.users.router import router as users_router  # noqa: E402

app.include_router(auth_router, prefix="/auth", tags=["auth"])
app.include_router(users_router, prefix="/users", tags=["users"])
