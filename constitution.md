# Constitution

The governing principles of this project. All implementations MUST comply.
Only an architectural review can amend these rules — record the decision in `docs/adr/`.

---

## Architecture

**Strict top-down layering. No layer may import from a layer above it.**

```
Route       (FastAPI — HTTP boundary, request/response validation)
  ↓
Service     (business logic, orchestrates domain operations)
  ↓
Repository  (parameterized SQL via psycopg3 AsyncConnection)
  ↓
Database    (Postgres via AsyncConnectionPool)
```

- Routes never touch SQL.
- Repositories never import from FastAPI.
- Services contain business logic; they do not build HTTP responses.

## Data Access

- **psycopg3 async pools only.** One `AsyncConnectionPool` per process, opened in
  lifespan, closed on shutdown, held on `app.state.pool`.
- **Raw SQL only.** No ORM. All SQL lives in repository methods.
- **Parameterized queries only.** Use `%s` placeholders. String-interpolating
  user-controlled values into SQL is forbidden.
- **Per-request connection via DI.** The `get_connection` dependency (`src/app/db/dependencies.py`)
  yields a connection from the pool.
- **Autocommit + explicit transactions** (ADR-0006). Connections run in autocommit
  mode so writes commit inside the request, not after the response. Multi-statement
  writes that must be atomic are wrapped in `async with conn.transaction()` in the
  service layer.

## API Responses

All endpoints return the standard envelope:

```json
{ "success": true | false, "data": <payload | null>, "error": <message | null> }
```

Paginated endpoints additionally include `total`, `page`, `limit`.

## Error Handling

- Domain errors extend `AppError` (`src/app/shared/exceptions.py`).
- Routes never catch domain errors. The global handler in
  `src/app/middleware/error_handler.py` converts them to JSON responses.
- Internal error details are never exposed in API responses.
- Full error context is always logged server-side.

## Immutability

Create new objects; never mutate existing ones.
Repository methods return new row objects. Services derive new state from old + updates.

## Testing

- Minimum **80% coverage**.
- Tests are derived from spec acceptance criteria — a test without a backing AC is a smell.
- Integration tests hit a **real Postgres instance** (Testcontainers).
- **No mocking of the database layer.**
- Unit tests cover pure business logic only (no I/O).

## Security

- No hardcoded secrets. All configuration via environment variables.
- JWT access tokens (short-lived, PyJWT) + refresh tokens (stored hashed in DB,
  rotated on use, revocable via logout).
- Passwords hashed with bcrypt (the `bcrypt` package directly — no passlib).
- Auth endpoints are rate-limited per IP (ADR-0005); production deployments add
  proxy-level limiting on top.
- All user input validated at the route layer via Pydantic before entering services.
- Emails are normalized to lowercase at the schema boundary (`NormalizedEmail`).

## Code Style

- `ruff` for linting and formatting (100-char line length).
- `mypy` in strict mode.
- Functions ≤ 50 lines. Files ≤ 800 lines.
- No comments except for non-obvious WHY (hidden constraint, subtle invariant, bug workaround).

## Migrations

- yoyo-migrations, Python migration files in `migrations/`.
- Every migration MUST include a rollback step.
- Migration IDs are zero-padded sequential integers: `0001_`, `0002_`, …
- Migrations are NEVER run automatically in the app lifespan.
  Run `python scripts/migrate.py` explicitly.
