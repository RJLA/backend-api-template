"""
Integration tests for the users feature.
Derived from specs/0001-auth-user-crud/spec.md acceptance criteria.
"""

from httpx import AsyncClient

REGISTER_URL = "/auth/register"
ME_URL = "/users/me"
USERS_URL = "/users"

PAYLOAD = {
    "email": "user@example.com",
    "password": "securepassword123",
    "full_name": "Demo User",
}


async def _register_and_token(client: AsyncClient, payload: dict = PAYLOAD) -> str:
    resp = await client.post(REGISTER_URL, json=payload)
    return resp.json()["data"]["access_token"]


# --- AC-4: Get current user ---


async def test_get_me_returns_own_profile(client: AsyncClient) -> None:
    token = await _register_and_token(client)
    response = await client.get(ME_URL, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["email"] == PAYLOAD["email"]
    assert "hashed_password" not in body["data"]


async def test_get_me_without_token_returns_403(client: AsyncClient) -> None:
    response = await client.get(ME_URL)
    assert response.status_code == 403


async def test_get_me_with_invalid_token_returns_403(client: AsyncClient) -> None:
    response = await client.get(ME_URL, headers={"Authorization": "Bearer invalid.token"})
    assert response.status_code == 403


# --- AC-5: List users ---


async def test_list_users_returns_paginated_response(client: AsyncClient) -> None:
    token = await _register_and_token(client)
    response = await client.get(USERS_URL, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert isinstance(body["data"], list)
    assert "total" in body
    assert "page" in body
    assert "limit" in body


async def test_list_users_pagination(client: AsyncClient) -> None:
    token = await _register_and_token(client)
    response = await client.get(
        USERS_URL, params={"page": 1, "limit": 5}, headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json()["limit"] == 5


# --- AC-6: Update own profile ---


async def test_update_own_profile(client: AsyncClient) -> None:
    token = await _register_and_token(client)
    me = await client.get(ME_URL, headers={"Authorization": f"Bearer {token}"})
    user_id = me.json()["data"]["id"]

    response = await client.patch(
        f"{USERS_URL}/{user_id}",
        json={"full_name": "Updated Name"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["full_name"] == "Updated Name"


async def test_update_another_users_profile_returns_403(client: AsyncClient) -> None:
    token_a = await _register_and_token(client)
    token_b = await _register_and_token(client, {**PAYLOAD, "email": "other@example.com"})

    me_b = await client.get(ME_URL, headers={"Authorization": f"Bearer {token_b}"})
    user_b_id = me_b.json()["data"]["id"]

    response = await client.patch(
        f"{USERS_URL}/{user_b_id}",
        json={"full_name": "Hijacked Name"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert response.status_code == 403


async def test_update_email_to_taken_email_returns_409(client: AsyncClient) -> None:
    token = await _register_and_token(client)
    await _register_and_token(client, {**PAYLOAD, "email": "taken@example.com"})

    me = await client.get(ME_URL, headers={"Authorization": f"Bearer {token}"})
    user_id = me.json()["data"]["id"]

    response = await client.patch(
        f"{USERS_URL}/{user_id}",
        json={"email": "taken@example.com"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 409
    assert response.json()["success"] is False
