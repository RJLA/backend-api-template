---
name: fastapi-security
description: Application security rules for this FastAPI codebase — the schema-tier boundary that prevents data leaks, JWT and token handling, password and auth flows, user enumeration, rate limiting, error-response hygiene, CORS, and dependency scanning. Use when writing or reviewing routers, services, auth code, or anything touching user input or credentials.
---

# FastAPI Security

Application-layer security for this template. SQL-specific concerns live in `sql-security`; structure and layering live in `fastapi-feature-slice`.

The governing rules are in `constitution.md` §Security. This skill is the *how*, plus the failure modes that section is too short to cover.

---

## 1. The schema tiers are a security boundary, not a style choice

This is the most important rule in the file, because it fails silently.

`UserRow` contains `hashed_password` (`src/app/features/users/schemas.py:11`). `UserResponse` does not. Every route narrows before returning:

```python
# src/app/features/users/router.py:19
return APIResponse(success=True, data=UserResponse.model_validate(current_user.model_dump()))
```

That `model_validate` call is what keeps the password hash out of the API. **Never return a `*Row` model from a route**, and never set `response_model=APIResponse[UserRow]`. If you add a `mfa_secret`, `stripe_customer_id`, or `internal_notes` column, `SELECT *` picks it up automatically and `UserRow` grows — but `UserResponse` does not, and the leak is prevented by construction.

Corollary: **`*Response` schemas must list fields explicitly.** Never define one by inheriting from `*Row`, and never use `model_config = ConfigDict(extra="allow")` on a response.

**Request** schemas are the mirror image. `UpdateUserRequest` allows exactly `email` and `full_name` (`schemas.py:26`). This is what makes the dynamic `SET` clause in the repository safe *and* prevents mass assignment — a client cannot POST `{"is_active": true, "hashed_password": "..."}` and have it reach the `UPDATE`. Pydantic ignores unknown fields by default; do not change that on a request model. To reject them loudly instead, set `extra="forbid"` — never `extra="allow"`.

---

## 2. Authentication and tokens

### What the template gets right — keep it

- **Refresh tokens are stored hashed.** `_hash_token` SHA-256s the token before it touches the database (`src/app/features/auth/service.py`), so a database dump does not yield usable tokens. Plain SHA-256 is *correct* here and deliberately different from password hashing: the token is 256 bits of `secrets.token_urlsafe` output, so there is nothing to brute-force and a slow KDF would only add latency to every request.
- **Refresh tokens rotate and check liveness.** `refresh()` verifies the user still exists and is active, revokes the presented token, and issues a new pair — all in one transaction. Keep this — rotation turns token theft into a detectable double-use, and the liveness check means deactivation cuts off refresh immediately.
- **Logout revokes.** `POST /auth/logout` deletes the presented refresh token (idempotent). Expired tokens for a user are also deleted on every issue, so the table never accumulates dead rows.
- **Passwords use the `bcrypt` package directly** (`_hash_password` / `_verify_password`). No passlib — it is unmaintained and breaks against modern bcrypt releases. The request schema rejects passwords over 72 bytes rather than letting bcrypt silently truncate them.
- **Expiry is checked explicitly** against `datetime.now(UTC)` — timezone-aware, not naive.

### Rules for changes

**Pin the JWT algorithm to an allowlist you control.** `decode_access_token` passes `algorithms=[settings.jwt_algorithm]` to PyJWT. This is safe *only* because that setting is operator-controlled. Never let an algorithm name come from the token, the request, or an untrusted config source — accepting `alg` from the token is the classic confusion attack, and `none` is an instant auth bypass. If you move to asymmetric keys (RS256/EdDSA), hardcode the accepted list rather than templating it.

**Verify every claim you rely on.** The template checks `sub` and a custom `type` claim, which correctly stops a refresh token being replayed as an access token. If you add `aud` or `iss`, you must *verify* them — putting a claim in the payload without passing it to `jwt.decode` is decoration, not security.

**Use `secrets` for token generation.** `_create_refresh_token` uses `secrets.token_urlsafe(32)` — 256 bits, and the call site states the intent. Never use `random` for anything security-relevant, and prefer `secrets` over `uuid4` (122 bits, reads as an identifier) for new tokens.

**Deactivation must be checked on every request.** `get_current_user` re-reads the user and rejects `is_active = false`, and `refresh()` does the same before rotating. This is why access tokens are short-lived rather than trusted blindly — keep the DB checks; do not "optimize" them into a pure JWT decode.

**Secrets come from the environment and must be required.** `jwt_secret_key` in `src/app/config.py` has no default and enforces a 32-character minimum, so a missing or placeholder-grade secret fails at startup. Never add a default. Never commit a real value to `.env.example`.

---

## 3. User enumeration

Login is already correct: invalid email and wrong password both return `UnauthorizedError("Invalid email or password")` (`service.py:35`), so the response cannot distinguish them.

**Registration is not.** `register` returns `ConflictError(f"An account with email '{email}' already exists")` — an unauthenticated endpoint that confirms whether any given address has an account. The same behaviour exists in `UserRepository.create` on `UniqueViolation`.

Whether that matters is a product decision, and for many apps a clear signup error is worth the tradeoff. **Make it deliberately.** If the app handles anything sensitive, return a generic 202 and send a "someone tried to sign up with your address" email instead. If you keep the current behaviour, keep registration rate-limited (it is, by default), and note the decision in the feature spec so it isn't mistaken for an oversight.

Timing is handled: when the email doesn't exist, `login` verifies the password against a module-level dummy bcrypt hash (`_DUMMY_HASH`), so "no such user" and "wrong password" cost the same. Preserve this if you touch the login path.

---

## 4. Rate limiting — shipped, with known limits

The template rate-limits `POST /auth/register`, `/auth/login`, and `/auth/refresh` per IP via `slowapi` (`src/app/middleware/rate_limit.py`, configured by `AUTH_RATE_LIMIT`, default `10/minute`). The 429 response uses the standard envelope. New auth-adjacent or write endpoints should follow the same pattern:

```python
@router.post("/sensitive")
@limiter.limit(settings.auth_rate_limit)
async def sensitive(request: Request, ...):  # slowapi requires the `request` param
    ...
```

Two caveats that matter more than the library choice — both are why production still needs proxy-level limiting:

- **`get_remote_address` reads the socket peer.** Behind a reverse proxy that is the proxy's IP and every user shares one bucket. Configure `ProxyHeadersMiddleware`/`forwarded-allow-ips` and key on the real client IP — and only trust `X-Forwarded-For` if a proxy you control sets it, since it is otherwise client-supplied.
- **In-memory counters are per-process.** With multiple uvicorn workers or replicas, use a Redis backend (`Limiter(storage_uri="redis://...")`) or the limit is effectively multiplied by the worker count.

Rate-limit by **account** as well as by IP on login, so a distributed attempt against one account is still capped.

In tests, the `client` fixture disables the limiter; the dedicated rate-limit test re-enables it and calls `limiter.reset()` afterwards.

---

## 5. Error responses and logging

`src/app/middleware/error_handler.py` is well-built and should be preserved as-is:

- Unhandled exceptions return a flat `"Internal server error"` while the traceback goes to the structured log via `exc_info=True`. **Never** put `str(exc)` in a response body — that is how connection strings and file paths leak.
- `AppError.message` *is* returned to the client. That makes every `AppError` message a public string: write them for users, never interpolate internal state, and keep secrets and IDs of other users out of them.
- Framework errors (request validation, 404s, `HTTPBearer` failures, 429s) are also converted to the envelope — every error a client sees has the same shape. Validation details echo field locations and messages, never the submitted values.

**`debug` must stay `False` in production** (`config.py:13`). Do not wire it into the error handler to conditionally expose tracebacks — the temptation is real and the failure mode is a production leak.

**Never log credentials.** Passwords, tokens, refresh tokens, and `Authorization` headers must not reach structlog, including inside `exc_info` payloads. When adding request logging, allowlist the fields you log rather than dumping the request.

---

## 6. Transport and CORS

- **Set CORS explicitly.** `allow_origins=["*"]` combined with `allow_credentials=True` is rejected by browsers and signals a misconfigured API; list real origins from settings.
- **Restrict methods and headers** to what the API actually uses rather than `["*"]`.
- **TLS is terminated upstream** — but set HSTS at the proxy, and never accept tokens over plaintext HTTP.
- **`HTTPBearer` returns 403 on a missing header** by default. Pass `HTTPBearer(auto_error=True)` deliberately, and prefer 401 semantics for missing credentials.

---

## 7. Dependency and secret scanning

`pip-audit` runs in CI (`.github/workflows/ci.yml`, quality job) and is the source of truth for vulnerable dependencies — keep it green. The `detect-private-key` pre-commit hook only catches PEM blocks, not API keys or passwords; `bandit` can be added to pre-commit for static analysis if the project warrants it.

**The auth stack is PyJWT + `bcrypt` — keep it that way.** The template deliberately avoids `python-jose` (known CVEs below 3.4.0: algorithm confusion, decompression-bomb DoS; lightly maintained) and `passlib` (unmaintained since 2020, breaks against `bcrypt >= 4.1`). Do not reintroduce them "for convenience" — PyJWT and `bcrypt` cover the same needs with maintained, smaller API surfaces. If a stronger KDF is wanted, `argon2-cffi` is the upgrade path.

## 8. Before production — per-project checklist

These are deliberately **not** in the template (see `docs/adr/0005-auth-slice-scope.md`); each project adds what it needs via `/new-feature`:

- [ ] **Password change** endpoint — must call `RefreshTokenRepository.revoke_all_for_user` on success so stolen sessions die with the old password
- [ ] **Password reset** flow — requires an email provider; use single-use, short-lived, hashed reset tokens (same storage pattern as refresh tokens)
- [ ] **Email verification** if the product needs verified addresses
- [ ] **Proxy-level rate limiting** (and Redis-backed app limiting if multi-worker) — see §4 caveats
- [ ] **CORS configuration** if browsers call the API cross-origin — explicit origins, never `*` with credentials
- [ ] **Decide the registration-enumeration stance** (§3) and record it in the feature spec

---

## Review checklist

Before merging anything touching a route, service, or auth:

- [ ] No `*Row` model reaches a response; every `*Response` lists its fields explicitly
- [ ] Request schemas allow only client-settable fields — no `extra="allow"`
- [ ] New endpoints have an explicit authorization decision (owner-scoped? any authenticated user? public?) recorded in the spec
- [ ] Ownership is enforced in the query, not only in the service (see `sql-security` §1)
- [ ] Auth-adjacent and write endpoints are rate-limited, by IP *and* by account where applicable
- [ ] No secret, token, password, or `Authorization` header reaches a log or an error message
- [ ] `AppError` messages are safe to show a stranger
- [ ] New config secrets have no default in `config.py` and a placeholder in `.env.example`
- [ ] `pip-audit` and `bandit` pass
