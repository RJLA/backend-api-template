from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import settings

# In-memory counters are per-process: behind multiple workers or replicas the
# effective limit is multiplied by the worker count, and behind a reverse proxy
# get_remote_address sees the proxy IP unless forwarded headers are configured.
# See .claude/skills/fastapi-security/SKILL.md §4 before deploying.
limiter = Limiter(key_func=get_remote_address, enabled=settings.rate_limit_enabled)


def register_rate_limiting(app: FastAPI) -> None:
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)


def _rate_limit_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={"success": False, "data": None, "error": "Too many requests, try again later"},
    )
