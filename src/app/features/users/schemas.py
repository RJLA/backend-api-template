from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.shared.schemas import NormalizedEmail


class UserRow(BaseModel):
    id: UUID
    email: str
    full_name: str
    hashed_password: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UserResponse(BaseModel):
    id: UUID
    email: str
    full_name: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UpdateUserRequest(BaseModel):
    email: NormalizedEmail | None = None
    full_name: str | None = None
