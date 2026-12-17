"""Salted SHA-256 API Key Authentication (Sub-Group 4, FR-SEC-01)."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from fastapi import HTTPException, status
from redis.exceptions import RedisError

from app.config import Settings, get_settings
from app.schemas.gateway import GatewayContext

if TYPE_CHECKING:
    from app.saas.database import DatabaseManager

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AuthRecord:
    """Verified API key metadata resolved from cache or PostgreSQL."""

    api_key_id: str
    project_id: str
    org_id: str
    key_prefix: str
    key_hash: str
    is_active: bool


KeyLookupFn = Callable[[str], Awaitable[AuthRecord | None]]


class AuthService:
    """Validates Bearer API keys using salted/peppered SHA-256 hashes (FR-SEC-01)."""

    def __init__(
        self,
        settings: Settings | None = None,
        db_manager: DatabaseManager | None = None,
        redis_client: Any | None = None,
        key_lookup: KeyLookupFn | None = None,
        cache_ttl_seconds: int = 300,
    ) -> None:
        self.settings = settings or get_settings()
        self._db_manager = db_manager
        self._redis_client = redis_client
        self._key_lookup = key_lookup
        self.cache_ttl_seconds = cache_ttl_seconds

    @staticmethod
    def hash_key(raw_key: str, pepper: str) -> str:
        """Compute deterministic salted/peppered SHA-256 hex digest."""
        return hashlib.sha256(f"{pepper}:{raw_key}".encode()).hexdigest()

    async def authenticate(
        self,
        authorization: str | None,
        ctx: GatewayContext,
    ) -> GatewayContext:
        """Authenticate incoming Bearer API key and populate tenant context.

        - When `authorization` is omitted and `allow_dev_passthrough_auth` is True,
          assigns the deterministic development tenant (`dev-org` / `dev-project`).
        - When `authorization` is supplied, validates `Bearer <token>` against
          Redis cache or PostgreSQL `api_keys` using constant-time `hmac.compare_digest`
          and rejects invalid/revoked keys with HTTP `401`.
        - Never logs plaintext API keys.
        """
        if not authorization:
            if self.settings.allow_dev_passthrough_auth:
                return ctx.model_copy(
                    update={
                        "org_id": "dev-org",
                        "project_id": "dev-project",
                        "api_key_id": None,
                    }
                )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing Authorization Bearer token",
            )

        scheme, _, token = authorization.partition(" ")
        raw_token = token.strip()
        if scheme.lower() != "bearer" or not raw_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Authorization header format; expected Bearer <key>",
            )

        key_hash = self.hash_key(raw_token, self.settings.api_key_pepper)
        record = await self._resolve_key(key_hash)
        if (
            record is None
            or not record.is_active
            or not hmac.compare_digest(record.key_hash, key_hash)
        ):
            prefix = raw_token[:8] if len(raw_token) >= 8 else "***"
            logger.warning("Rejected invalid or inactive API key (prefix=%s...)", prefix)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or inactive API key",
            )

        return ctx.model_copy(
            update={
                "org_id": record.org_id,
                "project_id": record.project_id,
                "api_key_id": record.api_key_id,
            }
        )

    async def _resolve_key(self, key_hash: str) -> AuthRecord | None:
        cached = await self._cache_get(key_hash)
        if cached is not None:
            return cached

        lookup = self._key_lookup or self._postgres_lookup
        try:
            record = await lookup(key_hash)
        except Exception as exc:
            logger.error("API key lookup error: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication store unavailable",
            ) from exc

        if record is not None and record.is_active:
            await self._cache_set(key_hash, record)
        return record

    async def _cache_get(self, key_hash: str) -> AuthRecord | None:
        if self._redis_client is None:
            return None
        try:
            raw = await self._redis_client.get(f"ts:auth:{key_hash}")
        except (RedisError, OSError) as exc:
            logger.debug("Auth Redis cache lookup failed: %s", exc)
            return None
        if raw is None:
            return None
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8")
        try:
            data = json.loads(raw)
            return AuthRecord(
                api_key_id=str(data["api_key_id"]),
                project_id=str(data["project_id"]),
                org_id=str(data["org_id"]),
                key_prefix=str(data["key_prefix"]),
                key_hash=str(data["key_hash"]),
                is_active=bool(data["is_active"]),
            )
        except (KeyError, TypeError, ValueError):
            return None

    async def _cache_set(self, key_hash: str, record: AuthRecord) -> None:
        if self._redis_client is None:
            return
        payload = json.dumps(
            {
                "api_key_id": record.api_key_id,
                "project_id": record.project_id,
                "org_id": record.org_id,
                "key_prefix": record.key_prefix,
                "key_hash": record.key_hash,
                "is_active": record.is_active,
            }
        )
        try:
            await self._redis_client.set(f"ts:auth:{key_hash}", payload, ex=self.cache_ttl_seconds)
        except (RedisError, OSError) as exc:
            logger.debug("Auth Redis cache store failed: %s", exc)

    async def _postgres_lookup(self, key_hash: str) -> AuthRecord | None:
        from sqlalchemy import select

        from app.saas.database import get_db_manager
        from app.saas.models import ApiKey, Project

        manager = self._db_manager or get_db_manager()
        async with manager.session_factory() as session:
            stmt = (
                select(ApiKey, Project.org_id)
                .join(Project, ApiKey.project_id == Project.id)
                .where(ApiKey.key_hash == key_hash)
            )
            row = (await session.execute(stmt)).first()
            if row is None:
                return None
            api_key, org_id = row
            record = AuthRecord(
                api_key_id=api_key.id,
                project_id=api_key.project_id,
                org_id=org_id,
                key_prefix=api_key.key_prefix,
                key_hash=api_key.key_hash,
                is_active=api_key.is_active,
            )
            if api_key.is_active:
                api_key.last_used_at = datetime.now(UTC)
                await session.commit()
            return record


__all__ = ["AuthRecord", "AuthService", "KeyLookupFn"]
