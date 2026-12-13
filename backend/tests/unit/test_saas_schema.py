"""Unit tests for BCNF SaaS ORM schema, Alembic config, and idempotent seeding."""

from __future__ import annotations

from configparser import ConfigParser
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

from app.saas.models import (
    ApiKey,
    Base,
    CacheMetadata,
    CircuitBreakerEvent,
    Organization,
    Project,
    RequestLog,
)
from app.saas.seed import DEFAULT_ORG_ID, DEFAULT_PROJECT_ID, seed_defaults

BACKEND_DIR = Path(__file__).resolve().parents[2]


def test_bcnf_tables_and_foreign_keys_registered() -> None:
    expected_tables = {
        "organizations",
        "projects",
        "api_keys",
        "request_logs",
        "cache_metadata",
        "circuit_breaker_events",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))

    project_fks = {fk.column.table.name for fk in Project.__table__.foreign_keys}
    assert project_fks == {"organizations"}

    key_fks = {fk.column.table.name for fk in ApiKey.__table__.foreign_keys}
    assert key_fks == {"projects"}

    log_fks = {fk.column.table.name for fk in RequestLog.__table__.foreign_keys}
    assert log_fks == {"projects", "api_keys"}

    cache_fks = {fk.column.table.name for fk in CacheMetadata.__table__.foreign_keys}
    assert cache_fks == {"projects"}

    cb_fks = {fk.column.table.name for fk in CircuitBreakerEvent.__table__.foreign_keys}
    assert cb_fks == {"projects"}


def test_api_key_model_never_stores_plaintext_key() -> None:
    columns = set(ApiKey.__table__.columns.keys())
    assert {"key_prefix", "key_hash"}.issubset(columns)
    assert "plaintext_key" not in columns
    assert "raw_key" not in columns
    assert "api_key" not in columns
    assert ApiKey.__table__.c.key_hash.unique is True


def test_alembic_configuration_has_no_hardcoded_credentials_and_has_migration() -> None:
    ini_path = BACKEND_DIR / "alembic.ini"
    assert ini_path.exists()
    parser = ConfigParser()
    parser.read(ini_path, encoding="utf-8")
    assert parser.get("alembic", "sqlalchemy.url") == ""

    versions_dir = BACKEND_DIR / "alembic" / "versions"
    migrations = [p for p in versions_dir.glob("*.py") if p.name != "__init__.py"]
    assert len(migrations) >= 1


async def test_seed_defaults_creates_records_when_missing() -> None:
    session = MagicMock()
    session.scalar = AsyncMock(side_effect=[None, None])
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()

    org, project = await seed_defaults(session)

    assert org.id == DEFAULT_ORG_ID
    assert project.id == DEFAULT_PROJECT_ID
    assert project.org_id == org.id
    assert session.add.call_count == 2
    session.commit.assert_awaited_once()


async def test_seed_defaults_is_idempotent_when_records_exist() -> None:
    existing_org = Organization(id=DEFAULT_ORG_ID, name="TokenShield Dev Organization", slug="dev-org")
    existing_proj = Project(id=DEFAULT_PROJECT_ID, org_id=DEFAULT_ORG_ID, name="dev-project")

    session = MagicMock()
    session.scalar = AsyncMock(side_effect=[existing_org, existing_proj])
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()

    org, project = await seed_defaults(session)

    assert org is existing_org
    assert project is existing_proj
    session.add.assert_not_called()
    session.commit.assert_awaited_once()
