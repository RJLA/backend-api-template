# ADR 0003 — yoyo-migrations for Schema Management

**Date:** 2026-07-27
**Status:** Accepted

## Context

With no ORM, we need an explicit migration tool. Requirements:
- Raw SQL (or Python wrapping raw SQL).
- Rollback support.
- Minimal dependency surface.
- Not tied to any ORM.

## Decision

Use **yoyo-migrations** with Python migration files (`migrations/NNNN_description.py`).
Each file defines `steps` as a list of `step(apply=..., rollback=...)` calls.
Migrations are applied explicitly via `python scripts/migrate.py`, never automatically.

## Alternatives Considered

| Option | Reason not chosen |
|---|---|
| Alembic | Designed for SQLAlchemy; autogenerate requires ORM models |
| Flyway | JVM tool; adds non-Python dependency |
| Hand-rolled runner | Reinvents dependency tracking and locking |
| sqitch | Powerful but heavy for a template |

## Consequences

- Every migration must include a rollback step (enforced by constitution).
- yoyo tracks applied migrations in a `_yoyo_migration` table it manages.
- Sequential integer IDs (`0001_`, `0002_`, …) make ordering unambiguous.
- Running migrations in CI or production is explicit and auditable.
