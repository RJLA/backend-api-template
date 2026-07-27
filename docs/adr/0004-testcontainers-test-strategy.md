# ADR 0004 — Testcontainers for Integration Test Database

**Date:** 2026-07-27
**Status:** Accepted

## Context

The constitution forbids mocking the database layer.
Integration tests must hit a real Postgres instance.
We need a strategy that works locally and in CI without requiring a pre-configured DB.

## Decision

Use **testcontainers-python** (`testcontainers[postgres]`) to spin up a throwaway
`postgres:16-alpine` container per test session.

- `conftest.py` starts the container once per session (session-scoped fixture).
- Migrations are applied via yoyo before any tests run.
- An `autouse` fixture truncates relevant tables between tests.
- The pool is session-scoped; the FastAPI `app.state.pool` is patched per test.

## Alternatives Considered

| Option | Reason not chosen |
|---|---|
| Shared local DB | Requires setup; tests can interfere with dev data |
| GitHub Actions postgres service | Works in CI but not locally without extra setup |
| Mock / in-memory DB | Violates constitution; masks real query errors |
| pytest-postgresql | Less flexible; Testcontainers is stack-agnostic |

## Consequences

- First test run pulls the Docker image (~50 MB, cached after first pull).
- Container startup adds ~3–5 s per session; amortised across all tests.
- Tests are environment-agnostic — work locally and in any Docker-capable CI.
- Docker must be running locally to run integration tests.
