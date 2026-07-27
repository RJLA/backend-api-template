---
name: psycopg3-async-patterns
description: Deep how-to for writing repository methods with raw async psycopg3 in this codebase — connections, cursors, row mapping, transactions, RETURNING, bulk ops, pagination, and mapping psycopg errors to AppError. Use when writing or reviewing any repository.py file or SQL query.
---

# psycopg3 Async Patterns

Reference for the data-access layer. This codebase uses **raw async psycopg3 with connection pools — no ORM** (see `docs/adr/0002-raw-sql-no-orm.md`). Every rule in `constitution.md` under "Data Access" applies.

The canonical example is `src/app/features/users/repository.py`. This skill explains the *why* and the edge cases that example doesn't show.

---

## Golden rules (non-negotiable)

1. **Parameterized queries only.** Use `%s` placeholders. Never f-string or concatenate user-controlled values into SQL.
2. **Repositories receive an injected `AsyncConnection`.** They never open connections or import the pool. The `get_connection` dependency owns the connection lifecycle.
3. **Repositories never import from FastAPI.** They return row models (Pydantic), never HTTP responses.
4. **The pool is configured with `row_factory=dict_row`** (in `src/app/db/pool.py`), so every row is a `dict`-like mapping keyed by column name.

---

## The repository shape

```python
from uuid import UUID
from psycopg import AsyncConnection
from app.features.<name>.schemas import <Name>Row


class <Name>Repository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def find_by_id(self, entity_id: UUID) -> <Name>Row | None:
        result = await self._conn.execute(
            "SELECT * FROM <table> WHERE id = %s",
            (entity_id,),
        )
        row = await result.fetchone()
        return <Name>Row.model_validate(dict(row)) if row else None
```

`conn.execute(sql, params)` returns a cursor; `await cursor.fetchone()` / `fetchall()` retrieves rows. Because of `dict_row`, wrap in `dict(row)` and hand to `Model.model_validate()`.

---

## Parameter passing — the one that bites

`%s` is a **placeholder**, not Python string formatting. psycopg substitutes safely.

```python
# CORRECT — params as a tuple (note the trailing comma for a single param)
await conn.execute("SELECT * FROM users WHERE email = %s", (email,))

# CORRECT — multiple params
await conn.execute("SELECT * FROM users WHERE age > %s AND city = %s", (age, city))

# WRONG — SQL injection, forbidden by the constitution
await conn.execute(f"SELECT * FROM users WHERE email = '{email}'")

# WRONG — never use %-formatting or .format() on the SQL string
await conn.execute("SELECT * FROM users WHERE email = %s" % email)
```

**Single-element tuple needs the trailing comma:** `(email,)` not `(email)`.

### IN clauses

Don't build `%s, %s, %s` by hand. Use one placeholder with a tuple/list and `ANY`:

```python
await conn.execute("SELECT * FROM users WHERE id = ANY(%s)", (list_of_ids,))
```

---

## INSERT / UPDATE with RETURNING

Always use `RETURNING *` so you get the server-generated columns (id, timestamps) back as a row — no second SELECT.

```python
async def create(self, email: str, full_name: str, hashed_password: str) -> UserRow:
    result = await self._conn.execute(
        """
        INSERT INTO users (email, full_name, hashed_password)
        VALUES (%s, %s, %s)
        RETURNING *
        """,
        (email, full_name, hashed_password),
    )
    row = await result.fetchone()
    return UserRow.model_validate(dict(row))
```

---

## Dynamic UPDATE — the safe pattern

Building a `SET` clause dynamically is the *only* place SQL identifiers are interpolated. It is safe **only** because the keys come from a Pydantic `model_dump()`, never from raw user input.

```python
async def update(self, entity_id: UUID, **fields: object) -> <Name>Row | None:
    if not fields:
        return await self.find_by_id(entity_id)

    # Keys are bounded by the Pydantic schema — they cannot be attacker-controlled column names.
    set_clause = ", ".join(f"{k} = %s" for k in fields)
    values = [*fields.values(), entity_id]

    result = await self._conn.execute(
        f"UPDATE <table> SET {set_clause}, updated_at = NOW() WHERE id = %s RETURNING *",
        values,
    )
    row = await result.fetchone()
    return <Name>Row.model_validate(dict(row)) if row else None
```

**Rule (from ADR-0002):** if a method ever takes column names from *outside* a Pydantic model, it MUST validate them against an explicit allowlist first.

---

## Transactions — autocommit + explicit blocks (ADR-0006)

The pool opens every connection with **`autocommit=True`** (`src/app/db/pool.py`). This is deliberate, not an oversight:

- A single statement commits **immediately, inside the request**. Without autocommit, psycopg would commit when the connection returns to the pool — which FastAPI runs *after* the response is sent, so a failed commit would follow a 2xx the client already received.
- There is **no implicit request-wide transaction**. If several writes must succeed or fail together, that atomicity must be declared in the service layer:

```python
# In the service layer, when several repository calls must succeed or fail together:
async with self._conn.transaction():
    await repo_a.create(...)
    await repo_b.update(...)
    # If either raises, both roll back. Commit happens at block exit —
    # still inside the request, before the response is serialized.
```

`conn.transaction()` works on an autocommit connection — it opens an explicit transaction for the block. Nested blocks become savepoints automatically. See `AuthService.register/login/refresh` for the reference pattern.

**Rule:** a repository method never opens a transaction; only services decide what is atomic.

---

## Mapping psycopg errors to domain errors

Repositories translate low-level psycopg exceptions into the `AppError` hierarchy (`src/app/shared/exceptions.py`) so the global handler can respond correctly. Do this in the repository or service — never let a raw `psycopg.Error` reach the route.

```python
from psycopg import errors
from app.shared.exceptions import ConflictError

async def create(self, email: str, ...) -> UserRow:
    try:
        result = await self._conn.execute(
            "INSERT INTO users (email, ...) VALUES (%s, ...) RETURNING *",
            (email, ...),
        )
    except errors.UniqueViolation as exc:
        raise ConflictError(f"email '{email}' already exists") from exc
    row = await result.fetchone()
    return UserRow.model_validate(dict(row))
```

Common mappings:

| psycopg error | Domain error | HTTP |
|---|---|---|
| `errors.UniqueViolation` | `ConflictError` | 409 |
| `errors.ForeignKeyViolation` | `ValidationError` / `NotFoundError` | 422 / 404 |
| `errors.CheckViolation` | `ValidationError` | 422 |
| `errors.NotNullViolation` | `ValidationError` | 422 |

> Note: in this codebase, `find_by_email` pre-checks existence before insert, so a race is the main path to `UniqueViolation`. Catching it is the correct belt-and-suspenders guard.

---

## Bulk operations

For many rows, don't loop `execute`. Use `executemany` (or `cursor.copy` for very large loads):

```python
async with self._conn.cursor() as cur:
    await cur.executemany(
        "INSERT INTO events (user_id, kind) VALUES (%s, %s)",
        [(uid, "login"), (uid, "click"), ...],
    )
```

For tens of thousands of rows, prefer `COPY`:

```python
async with self._conn.cursor() as cur:
    async with cur.copy("COPY events (user_id, kind) FROM STDIN") as copy:
        for uid, kind in records:
            await copy.write_row((uid, kind))
```

---

## Pagination

Offset pagination (used by `UserRepository.find_all`) is fine for small/admin lists:

```python
await conn.execute(
    "SELECT * FROM users ORDER BY created_at DESC LIMIT %s OFFSET %s",
    (limit, offset),
)
```

For large, frequently-paged tables, prefer **keyset (cursor) pagination** — it stays fast as offset grows:

```python
await conn.execute(
    "SELECT * FROM users WHERE created_at < %s ORDER BY created_at DESC LIMIT %s",
    (last_seen_created_at, limit),
)
```

---

## Counts and scalars

With `dict_row`, alias scalar results so you can key into them:

```python
result = await self._conn.execute("SELECT COUNT(*) AS count FROM users")
row = await result.fetchone()
return int(row["count"]) if row else 0
```

---

## Checklist before committing a repository method

- [ ] All values passed as `%s` params — zero string interpolation of data
- [ ] Single-param tuples have the trailing comma
- [ ] Writes use `RETURNING *` instead of a follow-up SELECT
- [ ] Rows mapped via `Model.model_validate(dict(row))`
- [ ] psycopg errors caught and mapped to `AppError` — including on `UPDATE`s that can hit unique constraints, not just `INSERT`s
- [ ] No import from FastAPI or any service/route module
- [ ] Multi-write atomicity declared in the **service** with `async with conn.transaction()` — remember connections are autocommit (ADR-0006), there is no implicit request transaction
