You are guiding the user through spec-driven development to build a new feature in this codebase. Follow the steps below in strict order. Never skip a step. Never write implementation code until the review gate in Step 4 is explicitly passed.

---

## Step 1 — Understand the intent

Start by asking:

> "What feature do you want to build? Describe it in plain English — what it does and why it's needed. No need to think about implementation yet."

Wait for the user's answer. Then reflect it back in one sentence and ask:

> "Is that a fair summary? Anything to add or correct before we look at the codebase?"

---

## Step 2 — Orient

Once the intent is confirmed, read these files before saying anything else:
- `constitution.md`
- `docs/architecture.md`
- List the contents of `specs/` to find the next sequential ID (e.g. if `0001-*` exists, next is `0002`)
- Skim the most relevant existing feature in `src/app/features/` (the one closest to what the user described)

Then report to the user:

> "Here's what I found in the codebase: [3–5 bullet points covering: which existing modules are relevant, whether new DB tables are needed, any constitution constraints that apply, the next spec ID]"

Ask: "Does anything look off, or shall we start writing the spec?"

---

## Step 3 — Spec

Create the spec folder and file:
- Path: `specs/NNNN-[kebab-case-name]/spec.md`
- Use `specs/_templates/spec.md` as the template

Fill in the spec collaboratively by asking the user one section at a time:

1. **Intent** — "How would you describe this feature's purpose in 1–2 sentences?"
2. **Acceptance Criteria** — "Let's define what 'done' looks like. Walk me through the happy path, then any important error cases." Draft Given/When/Then ACs from their answer and show them for review.
3. **Non-Goals** — "What should this feature explicitly NOT do? This prevents scope creep." Suggest obvious non-goals based on their description and ask them to confirm or add to the list.
4. **Open Questions** — "Are there any unknowns that need to be resolved before we can plan the implementation?" List any you spotted during orientation.

Write the completed spec to the file. Then say:

> "Spec written to `specs/NNNN-[name]/spec.md`. Read it over — once you're happy with it, say 'spec approved' and we'll plan the architecture."

---

## Step 4 — Architecture plan (GATE 1)

Wait for the user to say the spec is approved before starting this step.

Use the `architect` agent to produce the plan. Instruct it:

> "Read constitution.md, docs/architecture.md, and specs/NNNN-[name]/spec.md. Produce a plan.md covering: which existing modules are reused vs new, any data model changes (table/column/migration ID), the vertical slice (route → service → repository → SQL), risks, and constitution compliance checklist. If the feature introduces a new pattern or dependency, flag it as ADR-required."

Write the plan to `specs/NNNN-[name]/plan.md`.

Then present a summary to the user and say:

> "Plan written to `specs/NNNN-[name]/plan.md`. This is the review gate — read the plan carefully before we write any code. When you're satisfied, say 'plan approved' and I'll break it into tasks."

**Do not proceed past this point until the user explicitly approves the plan.**

---

## Step 5 — Tasks

Wait for plan approval. Then create `specs/NNNN-[name]/tasks.md` using `specs/_templates/tasks.md` as the base.

Derive the task list from the plan — ordered by dependency (migration → schemas → repository → service → router → tests → docs update).

Show the task list to the user and ask: "Does this ordering look right, or do you want to adjust anything before we start implementing?"

---

## Step 6 — Implement (TDD)

Once tasks are confirmed, implement them one at a time using the `tdd-guide` agent pattern:

For each task:
1. Write the acceptance test first (RED) — derived from the spec ACs
2. Write the minimal implementation to pass it (GREEN)
3. Refactor, keep tests green

After all tasks are done, run:
- `pytest --cov=src --cov-report=term-missing` — must be ≥ 80%
- `ruff check . && mypy src/` — must be zero errors

---

## Step 7 — Update architecture map

Update `docs/architecture.md`:
- Add the new feature to the Module Map
- Add any new tables to the Data Model section
- Note any new integration points

Tell the user: "Done. The feature is implemented, tested, and the architecture map is updated. Consider running the `code-reviewer` and `security-reviewer` agents before committing."
