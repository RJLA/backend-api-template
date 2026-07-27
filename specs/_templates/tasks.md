# Tasks: [Feature Name]

**Plan:** [link to plan.md]
**Status:** in-progress | completed

Tasks are ordered by dependency. Complete each before starting the next.

---

- [ ] **T1: Migration** — Add `migrations/NNNN_*.py` with apply + rollback. Run `python scripts/migrate.py`.
- [ ] **T2: Row model + schemas** — `src/app/features/<name>/schemas.py` — DB row model, request schema, response schema.
- [ ] **T3: Repository** — `src/app/features/<name>/repository.py` — SQL queries. Write unit/integration test stubs first.
- [ ] **T4: Service** — `src/app/features/<name>/service.py` — business logic. Write unit tests first.
- [ ] **T5: Router** — `src/app/features/<name>/router.py` — FastAPI routes. Register in `main.py`.
- [ ] **T6: Integration tests** — Derive from spec.md ACs. All ACs must have at least one test.
- [ ] **T7: Coverage check** — `pytest --cov=src --cov-report=term-missing`. Must be ≥ 80%.
- [ ] **T8: Lint + type check** — `ruff check . && mypy src/`. Zero errors.
- [ ] **T9: Update architecture.md** — Add new module to Module Map, new tables to Data Model.
