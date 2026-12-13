"""Idempotent development seed script for TokenShield PostgreSQL schema (Sub-Group 5)."""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.saas.database import DatabaseManager, get_db_manager
from app.saas.models import Organization, Project

logger = logging.getLogger(__name__)

DEFAULT_ORG_ID = "dev-org"
DEFAULT_ORG_SLUG = "dev-org"
DEFAULT_ORG_NAME = "TokenShield Dev Organization"
DEFAULT_PROJECT_ID = "dev-project"
DEFAULT_PROJECT_NAME = "dev-project"


async def seed_defaults(session: AsyncSession) -> tuple[Organization, Project]:
    """Ensure default development Organization and Project exist idempotently."""
    org = await session.scalar(select(Organization).where(Organization.slug == DEFAULT_ORG_SLUG))
    if org is None:
        org = Organization(
            id=DEFAULT_ORG_ID,
            name=DEFAULT_ORG_NAME,
            slug=DEFAULT_ORG_SLUG,
        )
        session.add(org)
        await session.flush()

    project = await session.scalar(
        select(Project).where(Project.org_id == org.id, Project.name == DEFAULT_PROJECT_NAME)
    )
    if project is None:
        project = Project(
            id=DEFAULT_PROJECT_ID,
            org_id=org.id,
            name=DEFAULT_PROJECT_NAME,
            monthly_budget_usd=100.0,
            rate_limit_rpm=60,
        )
        session.add(project)

    await session.commit()
    await session.refresh(org)
    await session.refresh(project)
    return org, project


async def run_seed(db_manager: DatabaseManager | None = None) -> tuple[Organization, Project]:
    """Run idempotent seeding using the configured async DatabaseManager."""
    manager = db_manager or get_db_manager()
    async with manager.session_factory() as session:
        return await seed_defaults(session)


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    org, project = asyncio.run(run_seed())
    logger.info("Seeded dev org=%s and project=%s", org.id, project.id)


if __name__ == "__main__":
    main()
