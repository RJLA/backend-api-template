# ADR 0005 — Auth Slice Scope

**Date:** 2026-07-27
**Status:** Accepted

## Context

The template ships a working auth feature as the reference slice, and every repo
cloned from it inherits that code verbatim. That forces a scope decision: which
auth capabilities belong in the template, and which are per-project features?
Without a recorded boundary, each clone drifts — some re-implement logout, some
ship without rate limiting, some stub a password-reset flow that needs email
infrastructure the template cannot assume.

## Decision

The template ships a **complete minimal token lifecycle** and nothing beyond it:

**In scope (shipped):**
- Register, login, refresh (rotating single-use refresh tokens), logout.
- Per-IP rate limiting on register/login/refresh via `slowapi`
  (`src/app/middleware/rate_limit.py`), configured by `AUTH_RATE_LIMIT`.
- Expired-refresh-token cleanup on every token issue.

**Out of scope (each project adds via `/new-feature` when needed):**
- Password change (must call `revoke_all_for_user` on success — the repository
  method already exists for this).
- Password reset and email verification — both require an email provider and
  product decisions (link expiry, delivery, UX) a template cannot pick well.
- Account deletion, MFA, OAuth/social login.

The out-of-scope items are listed in the pre-production checklist in
`.claude/skills/fastapi-security/SKILL.md` so they are a deliberate backlog,
not an oversight.

## Rationale

- **Logout is the missing half of rotation, not a feature.** Shipping revocable
  refresh tokens without an endpoint that revokes one means every clone
  re-implements it slightly differently — the exact drift a standard exists to
  prevent.
- **App-level rate limiting is imperfect but ships anyway.** In-memory counters
  are per-process and see the proxy IP behind a reverse proxy; the skill
  documents both caveats. Login brute-force friction is still worth one small
  dependency, and the global security rules require it.
- **Stub implementations are worse than absence.** A fake password-reset flow
  would get copied into production as-is.

## Consequences

- Every cloned repo starts with a closed token lifecycle and brute-force
  friction out of the box.
- Projects deploying multi-worker or multi-replica must move rate limiting to
  the proxy or a Redis-backed limiter (see skill §4).
- The pre-production checklist is the contract for what each project must add
  before going live.
