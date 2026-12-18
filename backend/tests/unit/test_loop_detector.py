"""Unit tests for SemanticLoopDetector (FR-RES-01)."""

from __future__ import annotations

import numpy as np
import pytest
from app.resilience.loop_detector import SemanticLoopDetector
from app.schemas.gateway import ChatCompletionRequest, ChatMessage, GatewayContext
from redis.exceptions import ConnectionError as RedisConnectionError


class _FakeRedisWindow:
    def __init__(self) -> None:
        self.lists: dict[str, list[str]] = {}
        self.ttls: dict[str, int] = {}

    async def lrange(self, key: str, start: int, end: int) -> list[str]:
        items = self.lists.get(key, [])
        return items[start : end + 1]

    async def lpush(self, key: str, value: str) -> int:
        lst = self.lists.setdefault(key, [])
        lst.insert(0, value)
        return len(lst)

    async def ltrim(self, key: str, start: int, end: int) -> bool:
        if key in self.lists:
            self.lists[key] = self.lists[key][start : end + 1]
        return True

    async def expire(self, key: str, ttl: int) -> bool:
        self.ttls[key] = ttl
        return True


def _ctx(prompt: str, *, session_id: str | None = "sess-1", project_id: str = "proj-1") -> GatewayContext:
    req = ChatCompletionRequest(
        model="gpt-4o-mini",
        messages=(ChatMessage(role="user", content=prompt),),
        session_id=session_id,
    )
    return GatewayContext.from_request(req).model_copy(update={"project_id": project_id})


def test_loop_detector_validates_config() -> None:
    with pytest.raises(ValueError):
        SemanticLoopDetector(window_size=0)
    with pytest.raises(ValueError):
        SemanticLoopDetector(max_repetitions=0)
    with pytest.raises(ValueError):
        SemanticLoopDetector(similarity_threshold=1.5)


async def test_loop_detector_halts_identical_and_paraphrased_loops_within_3_iterations() -> None:
    detector = SemanticLoopDetector(window_size=5, similarity_threshold=0.85, max_repetitions=2)

    # Iteration 1 & 2 pass; Iteration 3 (even paraphrased!) halts with semantic_loop_detected.
    r1 = await detector.check(_ctx("Tool call failed: retry fetching user profile JSON"))
    assert r1.loop_detected is False
    assert r1.blocked_reason is None

    r2 = await detector.check(_ctx("Tool call failed: retry fetching user profile JSON"))
    assert r2.loop_detected is False

    r3 = await detector.check(_ctx("Tool call failed: retry fetch user profile JSON"))
    assert r3.loop_detected is True
    assert r3.blocked_reason == "semantic_loop_detected"
    assert r3.debug_notes["loop_matches"] == 2


async def test_loop_detector_zero_false_blocks_on_unrelated_or_separate_sessions() -> None:
    detector = SemanticLoopDetector(window_size=5, similarity_threshold=0.90, max_repetitions=2)

    distinct_prompts = [
        "List open GitHub issues in the repository.",
        "Run pytest on the rate limiter module.",
        "Check PostgreSQL migration status using Alembic.",
        "Summarize the STRIDE threat model document.",
        "Inspect Redis memory usage and eviction policy.",
    ]
    for prompt in distinct_prompts:
        res = await detector.check(_ctx(prompt, session_id="agent-work"))
        assert res.loop_detected is False

    # Same prompt across different session_ids or projects must not trigger a loop
    assert (await detector.check(_ctx("Run diagnostics", session_id="s-a"))).loop_detected is False
    assert (await detector.check(_ctx("Run diagnostics", session_id="s-b"))).loop_detected is False
    assert (
        await detector.check(_ctx("Run diagnostics", session_id="s-a", project_id="proj-2"))
    ).loop_detected is False

    # Stateless requests without session_id are never blocked
    for _ in range(5):
        assert (await detector.check(_ctx("Repeat stateless", session_id=None))).loop_detected is False


async def test_loop_detector_redis_sliding_window_and_fallback() -> None:
    redis = _FakeRedisWindow()
    detector = SemanticLoopDetector(
        window_size=3,
        similarity_threshold=0.90,
        max_repetitions=2,
        ttl_seconds=600,
        redis_client=redis,
        encoder=lambda _t: np.array([1.0, 0.0, 0.0], dtype=np.float32),
    )

    assert (await detector.check(_ctx("step 1", session_id="redis-sess"))).loop_detected is False
    assert (await detector.check(_ctx("step 2", session_id="redis-sess"))).loop_detected is False
    blocked = await detector.check(_ctx("step 3", session_id="redis-sess"))
    assert blocked.loop_detected is True
    assert redis.ttls["ts:loop:proj-1:redis-sess"] == 600

    class _BrokenRedis:
        async def lrange(self, *args: object) -> list[str]:
            raise RedisConnectionError("down")

        async def lpush(self, *args: object) -> int:
            raise RedisConnectionError("down")

        async def ltrim(self, *args: object) -> bool:
            raise RedisConnectionError("down")

        async def expire(self, *args: object) -> bool:
            raise RedisConnectionError("down")

    fallback_detector = SemanticLoopDetector(
        window_size=4, similarity_threshold=0.90, max_repetitions=2, redis_client=_BrokenRedis()
    )
    assert (await fallback_detector.check(_ctx("loop fallback", session_id="fb"))).loop_detected is False
    assert (await fallback_detector.check(_ctx("loop fallback", session_id="fb"))).loop_detected is False
    assert (await fallback_detector.check(_ctx("loop fallback", session_id="fb"))).loop_detected is True
