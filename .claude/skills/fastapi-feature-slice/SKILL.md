---
name: fastapi-feature-slice
description: Step-by-step how-to for building a new feature vertical slice in this codebase — schema tiers, repository, service, router, dependency injection, response envelope, and registration. Use when adding a new feature module under src/app/features/ or reviewing one.
---

# FastAPI Feature Slice

The repeatable pattern every feature in this codebase follows. The reference implementation is `src/app/features/users/` (+ `auth/`). This skill turns "copy the users feature" into an explicit, checkable procedure.

Governed by `constitution.md` (layering, response envelope, error handling) — read it if you haven't.

---

## The slice — four files, strict layer order

```
src/app/features/<name>/
├── __init__.py     (empty)
├── schemas.py      Pydantic: DB row model + request models + response models
├── repository.py   Parameterized SQL (see skill: psycopg3-async-patterns)
├── service.py      Business logic; raises domain errors; calls repository
└── router.py       FastAPI routes; calls service; returns APIResponse[T]
```

**Import direction is one-way, top-down only:**

```
router  →  service  →  repository  →  db
```

- `router.py` imports from `service.py`, never from `repository.py` directly.
- `service.py` imports from `repository.py`, never from `router.py` or FastAPI.
- `repository.py` imports nothing from FastAPI, service, or routing.

Violating this direction is a constitution breach.

---

## Step 1 — schemas.py (three tiers)

Keep DB shape, input shape, and output shape as **separate** models. Never return the row model directly (it contains secrets like `hashed_password`).

```python
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field


# TIER 1 — DB row: mirrors the table exactly. Used inside repository/service only.
class WidgetRow(BaseModel):
    id: UUID
    name: str
    owner_id: UUID
    secret_field: str          # never exposed to the API
    created_at: datetime
    updated_at: datetime


# TIER 2 — request models: what the client may send. Validation lives here.
class CreateWidgetRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class UpdateWidgetRequest(BaseModel):
    name: str | None = None


# TIER 3 — response model: what the client may see. No secrets.
class WidgetResponse(BaseModel):
    id: UUID
    name: str
    owner_id: UUID
    created_at: datetime
    updated_at: datetime
```

Validation (lengths, formats, `EmailStr`) belongs on the **request** models — it runs at the HTTP boundary before anything reaches the service.

---

## Step 2 — repository.py

See **skill: psycopg3-async-patterns** for the full detail. Shape:

```python
from uuid import UUID
from psycopg import AsyncConnection
from app.features.widgets.schemas import WidgetRow


class WidgetRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def find_by_id(self, widget_id: UUID) -> WidgetRow | None:
        result = await self._conn.execute(
            "SELECT * FROM widgets WHERE id = %s", (widget_id,)
        )
        row = await result.fetchone()
        return WidgetRow.model_validate(dict(row)) if row else None

    async def create(self, name: str, owner_id: UUID) -> WidgetRow:
        result = await self._conn.execute(
            "INSERT INTO widgets (name, owner_id) VALUES (%s, %s) RETURNING *",
            (name, owner_id),
        )
        row = await result.fetchone()
        return WidgetRow.model_validate(dict(row))
```

---

## Step 3 — service.py (business logic + authorization)

The service holds the rules: existence checks, ownership/authorization, orchestration. It raises `AppError` subclasses; it never builds HTTP responses.

```python
from uuid import UUID
from psycopg import AsyncConnection
from app.features.widgets.repository import WidgetRepository
from app.features.widgets.schemas import UpdateWidgetRequest, WidgetRow
from app.shared.exceptions import ForbiddenError, NotFoundError


class WidgetService:
    def __init__(self, conn: AsyncConnection) -> None:
        self._repo = WidgetRepository(conn)

    async def get_by_id(self, widget_id: UUID) -> WidgetRow:
        widget = await self._repo.find_by_id(widget_id)
        if not widget:
            raise NotFoundError("Widget", str(widget_id))
        return widget

    async def update(
        self, widget_id: UUID, requester_id: UUID, body: UpdateWidgetRequest
    ) -> WidgetRow:
        widget = await self.get_by_id(widget_id)
        if widget.owner_id != requester_id:            # authorization lives here
            raise ForbiddenError("You can only modify your own widgets")
        fields = body.model_dump(exclude_none=True)    # only provided fields
        updated = await self._repo.update(widget_id, **fields)
        if not updated:
            raise NotFoundError("Widget", str(widget_id))
        return updated
```

`body.model_dump(exclude_none=True)` is the idiom for partial updates — it drops unset fields so PATCH only touches what the client sent.

---

## Step 4 — router.py

Routes are thin. They: declare the path + response model, resolve dependencies (connection, current user), call the service, and wrap the result in the response envelope.

```python
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status
from psycopg import AsyncConnection

from app.db.dependencies import get_connection
from app.features.auth.dependencies import get_current_user
from app.features.users.schemas import UserRow
from app.features.widgets.schemas import CreateWidgetRequest, UpdateWidgetRequest, WidgetResponse
from app.features.widgets.service import WidgetService
from app.shared.schemas import APIResponse, PaginatedAPIResponse

router = APIRouter()


@router.post("", response_model=APIResponse[WidgetResponse], status_code=status.HTTP_201_CREATED)
async def create_widget(
    body: CreateWidgetRequest,
    conn: AsyncConnection = Depends(get_connection),
    current_user: UserRow = Depends(get_current_user),
) -> APIResponse[WidgetResponse]:
    widget = await WidgetService(conn).create(body.name, current_user.id)
    return APIResponse(success=True, data=WidgetResponse.model_validate(widget.model_dump()))


@router.get("/{widget_id}", response_model=APIResponse[WidgetResponse])
async def get_widget(
    widget_id: UUID,
    conn: AsyncConnection = Depends(get_connection),
    _: UserRow = Depends(get_current_user),
) -> APIResponse[WidgetResponse]:
    widget = await WidgetService(conn).get_by_id(widget_id)
    return APIResponse(success=True, data=WidgetResponse.model_validate(widget.model_dump()))
```

Key conventions:
- **Return the envelope**, always: `APIResponse(success=True, data=...)` or `PaginatedAPIResponse(...)`.
- **Convert row → response** with `WidgetResponse.model_validate(row.model_dump())` — this strips secret fields.
- **Never catch `AppError` in the route.** Let it bubble to the global handler (`middleware/error_handler.py`).
- **Protect routes** with `Depends(get_current_user)`. Use `_: UserRow = Depends(get_current_user)` when you need auth but not the user object.

---

## Dependency injection cheat sheet

| Dependency | Import from | Gives you |
|---|---|---|
| `get_connection` | `app.db.dependencies` | `AsyncConnection` (auto commit/rollback per request) |
| `get_current_user` | `app.features.auth.dependencies` | `UserRow` of the authenticated caller (403 if missing/invalid) |

Instantiate services *inside* the handler: `WidgetService(conn)`. Services are cheap and request-scoped — do not make them module-level singletons.

---

## Step 5 — Register the router

In `src/app/main.py`, add:

```python
from app.features.widgets.router import router as widgets_router
app.include_router(widgets_router, prefix="/widgets", tags=["widgets"])
```

The `prefix` sets the base path; `tags` group the endpoints in the OpenAPI docs.

---

## Step 6 — Migration (if the feature needs a table)

Add `migrations/NNNN_add_widgets.py` with `apply` + `rollback` steps (rollback is mandatory per constitution), then `python scripts/migrate.py`.

---

## Response envelope reference

```python
# Single item
APIResponse(success=True, data=WidgetResponse(...))

# Error (produced automatically by the global handler — you rarely build this by hand)
{ "success": False, "data": None, "error": "message" }

# Paginated list
PaginatedAPIResponse(
    success=True,
    data=[WidgetResponse(...), ...],
    total=total, page=page, limit=limit,
)
```

---

## Slice completion checklist

- [ ] `schemas.py` has all three tiers; response model excludes secrets
- [ ] Request-model validation covers lengths/formats
- [ ] `repository.py` follows psycopg3-async-patterns; no FastAPI import
- [ ] `service.py` holds authorization + existence checks; raises `AppError`, not HTTP
- [ ] `router.py` is thin; returns `APIResponse[T]`; converts via `model_validate(row.model_dump())`
- [ ] Router registered in `main.py` with prefix + tags
- [ ] Migration added with rollback (if a table was needed)
- [ ] Integration tests derived from the spec's acceptance criteria
- [ ] `docs/architecture.md` updated with the new module + tables
