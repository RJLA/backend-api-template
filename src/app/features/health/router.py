from fastapi import APIRouter, Request

from app.shared.schemas import APIResponse

router = APIRouter()


@router.get("", response_model=APIResponse[dict[str, str]])
async def health_check(request: Request) -> APIResponse[dict[str, str]]:
    pool = request.app.state.pool
    async with pool.connection() as conn:
        await conn.execute("SELECT 1")
    return APIResponse(success=True, data={"status": "healthy"})
