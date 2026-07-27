# CLAUDE.md

FastAPI backend template with spec-driven development (SDD).
Stack: FastAPI · psycopg3 async pools · PostgreSQL · raw SQL · yoyo-migrations.

---

## Commands

| Command | Purpose |
|---|---|
| `uvicorn app.main:app --reload` | Run dev server (from project root with `PYTHONPATH=src`) |
| `python scripts/migrate.py` | Apply pending migrations |
| `pytest` | Run all tests (Testcontainers spins up Postgres automatically) |
| `pytest --cov=src --cov-report=term-missing` | Tests with coverage |
| `ruff check . --fix` | Fix lint issues |
| `ruff format .` | Format code |
| `mypy src/` | Type check |
| `docker compose up` | Start app + Postgres in Docker |
| `docker compose up db` | Start only the database |

---

## Slash Commands (Claude-guided workflows)

Type these in Claude Code to get guided interactively — Claude will ask questions and walk you through each step.

| Command | What it does |
|---|---|
| `/new-feature` | Full SDD loop: orient → spec → architecture plan → review gate → tasks → TDD implementation → architecture map update |
| `/bug-fix` | Spec-driven bug fix: locate the governing spec → add missing AC → write failing test first → fix → regression guard |
| `/orient` | Codebase orientation before any work: maps relevant modules, constraints, and recommends the next step |

**Start here for any new work:** `/new-feature` or `/bug-fix` — Claude asks the first question.

---

## Architecture

See `docs/architecture.md` for the current system map.
See `constitution.md` for governing principles (non-negotiable).

**Layer order (strict, top-down only):**
```
Route → Service → Repository → Database
```

---

## Adding a Feature

See `docs/recipes/add-a-feature.md` for the full SDD loop.

Quick reference:
1. **Orient** — read `docs/architecture.md` + relevant existing feature (`src/app/features/users/`)
2. **Specify** — create `specs/NNNN-name/spec.md` (WHAT, not HOW)
3. **Architect** — `architect` agent produces `specs/NNNN-name/plan.md`
4. **Review gate** — human approves plan before any implementation
5. **Tasks** — create `specs/NNNN-name/tasks.md`
6. **Implement** — TDD, copy the `users` feature structure
7. **Update** — update `docs/architecture.md` in the same PR

---

## File Structure

```
src/app/
├── config.py                  Pydantic Settings (DATABASE_URL, JWT_*, etc.)
├── main.py                    App factory + lifespan + router registration
├── db/
│   ├── pool.py                open_pool / close_pool
│   └── dependencies.py        get_connection (FastAPI dependency)
├── shared/
│   ├── exceptions.py          AppError, NotFoundError, ConflictError, …
│   └── schemas.py             APIResponse[T], PaginatedAPIResponse[T]
├── middleware/
│   ├── error_handler.py       All errors → envelope (AppError, validation, HTTP, 500)
│   ├── rate_limit.py          slowapi limiter (auth endpoints, per-IP)
│   └── request_id.py          X-Request-ID + structured access log
├── logging/
│   └── __init__.py            configure_logging (structlog JSON)
└── features/
    ├── health/router.py        GET /health
    ├── auth/                   register · login · refresh · logout · get_current_user dep
    └── users/                  /users/me · list · get · patch (reference slice)

migrations/                    yoyo migration files (0001_*.py …)
scripts/migrate.py             Run migrations explicitly
specs/                         SDD artifacts: spec / plan / tasks per feature
docs/
  architecture.md              Live system map (update per PR)
  adr/                         Architecture decision records
  recipes/add-a-feature.md     Feature development recipe
```

---

## Skills (project-scoped, in `.claude/skills/`)

Claude loads these automatically when relevant. Read them directly when you want the reference.

| Skill | Covers |
|---|---|
| `fastapi-feature-slice` | Building a feature vertical slice: schema tiers, repository, service, router, registration |
| `psycopg3-async-patterns` | Writing repository methods: connections, cursors, row mapping, transactions, pagination |
| `sql-security` | SQL that's parameterized but still exploitable: IDOR/ownership predicates, dynamic identifiers, LIKE escaping, DB hardening |
| `fastapi-security` | App-layer security: schema-tier leaks, JWT/token handling, enumeration, rate limiting, error hygiene, dep scanning |

---

## Agents

| Agent | When to use |
|---|---|
| `architect` | Orienting on existing codebase; producing plan.md |
| `tdd-guide` | Implementing with test-first discipline |
| `code-reviewer` | After writing any code |
| `security-reviewer` | Before commits touching auth or data handling |
| `doc-updater` | Updating docs/architecture.md after a feature lands |

---

## Key Decisions

See `docs/adr/` for the full reasoning behind:
- `0001` — FastAPI + psycopg3 + Postgres stack
- `0002` — Raw SQL, no ORM
- `0003` — yoyo-migrations
- `0004` — Testcontainers for integration tests
- `0005` — Auth slice scope (what ships vs. what each project adds)
- `0006` — Autocommit + explicit transactions (no commit-after-response)
