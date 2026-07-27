import hashlib
import secrets
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
import structlog
from psycopg import AsyncConnection

from app.config import settings
from app.features.auth.repository import RefreshTokenRepository
from app.features.auth.schemas import TokenResponse
from app.features.users.repository import UserRepository
from app.shared.exceptions import ConflictError, UnauthorizedError

logger = structlog.get_logger()

# Verified when login hits an unknown email, so both failure paths cost one
# bcrypt check and response timing cannot reveal whether the account exists.
_DUMMY_HASH = bcrypt.hashpw(secrets.token_bytes(16), bcrypt.gensalt()).decode()


class AuthService:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn
        self._user_repo = UserRepository(conn)
        self._token_repo = RefreshTokenRepository(conn)

    async def register(self, email: str, full_name: str, password: str) -> TokenResponse:
        hashed = _hash_password(password)
        async with self._conn.transaction():
            if await self._user_repo.find_by_email(email):
                raise ConflictError(f"An account with email '{email}' already exists")
            user = await self._user_repo.create(email, full_name, hashed)
            return await self._issue_tokens(str(user.id))

    async def login(self, email: str, password: str) -> TokenResponse:
        user = await self._user_repo.find_by_email(email)
        valid = _verify_password(password, user.hashed_password if user else _DUMMY_HASH)
        if not user or not valid:
            raise UnauthorizedError("Invalid email or password")
        async with self._conn.transaction():
            return await self._issue_tokens(str(user.id))

    async def refresh(self, refresh_token: str) -> TokenResponse:
        token_hash = _hash_token(refresh_token)
        async with self._conn.transaction():
            stored = await self._token_repo.find_by_hash(token_hash)
            if not stored or stored["expires_at"] < datetime.now(UTC):
                raise UnauthorizedError("Invalid or expired refresh token")
            user = await self._user_repo.find_by_id(stored["user_id"])
            if not user or not user.is_active:
                raise UnauthorizedError("Invalid or expired refresh token")
            await self._token_repo.revoke(token_hash)
            return await self._issue_tokens(str(user.id))

    async def logout(self, refresh_token: str) -> None:
        # Idempotent: revoking an unknown or already-revoked token is a no-op.
        await self._token_repo.revoke(_hash_token(refresh_token))

    async def decode_access_token(self, token: str) -> str:
        try:
            payload = jwt.decode(
                token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
            )
        except jwt.InvalidTokenError:
            raise UnauthorizedError("Invalid or expired token") from None
        user_id = payload.get("sub")
        if not isinstance(user_id, str) or not user_id or payload.get("type") != "access":
            raise UnauthorizedError("Invalid token")
        return user_id

    async def _issue_tokens(self, user_id: str) -> TokenResponse:
        await self._token_repo.delete_expired_for_user(user_id)
        access_token = _create_access_token(user_id)
        refresh_token, token_hash = _create_refresh_token()
        expires_at = datetime.now(UTC) + timedelta(days=settings.jwt_refresh_token_expire_days)
        await self._token_repo.create(user_id, token_hash, expires_at)
        return TokenResponse(access_token=access_token, refresh_token=refresh_token)


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def _verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:
        return False


def _create_access_token(user_id: str) -> str:
    expire = datetime.now(UTC) + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    payload = {"sub": user_id, "exp": expire, "type": "access"}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def _create_refresh_token() -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    return token, _hash_token(token)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
