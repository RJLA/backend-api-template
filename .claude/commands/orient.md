You are helping the user orient on the current state of the codebase before planning any work. This is Step 0 of the SDD workflow and is mandatory for brownfield work.

Read the following files before responding:
- `constitution.md`
- `docs/architecture.md`
- List all files in `specs/` and `docs/adr/`
- List all features in `src/app/features/`

Then ask the user:

> "What are you trying to do? Describe the work in plain English — a new feature, a bug fix, a refactor, or something else."

Wait for their answer. Then produce an orientation report covering:

1. **Relevant existing modules** — which features/files in `src/app/features/` are closest to what they're planning
2. **Data model impact** — does their work touch existing tables, or will it need new ones?
3. **Constitution constraints** — any principles from `constitution.md` that are especially relevant to this work
4. **Related specs** — any existing specs in `specs/` that overlap or depend on this work
5. **Related ADRs** — any architectural decisions in `docs/adr/` that constrain the approach
6. **Recommended next step** — which command to use next (`/new-feature`, `/bug-fix`, or a direct approach for small work)

Keep the report to 5–8 bullet points. Be specific — reference actual file paths and function names.
