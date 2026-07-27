# Recipe: Add a Feature

The complete spec-driven loop for adding a feature to this codebase.
Follow every step in order. The review gate at step 3 is mandatory.

---

## Step 0 — Orient (brownfield only)

Before planning anything new, understand what already exists.

```bash
# Read the current terrain
cat docs/architecture.md

# Find the most relevant existing feature to use as a reference
ls src/app/features/

# Check ADRs for decisions that constrain your approach
ls docs/adr/
```

Use the `architect` agent (read-only) for a structured orientation:

> "Read docs/architecture.md, constitution.md, and the users feature. I want to add
> [feature X]. Identify: which existing modules it touches, whether it needs new tables,
> and any constraints from the constitution."

---

## Step 1 — Specify

Create the spec folder and write the spec BEFORE any planning or coding.

```bash
# Pick the next sequential number
mkdir specs/NNNN-feature-name
```

Use `specs/_templates/spec.md` as the starting point.
Fill in: intent, acceptance criteria (Given/When/Then), non-goals, open questions.

**The spec answers WHAT, not HOW.**

---

## Step 2 — Architect (plan.md)

Use the `architect` agent to produce a technical plan for the feature.

> "Read constitution.md, docs/architecture.md, and specs/NNNN-feature-name/spec.md.
> Produce a plan.md that covers: which existing modules are reused vs new,
> data model changes (new tables/columns + migration ID), the vertical slice
> (route → service → repository → SQL), and any risks or constitution constraints."

Save the output as `specs/NNNN-feature-name/plan.md`.

If the plan introduces a new pattern, dependency, or deviation from prior decisions,
also create a new ADR: `docs/adr/NNNN-decision-title.md`.

---

## Step 3 — Review Gate (human)

**STOP. Do not write a single line of implementation until this gate is passed.**

Review `specs/NNNN-feature-name/plan.md`:
- Does it comply with the constitution?
- Does the data model change make sense?
- Are the acceptance criteria from spec.md fully covered by the plan?
- Is anything over-engineered for what the spec asks for?

Approve by leaving a comment in the file or merging a spec-only PR.

---

## Step 4 — Tasks

Decompose the approved plan into ordered, testable implementation units.
Use `specs/_templates/tasks.md` as the starting point.

Each task should be independently completable and verifiable.
Order by dependency (migration before repository, repository before service, etc.).

---

## Step 5 — Implement (TDD)

Follow the RED → GREEN → REFACTOR cycle for each task.

### Vertical slice pattern (copy from users feature)

```
src/app/features/<name>/
├── __init__.py
├── schemas.py      # request/response Pydantic models + DB row model
├── repository.py   # SQL queries (parameterized only, returns row models)
├── service.py      # business logic (calls repository, raises domain errors)
└── router.py       # FastAPI routes (calls service, returns APIResponse)
```

### TDD cycle

1. Write the acceptance test (RED) — derived from spec.md AC.
2. Write the minimal implementation to pass it (GREEN).
3. Refactor (keep tests green).
4. Verify coverage: `pytest --cov=src --cov-report=term-missing`.

### Registration

Add the new router to `src/app/main.py`:

```python
from app.features.<name>.router import router as <name>_router
app.include_router(<name>_router, prefix="/<name>", tags=["<name>"])
```

### Migration (if needed)

Add `migrations/NNNN_description.py` with apply + rollback steps.
Apply: `python scripts/migrate.py`.

---

## Step 6 — Update

After the feature is merged, update the architecture map.

```bash
# Edit docs/architecture.md
# - Add the new module to the Module Map
# - Add any new tables to the Data Model section
# - Note any new integration points
```

**This step is required in the same PR as the implementation.**
The map must never lag the terrain.

---

## Quick Reference

| Step | Agent | Output |
|---|---|---|
| 0. Orient | `architect` (read-only) | Understanding of impact surface |
| 1. Specify | — | `specs/NNNN/spec.md` |
| 2. Architect | `architect` | `specs/NNNN/plan.md` [+ ADR] |
| 3. Review gate | human | Approval |
| 4. Tasks | `tdd-guide` | `specs/NNNN/tasks.md` |
| 5. Implement | `tdd-guide` + `code-reviewer` | Feature code + tests |
| 6. Update | `doc-updater` | Updated `docs/architecture.md` |
