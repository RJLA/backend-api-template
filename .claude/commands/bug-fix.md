You are guiding the user through a spec-driven bug fix. In this workflow, a bug is treated as a spec violation — the fix becomes a permanent regression guard. Follow the steps in order. Never write the fix before a failing test exists.

---

## Step 1 — Understand the bug

Ask the user:

> "Describe the bug. What did you expect to happen, and what actually happened? Include any error messages, stack traces, or reproduction steps you have."

Wait for their answer. Then ask:

> "Can you reproduce it consistently? And do you have a sense of where in the codebase it lives — which feature or layer?"

---

## Step 2 — Orient and locate

Read `docs/architecture.md` to understand the relevant layer. Then:

1. Find the governing spec for the affected feature in `specs/` — ask the user which feature if unclear.
2. Read the spec's acceptance criteria.
3. Grep for the relevant code to locate the exact function/method where the bug lives.

Report to the user:

> "Here's what I found: [which spec governs this, which file/function is the likely source, which AC is being violated or is missing]. Does this match your understanding?"

---

## Step 3 — Amend the spec

A bug means a spec was incomplete. Add a new acceptance criterion to the governing `specs/NNNN-[name]/spec.md` that describes the correct behavior the bug violated.

Show the user the new AC and ask: "Does this AC correctly capture the expected behavior?"

---

## Step 4 — Write a failing test first

Before fixing anything, write a test that:
- Reproduces the bug exactly
- Fails against the current code (RED)
- Maps to the new AC added in Step 3

Run it to confirm it fails. Show the user the failure output.

> "Test is red. This is the regression guard — it will permanently prevent this bug from coming back."

---

## Step 5 — Fix

Now implement the minimal fix to make the test pass (GREEN). Do not refactor or change unrelated code.

Run the full test suite: `pytest --cov=src --cov-report=term-missing`

All existing tests must still pass. The new test must now pass.

---

## Step 6 — Verify and wrap up

Run `ruff check . && mypy src/` — zero errors.

Tell the user:

> "Bug fixed. The new AC in `specs/NNNN-[name]/spec.md` and its test in `tests/` are the permanent record of this fix. Consider running the `code-reviewer` agent before committing."
