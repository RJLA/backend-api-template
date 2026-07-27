import hashlib
import uuid
from datetime import datetime, timedelta, timezone

import structlog
from jose import JWTError, jwt
from passlib.context import CryptContext
from psycopg import AsyncConnection

from app.config import settings
from app.features.auth.repository import RefreshTokenRepository
from app.features.auth.schemas import TokenResponse
from app.features.users.repository import UserRepository
from app.shared.exceptions import ConflictError, UnauthorizedError

logger = structlog.get_logger()
_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class AuthService:
    def __init__(self, conn: AsyncConnection) -> None:  # type: ignore[type-arg]
        self._user_repo = UserRepository(conn)
        self._token_repo = RefreshTokenRepository(conn)

    async def register(self, email: str, full_name: str, password: str) -> TokenResponse:
        if await self._user_repo.find_by_email(email):
            raise ConflictError(f"An account with email '{email}' already exists")
        hashed = _pwd_context.hash(password)
        user = await self._user_repo.create(email, full_name, hashed)
        return await self._issue_tokens(str(user.id))

    async def login(self, email: str, password: str) -> TokenResponse:
        user = await self._user_repo.find_by_email(email)
        if not user or not _pwd_context.verify(password, user.hashed_password):
            raise UnauthorizedError("Invalid email or password")
        return await self._issue_tokens(str(user.id))

    async def refresh(self, refresh_token: str) -> TokenResponse:
        token_hash = _hash_token(refresh_token)
        stored = await self._token_repo.find_by_hash(token_hash)
        if not stored or stored["expires_at"] < datetime.now(timezone.utc):
            raise UnauthorizedError("Invalid or expired refresh token")
        user_id = str(stored["user_id"])
        await self._token_repo.revoke(token_hash)
        return await self._issue_tokens(user_id)

    async def decode_access_token(self, token: str) -> str:
        try:
            payload = jwt.decode(
                token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
            )
            user_id: str | None = payload.get("sub")
            if not user_id or payload.get("type") != "access":
                raise UnauthorizedError("Invalid token")
            return user_id
        except JWTError:
            raise UnauthorizedError("Invalid or expired token")

    async def _issue_tokens(self, user_id: str) -> TokenResponse:
        access_token = _create_access_token(user_id)
        refresh_token, token_hash = _create_refresh_token()
        expires_at = datetime.now(timezone.utc) + timedelta(
            days=settings.jwt_refresh_token_expire_days
        )
        await self._token_repo.create(user_id, token_hash, expires_at)
        return TokenResponse(access_token=access_token, refresh_token=refresh_token)


def _create_access_token(user_id: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.jwt_access_token_expire_minutes
    )
    payload = {"sub": user_id, "exp": expire, "type": "access"}
    return str(jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm))


def _create_refresh_token() -> tuple[str, str]:
    token = str(uuid.uuid4())
    return token, _hash_token(token)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
