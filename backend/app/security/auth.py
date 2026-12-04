"""Salted SHA-256 API Key Authentication Interface (Sub-Group 4)."""

from __future__ import annotations

import hashlib

from fastapi import HTTPException, status

from app.config import Settings, get_settings
from app.schemas.gateway import GatewayContext


class AuthService:
    """Validates Bearer API keys using salted SHA-256 hashes (FR-SEC-01)."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @staticmethod
    def hash_key(raw_key: str, pepper: str) -> str:
        """Compute deterministic peppered SHA-256 hex digest."""
        return hashlib.sha256(f"{pepper}:{raw_key}".encode()).hexdigest()

    async def authenticate(
        self,
        authorization: str | None,
        ctx: GatewayContext,
    ) -> GatewayContext:
        """Authenticate incoming request and populate tenant/project context.

        Walking Skeleton behavior:
        - If `allow_dev_passthrough_auth` is True and no Bearer token is provided,
          assigns a deterministic development tenant (`org_id="dev-org"`, `project_id="dev-project"`).
        - If a Bearer token is supplied, computes its salted SHA-256 prefix/hash
          for downstream DB verification (to be wired by Sub-Group 4 + 5).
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
        if scheme.lower() != "bearer" or not token.strip():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Authorization header format; expected Bearer <key>",
            )

        _key_hash = self.hash_key(token.strip(), self.settings.api_key_pepper)
        # Stub: Sub-Group 4 will verify `_key_hash` against `api_keys` (Redis-cached + Postgres).
        return ctx.model_copy(
            update={
                "org_id": "dev-org",
                "project_id": "dev-project",
                "api_key_id": None,
            }
        )
