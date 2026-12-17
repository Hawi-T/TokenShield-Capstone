"""Integration tests for SaaS Project, API Key, and Analytics REST endpoints (FR-SAAS-02, FR-SAAS-03)."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from app.main import create_app
from app.saas.database import get_db_session
from app.saas.models import ApiKey, Organization, Project, RequestLog
from sqlalchemy.exc import IntegrityError


@dataclass
class _ScalarResult:
    items: list[Any]

    def all(self) -> list[Any]:
        return list(self.items)


class _ExecuteResult:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def scalars(self) -> _ScalarResult:
        return _ScalarResult(self._items)

    def all(self) -> list[Any]:
        return list(self._items)

    def one(self) -> Any:
        return self._items[0]


class _InMemoryAsyncSession:
    """Lightweight stateful AsyncSession test double for SaaS routes."""

    def __init__(self) -> None:
        self.orgs: dict[str, Organization] = {
            "org-1": Organization(
                id="org-1",
                name="TokenShield Org",
                slug="tokenshield-org",
                created_at=datetime.now(UTC),
            )
        }
        self.projects: dict[str, Project] = {}
        self.api_keys: dict[str, ApiKey] = {}
        self.request_logs: list[RequestLog] = []
        self._pending: list[Any] = []
        self._deleted: list[Any] = []

    def add(self, obj: Any) -> None:
        self._pending.append(obj)

    async def delete(self, obj: Any) -> None:
        self._deleted.append(obj)

    async def get(self, model: type[Any], ident: str) -> Any | None:
        if model is Organization:
            return self.orgs.get(ident)
        if model is Project:
            return self.projects.get(ident)
        if model is ApiKey:
            return self.api_keys.get(ident)
        return None

    async def commit(self) -> None:
        now = datetime.now(UTC)
        for obj in self._pending:
            if isinstance(obj, Project):
                duplicate = any(
                    p.org_id == obj.org_id and p.name == obj.name and p.id != obj.id
                    for p in self.projects.values()
                )
                if duplicate:
                    raise IntegrityError("duplicate project", params=None, orig=Exception("unique"))
                if not obj.id:
                    obj.id = str(uuid.uuid4())
                if not obj.created_at:
                    obj.created_at = now
                self.projects[obj.id] = obj
            elif isinstance(obj, ApiKey):
                if not obj.id:
                    obj.id = str(uuid.uuid4())
                if not obj.created_at:
                    obj.created_at = now
                self.api_keys[obj.id] = obj
            elif isinstance(obj, RequestLog):
                if not obj.id:
                    obj.id = str(uuid.uuid4())
                if not obj.created_at:
                    obj.created_at = now
                self.request_logs.append(obj)

        for project in self.projects.values():
            duplicate = any(
                p.org_id == project.org_id and p.name == project.name and p.id != project.id
                for p in self.projects.values()
            )
            if duplicate:
                raise IntegrityError("duplicate project", params=None, orig=Exception("unique"))

        for obj in self._deleted:
            if isinstance(obj, Project):
                self.projects.pop(obj.id, None)
                for key_id in [k for k, v in self.api_keys.items() if v.project_id == obj.id]:
                    self.api_keys.pop(key_id, None)

        self._pending.clear()
        self._deleted.clear()

    async def rollback(self) -> None:
        self._pending.clear()
        self._deleted.clear()

    async def refresh(self, obj: Any) -> None:
        _ = obj

    async def execute(self, stmt: Any) -> _ExecuteResult:
        sql_text = str(stmt)
        params = stmt.compile().params

        if "FROM projects" in sql_text:
            items = list(self.projects.values())
            for val in params.values():
                items = [p for p in items if p.org_id == val]
            items.sort(key=lambda p: p.created_at, reverse=True)
            return _ExecuteResult(items)

        if "FROM api_keys" in sql_text:
            items = list(self.api_keys.values())
            for val in params.values():
                items = [k for k in items if k.project_id == val]
            items.sort(key=lambda k: k.created_at, reverse=True)
            return _ExecuteResult(items)

        if "FROM request_logs" in sql_text:
            logs = self._filter_logs(sql_text, params)
            if "count(request_logs.id) AS total_requests" in sql_text:
                total = len(logs)
                hits = sum(1 for row in logs if row.cache_hit)
                tokens = sum(row.total_tokens for row in logs)
                cost = sum(row.cost_usd for row in logs)
                saved = sum(row.saved_usd for row in logs)
                avg_lat = (sum(row.latency_ms for row in logs) / total) if total else 0.0
                blocked = sum(1 for row in logs if row.blocked_reason is not None)

                @dataclass
                class _SummaryRow:
                    total_requests: int = total
                    cache_hits: int = hits
                    total_tokens: int = tokens
                    total_cost_usd: float = cost
                    total_saved_usd: float = saved
                    avg_latency_ms: float = avg_lat
                    blocked_requests: int = blocked

                return _ExecuteResult([_SummaryRow()])

            if "GROUP BY request_logs.blocked_reason" in sql_text:
                counts: dict[str, int] = {}
                for row in logs:
                    if row.blocked_reason is not None:
                        counts[row.blocked_reason] = counts.get(row.blocked_reason, 0) + 1

                @dataclass
                class _BlockedRow:
                    blocked_reason: str
                    count: int

                rows = [
                    _BlockedRow(blocked_reason=reason, count=cnt)
                    for reason, cnt in sorted(counts.items(), key=lambda kv: kv[1], reverse=True)
                ]
                return _ExecuteResult(rows)

            if "GROUP BY request_logs.provider_used, request_logs.model" in sql_text:
                grouped: dict[tuple[str, str], list[RequestLog]] = {}
                for row in logs:
                    grouped.setdefault((row.provider_used, row.model), []).append(row)

                @dataclass
                class _ProviderRow:
                    provider_used: str
                    model: str
                    requests: int
                    total_tokens: int
                    cost_usd: float
                    saved_usd: float
                    avg_latency_ms: float

                rows = [
                    _ProviderRow(
                        provider_used=prov,
                        model=model,
                        requests=len(items),
                        total_tokens=sum(i.total_tokens for i in items),
                        cost_usd=sum(i.cost_usd for i in items),
                        saved_usd=sum(i.saved_usd for i in items),
                        avg_latency_ms=sum(i.latency_ms for i in items) / len(items),
                    )
                    for (prov, model), items in sorted(
                        grouped.items(), key=lambda kv: len(kv[1]), reverse=True
                    )
                ]
                return _ExecuteResult(rows)

            logs.sort(key=lambda r: r.created_at)
            return _ExecuteResult(logs)

        return _ExecuteResult([])

    def _filter_logs(self, sql_text: str, params: dict[str, Any]) -> list[RequestLog]:
        logs = list(self.request_logs)
        where_sql = sql_text.split("WHERE", 1)[1] if "WHERE" in sql_text else ""
        for key, val in params.items():
            if "project_id" in key:
                logs = [r for r in logs if r.project_id == val]
            elif "created_at" in key and isinstance(val, datetime):
                logs = [r for r in logs if r.created_at >= val]
        if "blocked_reason IS NOT NULL" in where_sql:
            logs = [r for r in logs if r.blocked_reason is not None]
        return logs


@pytest.fixture
def saas_client() -> tuple[_InMemoryAsyncSession, httpx.AsyncClient]:
    session = _InMemoryAsyncSession()
    app = create_app()

    async def _override_db() -> AsyncGenerator[_InMemoryAsyncSession, None]:
        yield session

    app.dependency_overrides[get_db_session] = _override_db
    transport = httpx.ASGITransport(app=app)
    client = httpx.AsyncClient(transport=transport, base_url="http://test")
    return session, client


async def test_project_crud_and_api_key_lifecycle(
    saas_client: tuple[_InMemoryAsyncSession, httpx.AsyncClient],
) -> None:
    session, client = saas_client
    async with client:
        # Missing organization -> 404
        missing_org = await client.post(
            "/api/v1/projects",
            json={"org_id": "nope", "name": "alpha"},
        )
        assert missing_org.status_code == 404

        # Create two projects
        created = await client.post(
            "/api/v1/projects",
            json={
                "org_id": "org-1",
                "name": "alpha",
                "monthly_budget_usd": 250.0,
                "rate_limit_rpm": 120,
            },
        )
        assert created.status_code == 201
        project_id = created.json()["id"]

        # Duplicate name in same org -> 409 Conflict
        dup = await client.post(
            "/api/v1/projects",
            json={"org_id": "org-1", "name": "alpha"},
        )
        assert dup.status_code == 409

        # List, Get, Patch
        listed = await client.get("/api/v1/projects", params={"org_id": "org-1"})
        assert listed.status_code == 200
        assert len(listed.json()) == 1

        fetched = await client.get(f"/api/v1/projects/{project_id}")
        assert fetched.status_code == 200
        assert fetched.json()["name"] == "alpha"

        patched = await client.patch(
            f"/api/v1/projects/{project_id}",
            json={"name": "alpha-v2", "monthly_budget_usd": 500.0, "rate_limit_rpm": 300},
        )
        assert patched.status_code == 200
        assert patched.json()["name"] == "alpha-v2"
        assert patched.json()["monthly_budget_usd"] == 500.0
        assert patched.json()["rate_limit_rpm"] == 300

        # Issue two API keys -> raw key shown once, never stored in DB
        k1 = await client.post(f"/api/v1/projects/{project_id}/keys", json={"name": "primary"})
        assert k1.status_code == 201
        k1_data = k1.json()
        assert k1_data["plaintext_key"].startswith("ts_live_")
        assert session.api_keys[k1_data["id"]].key_hash != k1_data["plaintext_key"]

        k2 = await client.post(f"/api/v1/projects/{project_id}/keys", json={"name": "secondary"})
        assert k2.status_code == 201

        # List keys -> never exposes key_hash or plaintext_key
        keys_list = await client.get(f"/api/v1/projects/{project_id}/keys")
        assert keys_list.status_code == 200
        assert len(keys_list.json()) == 2
        for key_entry in keys_list.json():
            assert "key_hash" not in key_entry
            assert "plaintext_key" not in key_entry
            assert key_entry["is_active"] is True

        # Revoke via POST .../revoke and DELETE
        revoked1 = await client.post(f"/api/v1/projects/{project_id}/keys/{k1_data['id']}/revoke")
        assert revoked1.status_code == 200
        assert revoked1.json()["is_active"] is False

        revoked2 = await client.delete(f"/api/v1/projects/{project_id}/keys/{k2.json()['id']}")
        assert revoked2.status_code == 200
        assert revoked2.json()["is_active"] is False

        # Delete project -> 204, subsequent GET -> 404
        deleted = await client.delete(f"/api/v1/projects/{project_id}")
        assert deleted.status_code == 204
        assert (await client.get(f"/api/v1/projects/{project_id}")).status_code == 404


async def test_analytics_summary_timeseries_blocked_and_providers(
    saas_client: tuple[_InMemoryAsyncSession, httpx.AsyncClient],
) -> None:
    session, client = saas_client
    now = datetime.now(UTC).replace(minute=15, second=0, microsecond=0)
    prev_hour = now - timedelta(hours=1)

    session.request_logs.extend(
        [
            RequestLog(
                id="log-1",
                project_id="proj-1",
                request_id="req-1",
                model="gpt-4o-mini",
                provider_used="primary_mock_llm",
                prompt_tokens=10,
                completion_tokens=20,
                total_tokens=30,
                cache_hit=False,
                cache_tier="none",
                latency_ms=40.0,
                cost_usd=0.002,
                saved_usd=0.0,
                blocked_reason=None,
                status_code=200,
                created_at=prev_hour,
            ),
            RequestLog(
                id="log-2",
                project_id="proj-1",
                request_id="req-2",
                model="gpt-4o-mini",
                provider_used="cache",
                prompt_tokens=10,
                completion_tokens=20,
                total_tokens=30,
                cache_hit=True,
                cache_tier="exact",
                latency_ms=4.0,
                cost_usd=0.0,
                saved_usd=0.002,
                blocked_reason=None,
                status_code=200,
                created_at=now,
            ),
            RequestLog(
                id="log-3",
                project_id="proj-1",
                request_id="req-3",
                model="gpt-4o-mini",
                provider_used="none",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                cache_hit=False,
                cache_tier="none",
                latency_ms=2.0,
                cost_usd=0.0,
                saved_usd=0.0,
                blocked_reason="rate_limit_exceeded",
                status_code=429,
                created_at=now,
            ),
            RequestLog(
                id="log-4",
                project_id="proj-2",
                request_id="req-4",
                model="gpt-4o",
                provider_used="none",
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                cache_hit=False,
                cache_tier="none",
                latency_ms=1.5,
                cost_usd=0.0,
                saved_usd=0.0,
                blocked_reason="prompt_injection_detected",
                status_code=400,
                created_at=now,
            ),
        ]
    )

    async with client:
        summary = await client.get("/api/v1/analytics/summary", params={"project_id": "proj-1"})
        assert summary.status_code == 200
        s = summary.json()
        assert s["total_requests"] == 3
        assert s["cache_hits"] == 1
        assert s["cache_hit_rate"] == pytest.approx(0.3333, abs=1e-3)
        assert s["total_tokens"] == 60
        assert s["total_cost_usd"] == pytest.approx(0.002)
        assert s["total_saved_usd"] == pytest.approx(0.002)
        assert s["blocked_requests"] == 1

        ts_hour = await client.get(
            "/api/v1/analytics/timeseries",
            params={"project_id": "proj-1", "bucket": "hour", "hours": 24},
        )
        assert ts_hour.status_code == 200
        points = ts_hour.json()
        assert len(points) == 2
        assert points[0]["requests"] == 1
        assert points[1]["requests"] == 2
        assert points[1]["cache_hits"] == 1
        assert points[1]["blocked_requests"] == 1

        ts_day = await client.get(
            "/api/v1/analytics/timeseries",
            params={"project_id": "proj-1", "bucket": "day", "hours": 48},
        )
        assert ts_day.status_code == 200
        assert len(ts_day.json()) >= 1

        blocked = await client.get("/api/v1/analytics/blocked")
        assert blocked.status_code == 200
        reasons = {b["blocked_reason"]: b["count"] for b in blocked.json()}
        assert reasons == {"rate_limit_exceeded": 1, "prompt_injection_detected": 1}

        providers = await client.get("/api/v1/analytics/providers", params={"project_id": "proj-1"})
        assert providers.status_code == 200
        by_provider = {p["provider_used"]: p for p in providers.json()}
        assert by_provider["primary_mock_llm"]["cost_usd"] == pytest.approx(0.002)
        assert by_provider["cache"]["saved_usd"] == pytest.approx(0.002)
