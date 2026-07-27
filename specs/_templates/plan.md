# Plan: [Feature Name]

**Spec:** [link to spec.md]
**Status:** draft | approved
**Architect:**
**Date:**

---

## Summary

One paragraph technical summary of the approach.

---

## Modules Affected

| Module | Change type | Notes |
|---|---|---|
| `src/app/features/<name>/` | new | Vertical slice |
| `src/app/main.py` | modified | Router registration |
| `migrations/NNNN_*.py` | new | Schema change (if applicable) |

---

## Data Model Changes

Describe new tables, columns, or indexes. Reference the migration ID.

```sql
-- migrations/NNNN_description.py
CREATE TABLE ...
```

---

## Vertical Slice

```
Route:       POST /endpoint  →  RequestSchema
Service:     FeatureService.method(args) → result
Repository:  FeatureRepository.find_*/create_*/update_* → RowModel
SQL:         SELECT/INSERT/UPDATE ... (parameterized)
```

---

## Reuse

List existing modules/utilities this feature will use rather than reimplement.

- `src/app/shared/exceptions.py` — `NotFoundError`, `ConflictError`, …
- `src/app/shared/schemas.py` — `APIResponse[T]`
- `src/app/features/auth/dependencies.py` — `get_current_user`

---

## Risks and Constitution Compliance

| Risk | Mitigation |
|---|---|
| … | … |

Constitution check:
- [ ] Raw SQL + parameterized queries only
- [ ] No layer imports from a layer above it
- [ ] Errors extend AppError, handled globally
- [ ] 80% coverage requirement met by acceptance tests

---

## ADR Required?

Yes / No. If yes, create `docs/adr/NNNN-title.md` before implementation.
Reason: [new pattern / new dependency / deviation from prior decisions]
