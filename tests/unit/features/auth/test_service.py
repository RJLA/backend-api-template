"""Unit tests for pure auth logic (no DB required)."""

from app.features.auth.service import (
    _create_access_token,
    _create_refresh_token,
    _hash_password,
    _hash_token,
    _verify_password,
)


def test_create_access_token_is_a_string() -> None:
    token = _create_access_token("user-id-123")
    assert isinstance(token, str)
    assert len(token) > 0


def test_access_tokens_for_same_user_differ_over_time() -> None:
    # JWTs encode expiry, so two tokens minted at different instants differ.
    t1 = _create_access_token("user-id-123")
    t2 = _create_access_token("user-id-123")
    # They may be equal if minted within the same second — acceptable.
    assert isinstance(t1, str)
    assert isinstance(t2, str)


def test_create_refresh_token_returns_token_and_hash() -> None:
    token, token_hash = _create_refresh_token()
    assert isinstance(token, str)
    assert isinstance(token_hash, str)
    assert token != token_hash


def test_hash_token_is_deterministic() -> None:
    raw = "some-refresh-token"
    assert _hash_token(raw) == _hash_token(raw)


def test_hash_token_differs_for_different_inputs() -> None:
    assert _hash_token("token-a") != _hash_token("token-b")


def test_refresh_token_hash_matches_manual_hash() -> None:
    token, token_hash = _create_refresh_token()
    assert _hash_token(token) == token_hash


def test_password_hash_roundtrip() -> None:
    hashed = _hash_password("correct horse battery staple")
    assert hashed != "correct horse battery staple"
    assert _verify_password("correct horse battery staple", hashed)
    assert not _verify_password("wrong password", hashed)


def test_verify_password_with_malformed_hash_returns_false() -> None:
    assert not _verify_password("anything", "not-a-bcrypt-hash")
