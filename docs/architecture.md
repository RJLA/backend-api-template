# Architecture

Current system map. Update this file in the same PR as any feature that changes the shape below.

---

## Stack

| Layer | Technology |
|---|---|
| HTTP framework | FastAPI 0.115+ |
| Async DB driver | psycopg3 (psycopg[binary,pool]) |
| Database | PostgreSQL 16 |
| Migrations | yoyo-migrations (Python migration files) |
| Auth | JWT (python-jose) + bcrypt (passlib) |
| Config | pydantic-settings (env-based) |
| Logging | structlog (JSON output) |
| Testing | pytest-asyncio + Testcontainers (real Postgres) |

---

## Module Map

```
src/app/
├── config.py               Pydantic Settings — reads from .env / environment
├── main.py                 FastAPI app, lifespan (pool open/close), router registration
│
├── db/
│   ├── pool.py             open_pool / close_pool (called from lifespan)
│   └── dependencies.py     get_connection — FastAPI dependency yielding AsyncConnection
│
├── shared/
│   ├── exceptions.py       AppError hierarchy (NotFoundError, ConflictError, …)
│   └── schemas.py          APIResponse[T], PaginatedAPIResponse[T]
│
├── middleware/
│   └── error_handler.py    Global AppError → JSON; unhandled Exception → 500
│
├── logging/
│   └── __init__.py         configure_logging() — structlog JSON setup
│
└── features/
    ├── health/
    │   └── router.py       GET /health — pool ping
    │
    ├── auth/               [reference feature]
    │   ├── schemas.py      RegisterRequest, LoginRequest, RefreshRequest, TokenResponse
    │   ├── repository.py   RefreshTokenRepository (create, find_by_hash, revoke)
    │   ├── service.py      AuthService (register, login, refresh, decode_access_token)
    │   ├── dependencies.py get_current_user — HTTPBearer → UserRow
    │   └── router.py       POST /auth/register, /auth/login, /auth/refresh
    │
    └── users/              [reference feature]
        ├── schemas.py      UserRow (DB row), UserResponse (API), UpdateUserRequest
        ├── repository.py   UserRepository (find_by_email, find_by_id, create, update, find_all, count)
        ├── service.py      UserService (get_by_id, list_users, update)
        └── router.py       GET /users/me, GET /users, GET /users/{id}, PATCH /users/{id}
```

---

## Data Model

```
users
  id              UUID  PK  DEFAULT gen_random_uuid()
  email           VARCHAR(255)  UNIQUE  NOT NULL
  full_name       VARCHAR(255)  NOT NULL
  hashed_password VARCHAR(255)  NOT NULL
  is_active       BOOLEAN  NOT NULL  DEFAULT true
  created_at      TIMESTAMPTZ  NOT NULL  DEFAULT NOW()
  updated_at      TIMESTAMPTZ  NOT NULL  DEFAULT NOW()

refresh_tokens
  id          UUID  PK  DEFAULT gen_random_uuid()
  user_id     UUID  FK → users(id)  ON DELETE CASCADE
  token_hash  VARCHAR(255)  UNIQUE  NOT NULL
  expires_at  TIMESTAMPTZ  NOT NULL
  created_at  TIMESTAMPTZ  NOT NULL  DEFAULT NOW()
  INDEX: (user_id), (token_hash)
```

---

## Request Lifecycle

```
HTTP request
  → FastAPI route (validates request body via Pydantic)
    → get_connection dependency (pool.connection() — auto-commit/rollback)
      → Service (business logic)
        → Repository (parameterized SQL)
          → Postgres
        ← UserRow / domain result
      ← domain result
    ← APIResponse[T]
  ← JSON response
```

Errors bubble up to the global exception handler in `middleware/error_handler.py`.

---

## Auth Flow

```
Register/Login → AuthService → UserRepository + RefreshTokenRepository
              ← { access_token (JWT, 30 min), refresh_token (UUID, 7 days) }

Protected route → HTTPBearer extracts token
               → AuthService.decode_access_token → user_id
               → UserRepository.find_by_id → UserRow
               → handler receives UserRow as current_user

Refresh → RefreshTokenRepository.find_by_hash → verify expiry → revoke → issue new pair
```

---

## Migrations

```
migrations/
└── 0001_initial.py   users + refresh_tokens tables
```

Runner: `python scripts/migrate.py` (uses yoyo-migrations, synchronous).
Never runs automatically in the app lifespan.

---

## Adding a Feature

See `docs/recipes/add-a-feature.md`.
Follow the Orient → Specify → Architect → Tasks → Implement → Update loop.
