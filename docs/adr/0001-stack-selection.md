# ADR 0001 — Stack Selection: FastAPI + psycopg3 + PostgreSQL

**Date:** 2026-07-27
**Status:** Accepted

## Context

We needed a Python async HTTP framework and database stack for a reusable backend template
that prioritises explicitness, performance, and suitability for spec-driven development.

## Decision

- **FastAPI** as the HTTP framework (async-first, Pydantic-native, automatic OpenAPI docs).
- **psycopg3** (`psycopg[binary,pool]`) as the database driver with `AsyncConnectionPool`
  for connection management.
- **PostgreSQL 16** as the database.
- **Raw SQL only** — no ORM (see ADR 0002).
- **yoyo-migrations** for schema migrations (see ADR 0003).

## Alternatives Considered

| Option | Reason not chosen |
|---|---|
| Django + Django ORM | Monolithic; ORM fights raw-SQL preference |
| SQLAlchemy 2.0 async | Adds ORM abstraction layer we explicitly want to avoid |
| asyncpg | Less ergonomic cursor API; psycopg3 is DB-API 2 compatible |
| Tortoise ORM | Async ORM — contradicts raw SQL decision |

## Consequences

- Queries are explicit and debuggable — no hidden N+1 or lazy-load surprises.
- More boilerplate per repository method; offset by the clear pattern in `UserRepository`.
- Pydantic v2 validates all request/response schemas and row → model mapping.
- OpenAPI docs auto-generated from route annotations.
