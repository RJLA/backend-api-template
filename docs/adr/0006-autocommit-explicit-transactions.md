# ADR 0006 — Autocommit + Explicit Transactions

**Date:** 2026-07-27
**Status:** Accepted (amends the Data Access section of `constitution.md`)

## Context

The pool originally handed out connections in psycopg's default transaction
mode: every statement joined one implicit transaction that committed when the
connection returned to the pool. But FastAPI runs yield-dependency teardown
**after the response is sent**. The failure mode: a client receives
`201 Created` with tokens, then the commit fails — the client holds tokens for
a user that does not exist.

## Decision

The pool opens connections with `autocommit=True`
(`src/app/db/pool.py`). Consequences of that mode:

- **Single-statement writes commit immediately**, inside the request, before
  the response is serialized.
- **Multi-statement writes that must be atomic** are wrapped explicitly in the
  service layer: `async with conn.transaction(): ...` — which also commits at
  block exit, still inside the request. See `AuthService.register/login/refresh`
  for the reference pattern.

## Rationale

- **Correctness over implicitness.** Commit-after-response is a silent
  correctness bug; no amount of documentation makes it safe.
- **This is the psycopg-recommended pattern** for request-scoped connections:
  autocommit for single statements, `transaction()` blocks for atomic groups.
- **Atomicity becomes visible.** A reader of the service layer sees exactly
  which operations form a transaction instead of relying on an invisible
  request-wide one.

## Consequences

- Services performing multiple dependent writes MUST wrap them in
  `async with conn.transaction()` — this is now a review-checklist item in
  `.claude/skills/psycopg3-async-patterns/SKILL.md`.
- A lone repository call no longer gets implicit rollback grouping with
  neighboring calls; if two calls must fail together, that is by definition a
  transaction and must be declared as one.
- The test pool mirrors the same kwargs so tests exercise production behavior.
