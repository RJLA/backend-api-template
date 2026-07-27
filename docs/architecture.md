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
| Auth | JWT (PyJWT) + bcrypt (direct) |
| Rate limiting | slowapi (per-IP, auth endpoints) |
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
│   └── schemas.py          APIResponse[T], PaginatedAPIResponse[T], NormalizedEmail
│
├── middleware/
│   ├── error_handler.py    AppError / validation / HTTP errors → envelope; 500 fallback
│   ├── rate_limit.py       slowapi limiter + envelope 429 handler
│   └── request_id.py       X-Request-ID binding + structured access log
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
    │   ├── repository.py   RefreshTokenRepository (create, find_by_hash, revoke, cleanup)
    │   ├── service.py      AuthService (register, login, refresh, logout, decode_access_token)
    │   ├── dependencies.py get_current_user — HTTPBearer → UserRow
    │   └── router.py       POST /auth/register, /auth/login, /auth/refresh, /auth/logout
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
  INDEX: (user_id); token_hash indexed via UNIQUE constraint
```

---

## Request Lifecycle

```
HTTP request
  → request_id middleware (binds X-Request-ID into structlog context)
    → rate limiter (auth endpoints, per-IP)
      → FastAPI route (validates request body via Pydantic)
        → get_connection dependency (pooled connection, autocommit — ADR-0006)
          → Service (business logic; wraps atomic multi-writes in conn.transaction())
            → Repository (parameterized SQL)
              → Postgres
            ← UserRow / domain result
          ← domain result
        ← APIResponse[T]
  ← JSON response (+ X-Request-ID header, request_completed log line)
```

All errors — domain (`AppError`), validation, HTTP, and unhandled — are converted
to the response envelope by the handlers in `middleware/error_handler.py`.

---

## Auth Flow

```
Register/Login → AuthService → UserRepository + RefreshTokenRepository
              ← { access_token (JWT, 30 min), refresh_token (opaque secret, 7 days) }
                Refresh tokens are stored SHA-256-hashed; expired rows for the
                user are deleted on every issue.

Protected route → HTTPBearer extracts token
               → AuthService.decode_access_token → user_id
               → UserRepository.find_by_id → UserRow (must be active)
               → handler receives UserRow as current_user

Refresh → find_by_hash → verify expiry → verify user still active
        → revoke old token → issue new pair   (single transaction)

Logout  → revoke presented refresh token (idempotent)
```

Scope boundary (what auth deliberately does NOT include): see `docs/adr/0005-auth-slice-scope.md`.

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
