"""SaaS Project & API Key Management Routes (Sub-Group 5)."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.saas.database import get_db_session
from app.saas.models import ApiKey, Organization, Project

router = APIRouter(prefix="/api/v1/projects", tags=["SaaS Control Plane"])


class ProjectCreateRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    org_id: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=120)
    monthly_budget_usd: float = Field(default=100.0, gt=0.0)
    rate_limit_rpm: int = Field(default=60, ge=1)


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, frozen=True)

    id: str
    org_id: str
    name: str
    monthly_budget_usd: float
    rate_limit_rpm: int
    created_at: datetime


class ApiKeyCreateRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str = Field(min_length=1, max_length=120)


class ApiKeyIssuedResponse(BaseModel):
    """Returned once upon key creation; plaintext key is never stored."""

    model_config = ConfigDict(frozen=True)

    id: str
    project_id: str
    name: str
    key_prefix: str
    plaintext_key: str


def hash_api_key(raw_key: str, pepper: str) -> str:
    """Compute salted/peppered SHA-256 hex digest of an API key."""
    return hashlib.sha256(f"{pepper}:{raw_key}".encode()).hexdigest()


@router.get("", response_model=list[ProjectResponse])
async def list_projects(
    db: AsyncSession = Depends(get_db_session),
) -> list[ProjectResponse]:
    """List all configured TokenShield projects."""
    result = await db.execute(select(Project).order_by(Project.created_at.desc()))
    projects = result.scalars().all()
    return [ProjectResponse.model_validate(p) for p in projects]


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreateRequest,
    db: AsyncSession = Depends(get_db_session),
) -> ProjectResponse:
    """Create a new isolated project under an existing organization."""
    org = await db.get(Organization, payload.org_id)
    if org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    project = Project(
        org_id=payload.org_id,
        name=payload.name,
        monthly_budget_usd=payload.monthly_budget_usd,
        rate_limit_rpm=payload.rate_limit_rpm,
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.post(
    "/{project_id}/keys",
    response_model=ApiKeyIssuedResponse,
    status_code=status.HTTP_201_CREATED,
)
async def issue_api_key(
    project_id: str,
    payload: ApiKeyCreateRequest,
    db: AsyncSession = Depends(get_db_session),
) -> ApiKeyIssuedResponse:
    """Issue a new API key; stores only key prefix and salted SHA-256 hash."""
    project = await db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    raw_key = f"ts_live_{secrets.token_urlsafe(32)}"
    key_prefix = raw_key[:14]
    settings = get_settings()
    key_hash = hash_api_key(raw_key, settings.api_key_pepper)

    api_key = ApiKey(
        project_id=project_id,
        name=payload.name,
        key_prefix=key_prefix,
        key_hash=key_hash,
        is_active=True,
    )
    db.add(api_key)
    await db.commit()
    await db.refresh(api_key)

    return ApiKeyIssuedResponse(
        id=api_key.id,
        project_id=api_key.project_id,
        name=api_key.name,
        key_prefix=api_key.key_prefix,
        plaintext_key=raw_key,
    )
