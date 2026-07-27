from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class APIResponse(BaseModel, Generic[T]):
    success: bool
    data: T | None = None
    error: str | None = None


class PaginatedAPIResponse(BaseModel, Generic[T]):
    success: bool
    data: list[T]
    error: str | None = None
    total: int
    page: int
    limit: int
