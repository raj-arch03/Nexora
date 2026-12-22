"""Embedding provider interface, Ollama qwen3-embedding:0.6b client, and deterministic fake."""

from __future__ import annotations

import hashlib
import math
import time
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.config.settings import get_settings
from app.core.exceptions import ExternalServiceError
from app.modules.documents.chunker import tokenize_for_rag


class EmbeddingUnavailableError(ExternalServiceError):
    """Raised when the embedding provider is unreachable or returns invalid dimensions."""

    code = "EMBEDDING_UNAVAILABLE"

    def __init__(self, detail: str = "Embedding provider is unavailable.") -> None:
        super().__init__(
            detail,
            details={"component": "embeddings"},
        )


@dataclass(frozen=True)
class EmbeddingBatchResult:
    vectors: list[list[float]]
    model_name: str
    model_version: str
    dimensions: int
    latency_ms: int


class EmbeddingProvider(Protocol):
    @property
    def model_name(self) -> str: ...

    @property
    def expected_dim(self) -> int: ...

    def embed_texts(self, texts: list[str]) -> EmbeddingBatchResult: ...


class FakeEmbeddingProvider:
    """Deterministic local unit-test embedder using hashed token projections."""

    def __init__(self, model_name: str = "fake-embed-1024", expected_dim: int = 1024) -> None:
        self._model_name = model_name
        self._expected_dim = expected_dim

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def expected_dim(self) -> int:
        return self._expected_dim

    def embed_texts(self, texts: list[str]) -> EmbeddingBatchResult:
        t0 = time.monotonic()
        vectors: list[list[float]] = []
        for text in texts:
            vec = [0.0] * self._expected_dim
            tokens = tokenize_for_rag(text) or ["__empty__"]
            for tok in tokens:
                digest = hashlib.sha256(tok.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:4], "big") % self._expected_dim
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                vec[idx] += sign
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append([round(v / norm, 6) for v in vec])
        return EmbeddingBatchResult(
            vectors=vectors,
            model_name=self._model_name,
            model_version="fake-v1",
            dimensions=self._expected_dim,
            latency_ms=max(1, int((time.monotonic() - t0) * 1000)),
        )


class OllamaEmbeddingProvider:
    """Local Ollama /api/embed client validated for exact vector dimensionality."""

    def __init__(
        self,
        *,
        base_url: str,
        model_name: str = "qwen3-embedding:0.6b",
        expected_dim: int = 1024,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model_name = model_name
        self._expected_dim = expected_dim
        self._timeout = timeout_seconds

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def expected_dim(self) -> int:
        return self._expected_dim

    def embed_texts(self, texts: list[str]) -> EmbeddingBatchResult:
        if not texts:
            return EmbeddingBatchResult(
                vectors=[],
                model_name=self._model_name,
                model_version=self._model_name,
                dimensions=self._expected_dim,
                latency_ms=0,
            )

        t0 = time.monotonic()
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.post(
                    f"{self._base_url}/api/embed",
                    json={"model": self._model_name, "input": texts},
                )
        except httpx.RequestError as exc:
            raise EmbeddingUnavailableError(
                f"Failed to reach Ollama embedding endpoint at {self._base_url}: {exc}"
            ) from exc

        if resp.status_code != 200:
            raise EmbeddingUnavailableError(
                f"Ollama embedding endpoint returned HTTP {resp.status_code}: {resp.text[:240]}"
            )

        payload = resp.json()
        raw_vectors = payload.get("embeddings")
        if not isinstance(raw_vectors, list) or len(raw_vectors) != len(texts):
            raise EmbeddingUnavailableError(
                "Ollama embedding response missing expected 'embeddings' array."
            )

        validated: list[list[float]] = []
        for idx, raw_vec in enumerate(raw_vectors):
            if not isinstance(raw_vec, list) or len(raw_vec) != self._expected_dim:
                actual_len = len(raw_vec) if isinstance(raw_vec, list) else "non-list"
                raise EmbeddingUnavailableError(
                    f"Embedding dimension mismatch at index {idx}: "
                    f"expected {self._expected_dim}, got {actual_len}."
                )
            validated.append([float(x) for x in raw_vec])

        return EmbeddingBatchResult(
            vectors=validated,
            model_name=str(payload.get("model") or self._model_name),
            model_version="ollama-qwen3-0.6b",
            dimensions=self._expected_dim,
            latency_ms=max(1, int((time.monotonic() - t0) * 1000)),
        )


def get_embedding_provider() -> EmbeddingProvider:
    settings = get_settings()
    provider = settings.embedding_provider.strip().lower()
    if provider == "ollama":
        return OllamaEmbeddingProvider(
            base_url=settings.embedding_base_url,
            model_name=settings.embedding_model,
            expected_dim=settings.embedding_dim,
            timeout_seconds=float(settings.llm_timeout_seconds),
        )
    if provider == "fake":
        return FakeEmbeddingProvider(
            model_name=settings.embedding_model,
            expected_dim=settings.embedding_dim,
        )
    raise EmbeddingUnavailableError(
        f"Unsupported embedding_provider: {settings.embedding_provider}"
    )
