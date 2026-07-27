"""Every response — including framework-generated errors — uses the standard envelope."""

from httpx import AsyncClient


async def test_unknown_route_returns_envelope(client: AsyncClient) -> None:
    response = await client.get("/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["data"] is None
    assert isinstance(body["error"], str)


async def test_validation_error_returns_envelope(client: AsyncClient) -> None:
    response = await client.post("/auth/register", json={"email": "not-an-email"})
    assert response.status_code == 422
    body = response.json()
    assert body["success"] is False
    assert "email" in body["error"]


async def test_missing_bearer_token_returns_envelope(client: AsyncClient) -> None:
    response = await client.get("/users/me")
    assert response.status_code == 403
    assert response.json()["success"] is False


async def test_responses_carry_request_id_header(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.headers.get("x-request-id")


async def test_client_supplied_request_id_is_echoed(client: AsyncClient) -> None:
    response = await client.get("/health", headers={"X-Request-ID": "trace-123"})
    assert response.headers["x-request-id"] == "trace-123"
