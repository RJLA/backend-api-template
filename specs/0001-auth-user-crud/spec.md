# Spec: Auth + User CRUD

**ID:** 0001
**Status:** implemented
**Author:** template
**Date:** 2026-07-27

---

## Intent

Provide the foundational auth and user management layer for the template.
Users must be able to register, log in, and receive JWT tokens.
Tokens must be refreshable and refresh tokens must be single-use (revocable).
Authenticated users can read and update their own profile; listing all users
requires authentication.

This feature is the **reference vertical slice** — new features should follow
the same file structure and testing patterns demonstrated here.

---

## Acceptance Criteria

### AC-1: Registration returns token pair

- **Given** a valid email, password (≥ 8 chars), and full name
- **When** `POST /auth/register` is called
- **Then** a 201 response with `{ success: true, data: { access_token, refresh_token, token_type } }`

### AC-2: Duplicate email is rejected

- **Given** an email already in use
- **When** `POST /auth/register` is called with that email
- **Then** a 409 response

### AC-3: Login with valid credentials returns token pair

- **Given** a registered user
- **When** `POST /auth/login` with correct email/password
- **Then** 200 with access + refresh tokens

### AC-4: Login with wrong credentials is rejected

- **Given** any registered or unregistered email
- **When** `POST /auth/login` with wrong password
- **Then** 401 response (no detail about which field is wrong)

### AC-5: Refresh token issues a new pair and invalidates the old

- **Given** a valid refresh token
- **When** `POST /auth/refresh`
- **Then** 200 with new access + refresh tokens; the old refresh token is revoked

### AC-6: Reused refresh token is rejected

- **Given** a refresh token already used once
- **When** `POST /auth/refresh` is called again with the same token
- **Then** 401 response

### AC-7: Authenticated user can retrieve their own profile

- **Given** a valid access token
- **When** `GET /users/me`
- **Then** 200 with user profile (no hashed_password in response)

### AC-8: Unauthenticated request to protected route is rejected

- **Given** no Authorization header (or invalid token)
- **When** any protected endpoint is called
- **Then** 403 response

### AC-9: Authenticated user can update their own profile

- **Given** a valid access token
- **When** `PATCH /users/{own_id}` with valid fields
- **Then** 200 with updated profile

### AC-10: User cannot update another user's profile

- **Given** user A's valid access token
- **When** `PATCH /users/{user_B_id}`
- **Then** 403 response

---

## Non-Goals

- Admin role / permissions system.
- Email verification.
- Password reset flow.
- OAuth / social login.
- Rate limiting (infra concern, not app-layer).

---

## Open Questions

None — all resolved during architecture planning.
