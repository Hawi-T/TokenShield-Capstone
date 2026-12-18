"""In-Flight Agentic Semantic Loop Detector (Sub-Group 3, FR-RES-01)."""

from __future__ import annotations

import hashlib
import json
import logging
import threading
from collections import deque
from collections.abc import Callable
from typing import Any

import numpy as np
from redis.exceptions import RedisError

from app.schemas.gateway import GatewayContext

logger = logging.getLogger(__name__)

_DEFAULT_DIM = 256


def _l2_normalize(vec: np.ndarray) -> np.ndarray:
    flat = vec.astype(np.float32).reshape(-1)
    norm = float(np.linalg.norm(flat))
    if norm > 0.0:
        flat = flat / norm
    return flat


def _default_encode(text: str, dim: int = _DEFAULT_DIM) -> np.ndarray:
    """Fast deterministic L2-normalized word + trigram embedding for loop similarity."""
    vec = np.zeros(dim, dtype=np.float32)
    normalized = " ".join(text.lower().split())
    if not normalized:
        return vec
    for word in normalized.split():
        digest = hashlib.blake2b(f"w:{word}".encode(), digest_size=4).digest()
        vec[int.from_bytes(digest, "little") % dim] += 1.5
    padded = f"  {normalized}  "
    for idx in range(len(padded) - 2):
        digest = hashlib.blake2b(padded[idx : idx + 3].encode(), digest_size=4).digest()
        vec[int.from_bytes(digest, "little") % dim] += 1.0
    return _l2_normalize(vec)


class SemanticLoopDetector:
    """Detects infinite or repetitive agentic prompt loops per session_id (FR-RES-01)."""

    def __init__(
        self,
        window_size: int = 5,
        similarity_threshold: float = 0.90,
        max_repetitions: int = 2,
        ttl_seconds: int = 1800,
        redis_client: Any | None = None,
        encoder: Callable[[str], np.ndarray] | None = None,
    ) -> None:
        if window_size < 1:
            raise ValueError("window_size must be >= 1")
        if max_repetitions < 1:
            raise ValueError("max_repetitions must be >= 1")
        if not (0.0 < similarity_threshold <= 1.0):
            raise ValueError("similarity_threshold must be in (0, 1]")

        self.window_size = window_size
        self.similarity_threshold = similarity_threshold
        self.max_repetitions = max_repetitions
        self.ttl_seconds = ttl_seconds
        self.redis_client = redis_client
        self._custom_encoder = encoder

        self._lock = threading.Lock()
        self._memory_windows: dict[str, deque[tuple[str, np.ndarray]]] = {}

    @staticmethod
    def build_session_key(ctx: GatewayContext) -> str:
        """Scope sliding prompt window by tenant project_id and session_id."""
        tenant = ctx.project_id or "global"
        return f"ts:loop:{tenant}:{ctx.session_id}"

    def _encode_prompt(self, ctx: GatewayContext) -> np.ndarray:
        if self._custom_encoder is not None:
            return _l2_normalize(np.asarray(self._custom_encoder(ctx.prompt_text), dtype=np.float32))
        if ctx.embedding is not None:
            return _l2_normalize(np.asarray(ctx.embedding, dtype=np.float32))
        return _default_encode(ctx.prompt_text)

    async def check(self, ctx: GatewayContext) -> GatewayContext:
        """Inspect rolling session prompt window and halt loops in <= 3 iterations."""
        if not ctx.session_id or not ctx.session_id.strip():
            return ctx

        session_key = self.build_session_key(ctx)
        current_vec = self._encode_prompt(ctx)
        prompt_norm = " ".join(ctx.prompt_text.lower().split())

        history = await self._load_window(session_key)
        matches = 0
        max_sim = 0.0
        for prev_prompt, prev_vec in history:
            if prev_prompt == prompt_norm:
                sim = 1.0
            elif prev_vec.shape == current_vec.shape:
                sim = float(np.dot(current_vec, prev_vec))
            else:
                sim = 0.0
            if sim > max_sim:
                max_sim = sim
            if sim >= self.similarity_threshold:
                matches += 1

        if matches >= self.max_repetitions:
            return ctx.model_copy(
                update={
                    "loop_detected": True,
                    "blocked_reason": "semantic_loop_detected",
                    "debug_notes": {
                        **ctx.debug_notes,
                        "loop_session_key": session_key,
                        "loop_matches": matches,
                        "loop_max_similarity": round(max_sim, 4),
                    },
                }
            )

        await self._append_window(session_key, prompt_norm, current_vec)
        return ctx

    async def _load_window(self, session_key: str) -> list[tuple[str, np.ndarray]]:
        if self.redis_client is not None:
            try:
                raw_items = await self.redis_client.lrange(session_key, 0, self.window_size - 1)
                parsed: list[tuple[str, np.ndarray]] = []
                for item in raw_items:
                    text = item.decode("utf-8") if isinstance(item, bytes) else str(item)
                    data = json.loads(text)
                    parsed.append((str(data["p"]), _l2_normalize(np.asarray(data["v"], dtype=np.float32))))
                return parsed
            except (RedisError, OSError, KeyError, TypeError, ValueError) as exc:
                logger.warning("Redis loop window read failed (%s): %s", session_key, exc)

        with self._lock:
            return list(self._memory_windows.get(session_key, ()))

    async def _append_window(
        self,
        session_key: str,
        prompt_norm: str,
        vector: np.ndarray,
    ) -> None:
        if self.redis_client is not None:
            payload = json.dumps({"p": prompt_norm, "v": [round(float(x), 5) for x in vector]})
            try:
                await self.redis_client.lpush(session_key, payload)
                await self.redis_client.ltrim(session_key, 0, self.window_size - 1)
                await self.redis_client.expire(session_key, self.ttl_seconds)
                return
            except (RedisError, OSError) as exc:
                logger.warning("Redis loop window write failed (%s): %s", session_key, exc)

        with self._lock:
            dq = self._memory_windows.get(session_key)
            if dq is None:
                dq = deque(maxlen=self.window_size)
                self._memory_windows[session_key] = dq
            dq.append((prompt_norm, vector))


__all__ = ["SemanticLoopDetector"]
