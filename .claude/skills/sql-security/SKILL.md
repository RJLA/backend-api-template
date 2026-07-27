---
name: sql-security
description: Security rules for hand-written SQL in this codebase — authorization predicates and IDOR, dynamic identifiers via psycopg.sql, ORDER BY allowlists, LIKE wildcard escaping, least-privilege roles, and statement timeouts. Use when writing or reviewing any repository.py method, migration, or raw query.
---

# SQL Security

Companion to `psycopg3-async-patterns`, which covers *how* to write queries. This skill covers *how they get exploited*.

**Injection is already handled** by the parameterization rule in `psycopg3-async-patterns` and `constitution.md`. Assume it and move on. The risks below are the ones that survive correct parameterization — a perfectly parameterized query can still hand an attacker someone else's data.

---

## 1. Authorization belongs in the WHERE clause

The single most common vulnerability in a hand-written repository is not injection — it is a query that is *correct* but *unscoped*. Parameterization protects the query's structure; it does nothing about *whose rows* come back.

This codebase currently enforces ownership in the **service** layer:

```python
# src/app/features/users/service.py
async def update(self, user_id: UUID, requester_id: UUID, body: UpdateUserRequest) -> UserRow:
    if user_id != requester_id:
        raise ForbiddenError("You can only update your own profile")
```

That is correct and readable, and it is the pattern to follow for simple self-ownership. **But it is a single point of failure**: any new route that forgets to thread `requester_id` through gets no protection at all, and nothing fails loudly.

For any resource with an owner, defend in the query too:

```python
# WEAK — relies entirely on a caller that might forget
async def find_by_id(self, order_id: UUID) -> OrderRow | None:
    result = await self._conn.execute(
        "SELECT * FROM orders WHERE id = %s", (order_id,)
    )

# STRONG — the query cannot return another tenant's row, ever
async def find_by_id(self, order_id: UUID, owner_id: UUID) -> OrderRow | None:
    result = await self._conn.execute(
        "SELECT * FROM orders WHERE id = %s AND user_id = %s",
        (order_id, owner_id),
    )
```

**Rule:** if a table has an owner column, every `SELECT`, `UPDATE`, and `DELETE` against it takes the owner as a required parameter. Not optional with a default — required, so a forgotten argument is a `TypeError` at import time rather than a data breach in production.

The same applies to `UPDATE`/`DELETE`, where the consequence is worse:

```python
# Scoping in the WHERE clause makes a missing check impossible, not merely unlikely.
"UPDATE orders SET status = %s WHERE id = %s AND user_id = %s RETURNING *"
"DELETE FROM orders WHERE id = %s AND user_id = %s"
```

If the returned row is `None`, raise `NotFoundError` — **not** `ForbiddenError`. Telling an attacker "this exists but isn't yours" confirms the ID is real.

### 404 vs 403

`get_user` in `src/app/features/users/router.py:39` lets any authenticated user fetch any other user by ID, and `list_users` lets them page the whole table. For this template that is a deliberate, defensible choice — it's a users directory. **Decide this explicitly per feature and write it in the spec.** For anything resembling orders, documents, messages, or payments, the default must be owner-scoped, and unauthorized access should return 404.

---

## 2. Dynamic identifiers — use `psycopg.sql`, never f-strings

Values go in `%s`. **Identifiers cannot** — `%s` only ever produces a quoted literal, so `ORDER BY %s` sorts by a constant string and silently does nothing.

The existing dynamic `SET` clause in `src/app/features/users/repository.py:50` is safe because keys come from `model_dump()` on a Pydantic model — a closed set. That reasoning is load-bearing. The moment a column name comes from anywhere else, it is injection.

When you need a genuinely dynamic identifier, use the `sql` module:

```python
from psycopg import sql

# Composed safely — psycopg quotes and escapes the identifier
query = sql.SQL("SELECT * FROM {table} ORDER BY {col} DESC LIMIT %s").format(
    table=sql.Identifier("orders"),
    col=sql.Identifier(column_name),
)
await self._conn.execute(query, (limit,))
```

`sql.Identifier` prevents *syntactic* injection, but it does not check that the column exists or that the caller is allowed to sort by it. **Always allowlist first:**

```python
_SORTABLE = frozenset({"created_at", "updated_at", "email"})

def _sort_column(requested: str) -> sql.Identifier:
    if requested not in _SORTABLE:
        raise ValidationError(f"Cannot sort by '{requested}'")
    return sql.Identifier(requested)
```

Better still, make the API layer do it — a Pydantic `Literal["created_at", "email"]` or `StrEnum` on the query parameter rejects bad input at the HTTP boundary with a clean 422, before it ever reaches a repository. Prefer that; use the runtime allowlist as defence in depth.

Sort **direction** is not an identifier and must never be interpolated:

```python
direction = sql.SQL("DESC") if descending else sql.SQL("ASC")  # bool → fixed token
```

---

## 3. Escape LIKE wildcards in user-supplied search terms

A parameterized `LIKE` is injection-safe but still interprets `%` and `_` from the *value*:

```python
# A search for "%" matches every row — a cheap table scan on demand.
"SELECT * FROM users WHERE full_name LIKE %s", (f"%{term}%",)
```

Escape the metacharacters:

```python
def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

await self._conn.execute(
    "SELECT * FROM users WHERE full_name ILIKE %s ESCAPE '\\' LIMIT %s",
    (f"%{_escape_like(term)}%", limit),
)
```

Also cap the term length in the Pydantic request schema (`min_length=2, max_length=64`) — leading-wildcard `ILIKE` cannot use a normal B-tree index, so unbounded search terms are a DoS surface. For real search, use `pg_trgm` with a GIN index or full-text search rather than `ILIKE '%…%'`.

---

## 4. Always bound the result set

`find_all` in `src/app/features/users/repository.py:60` correctly defaults `limit=20`, and the router caps it with `Query(default=20, ge=1, le=100)`. Keep both halves: the route cap is the real control, the repository default is the safety net for internal callers.

Never expose an unbounded `LIMIT`, and never let `limit` reach the query as a user-controlled unbounded integer — `LIMIT 100000000` is a denial-of-service request with a polite name.

Note that `OFFSET` pagination degrades on large tables (Postgres scans and discards every skipped row). For large or hot tables use keyset pagination — the `WHERE created_at < %s` cursor form shown in `psycopg3-async-patterns` — which is both faster and immune to page-drift.

---

## 5. Database-level hardening

These are migration and deployment concerns, not query concerns, but they cap the blast radius when application logic fails.

**Least-privilege role.** The application must not connect as the table owner or a superuser. A compromised query then cannot `DROP TABLE` or read `pg_shadow`:

```sql
-- Migrations run as the owner; the app connects as this role.
CREATE ROLE app_runtime LOGIN PASSWORD :'password';
GRANT CONNECT ON DATABASE appdb TO app_runtime;
GRANT USAGE ON SCHEMA public TO app_runtime;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_runtime;
-- Deliberately NOT granted: CREATE, DROP, TRUNCATE, ALTER.
```

**Statement timeout.** One pathological query should not hold a pooled connection forever. Set it on the role so it applies to every session:

```sql
ALTER ROLE app_runtime SET statement_timeout = '10s';
ALTER ROLE app_runtime SET idle_in_transaction_session_timeout = '30s';
```

**Constraints are a security control.** `UNIQUE` on `users.email` is what actually prevents duplicate-account races — `find_by_email` followed by `create` is a TOCTOU window, and `src/app/features/users/repository.py:40` correctly catches `errors.UniqueViolation` as the real guard. Use `CHECK`, `NOT NULL`, and foreign keys with deliberate `ON DELETE` behaviour for the same reason: the database enforces invariants that application code forgets.

**Never log raw SQL with parameters bound** at INFO level. Query text is fine; parameter values may be credentials, tokens, or PII.

---

## Review checklist

Before merging any repository method:

- [ ] Every user-supplied **value** is a `%s` parameter — zero f-strings or `%`/`+` concatenation of data
- [ ] Every dynamic **identifier** goes through `sql.Identifier` **and** an allowlist (ideally a Pydantic `Literal` at the route)
- [ ] Owner-scoped tables: `WHERE … AND <owner_col> = %s` is present on read, update, and delete
- [ ] Missing-or-not-yours returns `NotFoundError`, not `ForbiddenError`
- [ ] `LIMIT` is present and bounded by the route schema
- [ ] `LIKE`/`ILIKE` terms are escaped and length-capped
- [ ] `SELECT *` results map to a `*Row` schema that a `*Response` schema narrows before leaving the service (see `fastapi-feature-slice` on schema tiers) — a new sensitive column must never auto-appear in an API response
- [ ] New tables have appropriate `UNIQUE`/`CHECK`/FK constraints in the migration
