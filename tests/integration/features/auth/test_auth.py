"""
Integration tests for the auth feature.
Derived from specs/0001-auth-user-crud/spec.md acceptance criteria.
"""
import pytest
from httpx import AsyncClient


REGISTER_URL = "/auth/register"
LOGIN_URL = "/auth/login"
REFRESH_URL = "/auth/refresh"

VALID_PAYLOAD = {
    "email": "test@example.com",
    "password": "securepassword123",
    "full_name": "Test User",
}


# --- AC-1: Registration ---


async def test_register_returns_tokens(client: AsyncClient) -> None:
    response = await client.post(REGISTER_URL, json=VALID_PAYLOAD)
    assert response.status_code == 201
    body = response.json()
    assert body["success"] is True
    assert "access_token" in body["data"]
    assert "refresh_token" in body["data"]
    assert body["data"]["token_type"] == "bearer"


async def test_register_duplicate_email_returns_409(client: AsyncClient) -> None:
    await client.post(REGISTER_URL, json=VALID_PAYLOAD)
    response = await client.post(REGISTER_URL, json=VALID_PAYLOAD)
    assert response.status_code == 409
    assert response.json()["success"] is False


async def test_register_short_password_returns_422(client: AsyncClient) -> None:
    response = await client.post(
        REGISTER_URL, json={**VALID_PAYLOAD, "password": "short"}
    )
    assert response.status_code == 422


async def test_register_invalid_email_returns_422(client: AsyncClient) -> None:
    response = await client.post(
        REGISTER_URL, json={**VALID_PAYLOAD, "email": "not-an-email"}
    )
    assert response.status_code == 422


# --- AC-2: Login ---


async def test_login_with_valid_credentials_returns_tokens(client: AsyncClient) -> None:
    await client.post(REGISTER_URL, json=VALID_PAYLOAD)
    response = await client.post(
        LOGIN_URL,
        json={"email": VALID_PAYLOAD["email"], "password": VALID_PAYLOAD["password"]},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert "access_token" in body["data"]


async def test_login_with_wrong_password_returns_401(client: AsyncClient) -> None:
    await client.post(REGISTER_URL, json=VALID_PAYLOAD)
    response = await client.post(
        LOGIN_URL, json={"email": VALID_PAYLOAD["email"], "password": "wrongpassword"}
    )
    assert response.status_code == 401


async def test_login_with_unknown_email_returns_401(client: AsyncClient) -> None:
    response = await client.post(
        LOGIN_URL, json={"email": "nobody@example.com", "password": "somepassword"}
    )
    assert response.status_code == 401


# --- AC-3: Token refresh ---


async def test_refresh_with_valid_token_returns_new_tokens(client: AsyncClient) -> None:
    reg = await client.post(REGISTER_URL, json=VALID_PAYLOAD)
    refresh_token = reg.json()["data"]["refresh_token"]

    response = await client.post(REFRESH_URL, json={"refresh_token": refresh_token})
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["refresh_token"] != refresh_token


async def test_refresh_token_is_single_use(client: AsyncClient) -> None:
    reg = await client.post(REGISTER_URL, json=VALID_PAYLOAD)
    refresh_token = reg.json()["data"]["refresh_token"]

    await client.post(REFRESH_URL, json={"refresh_token": refresh_token})
    response = await client.post(REFRESH_URL, json={"refresh_token": refresh_token})
    assert response.status_code == 401


async def test_refresh_with_invalid_token_returns_401(client: AsyncClient) -> None:
    response = await client.post(REFRESH_URL, json={"refresh_token": "not-a-real-token"})
    assert response.status_code == 401
