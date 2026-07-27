# backend-api-template

A production-ready FastAPI backend template with **spec-driven development (SDD)** baked in.

Clone this to start a new service, or use it as the reference pattern for features and bug fixes.

---

## Stack

| | |
|---|---|
| Framework | FastAPI |
| Database driver | psycopg3 async pools (raw SQL, no ORM) |
| Database | PostgreSQL 16 |
| Migrations | yoyo-migrations |
| Auth | JWT (PyJWT) + bcrypt · rotating refresh tokens · rate-limited (slowapi) |
| Config | pydantic-settings (env-based) |
| Logging | structlog (JSON) |
| Testing | pytest-asyncio + Testcontainers |
| Linting | Ruff + mypy |

---

## Quick Start

```bash
# 1. Copy environment config
cp .env.example .env
# Edit .env — set JWT_SECRET_KEY at minimum

# 2. Install dependencies
pip install -e ".[dev]"

# 3. Start Postgres (or use docker compose up db)
docker compose up db -d

# 4. Run migrations
python scripts/migrate.py

# 5. Start the dev server
PYTHONPATH=src uvicorn app.main:app --reload

# 6. Run tests (Testcontainers handles the DB automatically)
pytest
```

API docs available at `http://localhost:8000/docs` once the server is running.

---

## How Development Works Here

This template uses **spec-driven development** — every feature and bug fix follows the same structured loop before any code is written.

```
Orient → Specify → Architect → [Review Gate] → Tasks → Implement → Update
```

The review gate is a hard stop: no implementation until the architecture plan is approved.

### Claude Code commands

If you're using Claude Code, these slash commands guide you interactively:

| Command | Use it when |
|---|---|
| `/new-feature` | You want to add a new feature |
| `/bug-fix` | You found a bug to fix |
| `/orient` | You want to understand the codebase before deciding anything |

Type the command and Claude asks the first question.

### Doing it manually

See `docs/recipes/add-a-feature.md` for the step-by-step recipe without Claude Code.

---

## Project Structure

```
src/app/
├── config.py                  Environment-based config (Pydantic Settings)
├── main.py                    App factory + lifespan + router registration
├── db/                        Connection pool + FastAPI dependency
├── shared/                    APIResponse envelope, AppError hierarchy
├── middleware/                Global error → JSON handler
├── logging/                   structlog JSON setup
└── features/
    ├── health/                GET /health
    ├── auth/                  register · login · refresh · JWT dependency
    └── users/                 CRUD — reference vertical slice

migrations/                    yoyo migration files
scripts/migrate.py             Run migrations explicitly (never runs automatically)
specs/                         SDD artifacts per feature (spec / plan / tasks)
docs/
  architecture.md              Live system map — updated every PR
  adr/                         Architecture decision records
  recipes/add-a-feature.md     The full SDD recipe
constitution.md                Governing principles — read before writing anything
```

---

## Reference Feature

The `auth` + `users` features are the **reference vertical slice** — the pattern every new feature copies:

```
schemas.py    →  request/response Pydantic models + DB row model
repository.py →  parameterized SQL queries (psycopg3 AsyncConnection)
service.py    →  business logic (raises domain errors, calls repository)
router.py     →  FastAPI routes (calls service, returns APIResponse[T])
```

Their spec, plan, and tasks live in `specs/0001-auth-user-crud/` — the worked example of the SDD process.

---

## Architecture Decisions

Founding decisions are recorded in `docs/adr/`:

- `0001` — FastAPI + psycopg3 + Postgres
- `0002` — Raw SQL, no ORM
- `0003` — yoyo-migrations
- `0004` — Testcontainers for integration tests

Read `constitution.md` before any implementation. It governs everything.
