from typing import Annotated

from pydantic import AfterValidator, BaseModel, EmailStr

# Lowercases the full address so foo@x.com and Foo@x.com are the same account.
NormalizedEmail = Annotated[EmailStr, AfterValidator(str.lower)]


class APIResponse[T](BaseModel):
    success: bool
    data: T | None = None
    error: str | None = None


class PaginatedAPIResponse[T](BaseModel):
    success: bool
    data: list[T]
    error: str | None = None
    total: int
    page: int
    limit: int
