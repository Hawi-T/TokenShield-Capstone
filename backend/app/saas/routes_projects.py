"""SaaS Project & API Key Management Routes (Sub-Group 5, FR-SAAS-02)."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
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


class ProjectUpdateRequest(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str | None = Field(default=None, min_length=1, max_length=120)
    monthly_budget_usd: float | None = Field(default=None, gt=0.0)
    rate_limit_rpm: int | None = Field(default=None, ge=1)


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


class ApiKeySummaryResponse(BaseModel):
    """Safe API key metadata view exposing prefix and status only (never hash/plaintext)."""

    model_config = ConfigDict(from_attributes=True, frozen=True)

    id: str
    project_id: str
    name: str
    key_prefix: str
    is_active: bool
    created_at: datetime
    last_used_at: datetime | None


def hash_api_key(raw_key: str, pepper: str) -> str:
    """Compute salted/peppered SHA-256 hex digest of an API key."""
    return hashlib.sha256(f"{pepper}:{raw_key}".encode()).hexdigest()


@router.get("", response_model=list[ProjectResponse])
async def list_projects(
    org_id: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db_session),
) -> list[ProjectResponse]:
    """List configured TokenShield projects, optionally filtered by organization."""
    stmt = select(Project).order_by(Project.created_at.desc())
    if org_id is not None:
        stmt = stmt.where(Project.org_id == org_id)
    result = await db.execute(stmt)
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
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A project with this name already exists in the organization",
        ) from exc
    await db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: str,
    db: AsyncSession = Depends(get_db_session),
) -> ProjectResponse:
    """Retrieve a single project by ID."""
    project = await db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return ProjectResponse.model_validate(project)


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: str,
    payload: ProjectUpdateRequest,
    db: AsyncSession = Depends(get_db_session),
) -> ProjectResponse:
    """Update a project's name, monthly budget, or RPM limit."""
    project = await db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    if payload.name is not None:
        project.name = payload.name
    if payload.monthly_budget_usd is not None:
        project.monthly_budget_usd = payload.monthly_budget_usd
    if payload.rate_limit_rpm is not None:
        project.rate_limit_rpm = payload.rate_limit_rpm

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A project with this name already exists in the organization",
        ) from exc
    await db.refresh(project)
    return ProjectResponse.model_validate(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: str,
    db: AsyncSession = Depends(get_db_session),
) -> Response:
    """Delete a project and its cascading API keys/cache metadata."""
    project = await db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    await db.delete(project)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{project_id}/keys", response_model=list[ApiKeySummaryResponse])
async def list_api_keys(
    project_id: str,
    db: AsyncSession = Depends(get_db_session),
) -> list[ApiKeySummaryResponse]:
    """List API key metadata for a project without exposing hashes or secrets."""
    project = await db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    result = await db.execute(
        select(ApiKey)
        .where(ApiKey.project_id == project_id)
        .order_by(ApiKey.created_at.desc())
    )
    keys = result.scalars().all()
    return [ApiKeySummaryResponse.model_validate(k) for k in keys]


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


async def _revoke_key_impl(
    project_id: str,
    key_id: str,
    db: AsyncSession,
) -> ApiKeySummaryResponse:
    api_key = await db.get(ApiKey, key_id)
    if api_key is None or api_key.project_id != project_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found")

    api_key.is_active = False
    await db.commit()
    await db.refresh(api_key)
    return ApiKeySummaryResponse.model_validate(api_key)


@router.post("/{project_id}/keys/{key_id}/revoke", response_model=ApiKeySummaryResponse)
async def revoke_api_key(
    project_id: str,
    key_id: str,
    db: AsyncSession = Depends(get_db_session),
) -> ApiKeySummaryResponse:
    """Revoke an active API key so subsequent gateway calls receive HTTP 401."""
    return await _revoke_key_impl(project_id, key_id, db)


@router.delete("/{project_id}/keys/{key_id}", response_model=ApiKeySummaryResponse)
async def delete_api_key(
    project_id: str,
    key_id: str,
    db: AsyncSession = Depends(get_db_session),
) -> ApiKeySummaryResponse:
    """Deactivate an API key via DELETE while preserving RequestLog foreign-key audit history."""
    return await _revoke_key_impl(project_id, key_id, db)
