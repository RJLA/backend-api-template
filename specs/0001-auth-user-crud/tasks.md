# Tasks: Auth + User CRUD

**Plan:** specs/0001-auth-user-crud/plan.md
**Status:** completed

---

- [x] **T1: Migration** — `migrations/0001_initial.py` (users + refresh_tokens + indexes)
- [x] **T2: Shared schemas** — `shared/schemas.py` (APIResponse, PaginatedAPIResponse)
- [x] **T3: Shared exceptions** — `shared/exceptions.py` (AppError hierarchy)
- [x] **T4: Users schemas** — `features/users/schemas.py` (UserRow, UserResponse, UpdateUserRequest)
- [x] **T5: Users repository** — `features/users/repository.py` (find_by_email, find_by_id, create, update, find_all, count)
- [x] **T6: Auth schemas** — `features/auth/schemas.py` (RegisterRequest, LoginRequest, RefreshRequest, TokenResponse)
- [x] **T7: Auth repository** — `features/auth/repository.py` (RefreshTokenRepository)
- [x] **T8: Auth service** — `features/auth/service.py` (register, login, refresh, decode_access_token)
- [x] **T9: Auth dependencies** — `features/auth/dependencies.py` (get_current_user)
- [x] **T10: Auth router** — `features/auth/router.py` (register, login, refresh endpoints)
- [x] **T11: Users service** — `features/users/service.py` (get_by_id, list_users, update)
- [x] **T12: Users router** — `features/users/router.py` (me, list, get, patch endpoints)
- [x] **T13: Unit tests** — `tests/unit/features/auth/test_service.py`
- [x] **T14: Integration tests (auth)** — `tests/integration/features/auth/test_auth.py` (AC-1 through AC-6)
- [x] **T15: Integration tests (users)** — `tests/integration/features/users/test_users.py` (AC-7 through AC-10)
- [x] **T16: Architecture map** — `docs/architecture.md` updated with module map + data model
