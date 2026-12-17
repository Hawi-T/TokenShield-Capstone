"""Tier-2 HNSW Semantic Vector Index (Sub-Group 2, FR-CACHE-02, FR-CACHE-04, NFR-01)."""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

import hnswlib
import numpy as np

from app.cache.intent_verifier import IntentVerifier
from app.schemas.gateway import ChatCompletionResponse, GatewayContext

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_DIM = 384


def _hash_ngram_embedding(text: str, dim: int = DEFAULT_EMBEDDING_DIM) -> np.ndarray:
    """Deterministic L2-normalized word + character 3-gram embedding (offline/zero-download)."""
    vec = np.zeros(dim, dtype=np.float32)
    normalized = " ".join(text.lower().split())
    if not normalized:
        return vec
    for word in normalized.split():
        digest = hashlib.blake2b(f"w:{word}".encode(), digest_size=4).digest()
        vec[int.from_bytes(digest, "little") % dim] += 1.5
    padded = f"  {normalized}  "
    for idx in range(len(padded) - 2):
        trigram = padded[idx : idx + 3].encode("utf-8")
        digest = hashlib.blake2b(trigram, digest_size=4).digest()
        vec[int.from_bytes(digest, "little") % dim] += 1.0
    norm = float(np.linalg.norm(vec))
    if norm > 0.0:
        vec /= norm
    return vec


@dataclass(frozen=True)
class _VectorEntry:
    prompt_text: str
    model: str
    response: ChatCompletionResponse
    created_at: float


class _TenantHNSWStore:
    """Per-tenant isolated hnswlib index and payload map."""

    def __init__(self, dim: int, initial_capacity: int = 1024, ef_search: int = 50) -> None:
        self.dim = dim
        self.capacity = initial_capacity
        self.lock = threading.Lock()
        self.index = hnswlib.Index(space="cosine", dim=dim)
        self.index.init_index(max_elements=initial_capacity, ef_construction=100, M=16)
        self.index.set_ef(ef_search)
        self.entries: dict[int, _VectorEntry] = {}
        self.next_id = 0

    def add(self, vector: np.ndarray, entry: _VectorEntry) -> int:
        with self.lock:
            if self.next_id >= self.capacity:
                self.capacity *= 2
                self.index.resize_index(self.capacity)
            item_id = self.next_id
            self.index.add_items(vector.reshape(1, -1), np.array([item_id], dtype=np.int64))
            self.entries[item_id] = entry
            self.next_id += 1
            return item_id

    def query(self, vector: np.ndarray, top_k: int) -> list[tuple[_VectorEntry, float]]:
        with self.lock:
            count = len(self.entries)
            if count == 0:
                return []
            k = min(top_k, count)
            labels, distances = self.index.knn_query(vector.reshape(1, -1), k=k)
            results: list[tuple[_VectorEntry, float]] = []
            for label, dist in zip(labels[0], distances[0], strict=True):
                entry = self.entries.get(int(label))
                if entry is None:
                    continue
                similarity = max(0.0, min(1.0, 1.0 - float(dist)))
                results.append((entry, similarity))
            return results


class SemanticVectorIndex:
    """Tenant-scoped HNSW semantic cache backed by sentence-transformers + hnswlib (FR-CACHE-02)."""

    def __init__(
        self,
        intent_verifier: IntentVerifier | None = None,
        similarity_threshold: float = 0.88,
        encoder: Callable[[str], np.ndarray] | None = None,
        embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        embedding_dim: int = DEFAULT_EMBEDDING_DIM,
        initial_capacity: int = 1024,
        top_k: int = 3,
        use_sentence_transformer: bool = False,
    ) -> None:
        self.intent_verifier = intent_verifier or IntentVerifier()
        self.similarity_threshold = similarity_threshold
        self._custom_encoder = encoder
        self._embedding_model_name = embedding_model_name
        self._embedding_dim = embedding_dim
        self._initial_capacity = initial_capacity
        self._top_k = top_k
        self._use_sentence_transformer = use_sentence_transformer

        self._stores_lock = threading.Lock()
        self._tenant_stores: dict[str, _TenantHNSWStore] = {}
        self._st_model: object | None = None
        self._st_attempted = False

    @staticmethod
    def _tenant_key(ctx: GatewayContext) -> str:
        return ctx.project_id or "global"

    def _get_store(self, tenant: str, *, create: bool) -> _TenantHNSWStore | None:
        with self._stores_lock:
            store = self._tenant_stores.get(tenant)
            if store is None and create:
                store = _TenantHNSWStore(
                    dim=self._embedding_dim,
                    initial_capacity=self._initial_capacity,
                )
                self._tenant_stores[tenant] = store
            return store

    def encode(self, text: str) -> np.ndarray:
        """Encode `text` into an L2-normalized float32 vector."""
        if self._custom_encoder is not None:
            vec = np.asarray(self._custom_encoder(text), dtype=np.float32)
            return self._l2_normalize(vec)

        if self._use_sentence_transformer:
            model = self._get_local_sentence_transformer()
            if model is not None:
                encoded = model.encode(text, normalize_embeddings=True)  # type: ignore[attr-defined]
                return np.asarray(encoded, dtype=np.float32)

        return _hash_ngram_embedding(text, dim=self._embedding_dim)

    def _get_local_sentence_transformer(self) -> object | None:
        if self._st_attempted:
            return self._st_model
        with self._stores_lock:
            if self._st_attempted:
                return self._st_model
            self._st_attempted = True
            try:
                from sentence_transformers import SentenceTransformer

                self._st_model = SentenceTransformer(
                    self._embedding_model_name,
                    local_files_only=True,
                )
            except Exception as exc:
                logger.debug(
                    "Local SentenceTransformer model unavailable (%s); using n-gram encoder: %s",
                    self._embedding_model_name,
                    exc,
                )
                self._st_model = None
            return self._st_model

    @staticmethod
    def _l2_normalize(vec: np.ndarray) -> np.ndarray:
        flat = vec.astype(np.float32).reshape(-1)
        norm = float(np.linalg.norm(flat))
        if norm > 0.0:
            flat = flat / norm
        return flat

    def _vector_from_ctx(self, ctx: GatewayContext) -> np.ndarray:
        if ctx.embedding is not None:
            return self._l2_normalize(np.asarray(ctx.embedding, dtype=np.float32))
        return self.encode(ctx.prompt_text)

    async def lookup(self, ctx: GatewayContext) -> GatewayContext:
        """Embed prompt, query tenant HNSW index, and verify candidate intent."""
        tenant = self._tenant_key(ctx)
        store = self._get_store(tenant, create=False)
        if store is None:
            return ctx

        vector = self._vector_from_ctx(ctx)
        embedding_tuple = tuple(float(x) for x in vector)
        candidates = store.query(vector, top_k=self._top_k)

        for entry, similarity in candidates:
            if entry.model != ctx.request.model:
                continue
            if similarity < self.similarity_threshold:
                continue
            verified, final_score = await self.intent_verifier.verify(
                ctx,
                entry.prompt_text,
                similarity,
            )
            if verified:
                return ctx.model_copy(
                    update={
                        "embedding": embedding_tuple,
                        "cache_hit": True,
                        "cache_tier": "semantic",
                        "similarity_score": round(max(0.0, min(1.0, float(final_score))), 4),
                        "cached_response": entry.response,
                    }
                )

        return ctx.model_copy(update={"embedding": embedding_tuple})

    async def store(self, ctx: GatewayContext, response: ChatCompletionResponse) -> None:
        """Index prompt embedding and cached payload in the tenant's isolated HNSW store."""
        if ctx.blocked_reason is not None or response.tokenshield_meta.blocked_reason is not None:
            return

        tenant = self._tenant_key(ctx)
        vector = self._vector_from_ctx(ctx)
        store = self._get_store(tenant, create=True)
        assert store is not None
        store.add(
            vector,
            _VectorEntry(
                prompt_text=ctx.prompt_text,
                model=ctx.request.model,
                response=response,
                created_at=time.monotonic(),
            ),
        )


__all__ = ["DEFAULT_EMBEDDING_DIM", "SemanticVectorIndex"]
