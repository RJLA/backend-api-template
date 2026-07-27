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

- **Refresh tokens are stored hashed.** `_hash_token` SHA-256s the token before it touches the database (`src/app/features/auth/service.py:82`), so a database dump does not yield usable tokens. Plain SHA-256 is *correct* here and deliberately different from password hashing: the token is 122 bits of random, so there is nothing to brute-force and a slow KDF would only add latency to every request.
- **Refresh tokens rotate.** `refresh()` revokes the presented token before issuing a new pair (`service.py:44`). Keep this — it turns token theft into a detectable double-use.
- **Passwords use bcrypt via passlib** with `deprecated="auto"`, so the hash scheme can be migrated without a flag day.
- **Expiry is checked explicitly** against `datetime.now(timezone.utc)` — timezone-aware, not naive.

### Rules for changes

**Pin the JWT algorithm to an allowlist you control.** `decode_access_token` passes `algorithms=[settings.jwt_algorithm]` (`service.py:50`). This is safe *only* because that setting is operator-controlled. Never let an algorithm name come from the token, the request, or an untrusted config source — accepting `alg` from the token is the classic confusion attack, and `none` is an instant auth bypass. If you move to asymmetric keys (RS256/EdDSA), hardcode the accepted list rather than templating it.

**Verify every claim you rely on.** The template checks `sub` and a custom `type` claim, which correctly stops a refresh token being replayed as an access token (`service.py:53`). If you add `aud` or `iss`, you must *verify* them — putting a claim in the payload without passing it to `jwt.decode` is decoration, not security.

**Prefer `secrets` for new token generation.** `_create_refresh_token` uses `uuid.uuid4()` (`service.py:78`). That is *not* a vulnerability — `uuid4` draws from `os.urandom` — but it yields 122 bits and reads as an identifier rather than a secret. For any new token, use `secrets.token_urlsafe(32)`, which states the intent and gives 256 bits. Never use `random` for anything security-relevant.

**Deactivation must be checked on every request.** `get_current_user` re-reads the user and rejects `is_active = false` (`src/app/features/auth/dependencies.py:25`). This is why access tokens are short-lived rather than trusted blindly — keep the DB check; do not "optimize" it into a pure JWT decode.

**Secrets come from the environment and must be required.** `jwt_secret_key: str` in `src/app/config.py:22` has no default, so the app refuses to boot without it. Never add a default. Never commit a real value to `.env.example`.

---

## 3. User enumeration

Login is already correct: invalid email and wrong password both return `UnauthorizedError("Invalid email or password")` (`service.py:35`), so the response cannot distinguish them.

**Registration is not.** `register` returns `ConflictError(f"An account with email '{email}' already exists")` (`service.py:27`) — an unauthenticated endpoint that confirms whether any given address has an account. The same string is repeated in `UserRepository.create` on `UniqueViolation`.

Whether that matters is a product decision, and for many apps a clear signup error is worth the tradeoff. **Make it deliberately.** If the app handles anything sensitive, return a generic 202 and send a "someone tried to sign up with your address" email instead. If you keep the current behaviour, rate-limit registration hard (below), and note the decision in the feature spec so it isn't mistaken for an oversight.

Timing is the other channel: bailing out before `_pwd_context.verify` makes "no such user" measurably faster than "wrong password". Verify against a dummy hash when the user is missing if your threat model includes this.

---

## 4. Rate limiting — the template's real gap

`constitution.md` and the common rules require rate limiting on all endpoints. **This template ships none.** Until it does, `POST /auth/login` accepts unlimited password guesses, and `POST /auth/register` allows unlimited account creation and email enumeration.

Add it before any deployment. `slowapi` is the usual FastAPI choice for single-instance apps:

```python
# pyproject.toml → dependencies: "slowapi>=0.1.9"
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

@router.post("/login")
@limiter.limit("5/minute")
async def login(request: Request, body: LoginRequest, ...): ...
```

Two caveats that matter more than the library choice:

- **`get_remote_address` reads the socket peer.** Behind the reverse proxy in `docker-compose.yml`, that is the proxy's IP and every user shares one bucket. Configure `ProxyHeadersMiddleware`/`forwarded-allow-ips` and key on the real client IP — and only trust `X-Forwarded-For` if a proxy you control sets it, since it is otherwise client-supplied.
- **In-memory counters are per-process.** With multiple uvicorn workers or replicas, use a Redis backend or the limit is effectively multiplied by the worker count.

Rate-limit by **account** as well as by IP on login, so a distributed attempt against one account is still capped.

---

## 5. Error responses and logging

`src/app/middleware/error_handler.py` is well-built and should be preserved as-is:

- Unhandled exceptions return a flat `"Internal server error"` (`error_handler.py:36`) while the traceback goes to the structured log via `exc_info=True`. **Never** put `str(exc)` in a response body — that is how connection strings and file paths leak.
- `AppError.message` *is* returned to the client. That makes every `AppError` message a public string: write them for users, never interpolate internal state, and keep secrets and IDs of other users out of them.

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

Neither `bandit` nor `pip-audit` is currently wired into `.pre-commit-config.yaml`. The `detect-private-key` hook is present and useful, but it only catches PEM blocks — not API keys or passwords.

Add both:

```yaml
  - repo: https://github.com/PyCQA/bandit
    rev: 1.7.10
    hooks:
      - id: bandit
        args: ["-c", "pyproject.toml", "-r", "src"]

  - repo: https://github.com/pypa/pip-audit
    rev: v2.7.3
    hooks:
      - id: pip-audit
```

**Raise the `python-jose` floor.** `pyproject.toml:16` pins `python-jose[cryptography]>=3.3.0`. Advisories have affected python-jose below 3.4.0 (algorithm confusion and a decompression-bomb DoS), and the library is only lightly maintained. Pin `>=3.4.0` at minimum; for new projects prefer **PyJWT**, which is actively maintained and has a smaller API surface. Let `pip-audit` be the source of truth rather than this paragraph — run it before you trust the pin.

Note `passlib` is likewise in low-maintenance mode; if bcrypt handling ever breaks on a new release, migrating to `bcrypt` directly or to `argon2-cffi` is the exit path.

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
