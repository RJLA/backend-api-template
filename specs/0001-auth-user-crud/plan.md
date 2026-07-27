# Plan: Auth + User CRUD

**Spec:** specs/0001-auth-user-crud/spec.md
**Status:** approved
**Date:** 2026-07-27

---

## Summary

Two feature modules (`auth`, `users`) sharing one migration.
`auth` owns token issuance and refresh token storage.
`users` owns user row CRUD.
`auth.dependencies` exports `get_current_user` for use by any protected route.

---

## Modules

| Module | Type | Notes |
|---|---|---|
| `src/app/features/auth/` | new | Full vertical slice |
| `src/app/features/users/` | new | Full vertical slice |
| `src/app/main.py` | modified | Register both routers |
| `migrations/0001_initial.py` | new | users + refresh_tokens tables |

---

## Data Model

```sql
-- migrations/0001_initial.py
CREATE TABLE users (
  id UUID PK DEFAULT gen_random_uuid(),
  email VARCHAR(255) UNIQUE NOT NULL,
  full_name VARCHAR(255) NOT NULL,
  hashed_password VARCHAR(255) NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT true,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE refresh_tokens (
  id UUID PK DEFAULT gen_random_uuid(),
  user_id UUID FK→users(id) ON DELETE CASCADE,
  token_hash VARCHAR(255) UNIQUE NOT NULL,  -- SHA-256 of the raw token
  expires_at TIMESTAMPTZ NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

Refresh tokens are stored as SHA-256 hashes — raw tokens are never persisted.

---

## Vertical Slice

```
POST /auth/register   →  RegisterRequest
  AuthService.register(email, full_name, password)
    UserRepository.find_by_email → None (else ConflictError)
    UserRepository.create → UserRow
    RefreshTokenRepository.create (hashed token)
  ← TokenResponse

GET /users/me   [Bearer token]
  get_current_user dependency
    AuthService.decode_access_token → user_id
    UserRepository.find_by_id → UserRow
  ← APIResponse[UserResponse]  (no hashed_password)
```

---

## Reuse

- `shared/exceptions.py` — ConflictError, UnauthorizedError, ForbiddenError, NotFoundError
- `shared/schemas.py` — APIResponse[T], PaginatedAPIResponse[T]
- `db/dependencies.py` — get_connection

---

## Constitution Compliance

- [x] Raw SQL + parameterized queries only
- [x] Strict layer separation (router → service → repository)
- [x] All errors extend AppError
- [x] Input validated by Pydantic at route boundary
- [x] Passwords hashed (bcrypt), refresh tokens stored as SHA-256 hash
- [x] 80% coverage target met by AC-derived tests
