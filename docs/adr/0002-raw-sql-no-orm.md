# ADR 0002 — Raw SQL, No ORM

**Date:** 2026-07-27
**Status:** Accepted

## Context

The template needs a data-access strategy that is explicit, testable, and teachable.
An ORM provides convenience at the cost of opacity (hidden queries, magic relationships,
migration coupling).

## Decision

All SQL lives in repository methods as explicit parameterized strings.
Rows are mapped to Pydantic models via `model_validate(dict(row))`.
No SQLAlchemy, no Tortoise, no SQLModel.

## Rationale

- **Explicitness.** Every query is visible in the repository; no generated SQL to debug.
- **Safety.** `%s` placeholders via psycopg3 eliminate injection by construction.
- **Performance.** No ORM overhead; connection pooling at the driver level.
- **Teachability.** New engineers read the SQL and understand the schema directly.
- **Template fitness.** A template should show the pattern clearly, not hide it.

## Constraints

- The `update()` method in `UserRepository` builds a dynamic SET clause from
  Pydantic `model_dump()` keys. Keys are bounded by the Pydantic schema, so they
  cannot contain user-controlled column names. If a future method takes column names
  from outside a Pydantic model, it MUST use an allowlist.

## Consequences

- More verbose repository methods — acceptable given the explicitness benefit.
- Schema changes require manual SQL in migrations and model updates.
- No lazy loading, no relationship traversal — forces deliberate query design.
