"""Deterministic scripted LLM provider for unit/integration tests (`AI04`).

Never makes network calls and is always tagged `model_class="fake"`.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable

from app.ai.providers.base import (
    LLMChatMessage,
    LLMResponse,
    LLMUnavailableError,
    ProviderCapabilities,
)


class FakeLLMProvider:
    """In-memory mock LLM returning scripted JSON or calling a test responder."""

    def __init__(
        self,
        responder: Callable[[list[LLMChatMessage]], str] | None = None,
        *,
        fail_with: str | None = None,
        model_id: str = "fake-grounded-v1",
    ) -> None:
        self._responder = responder
        self._fail_with = fail_with
        self._model_id = model_id
        self.calls: list[list[LLMChatMessage]] = []

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider="fake",
            model_id=self._model_id,
            model_class="fake",
            supports_json_mode=True,
            supports_seed=True,
        )

    def generate(
        self,
        messages: list[LLMChatMessage],
        *,
        json_mode: bool = False,
        temperature: float = 0.0,
        max_tokens: int = 800,
    ) -> LLMResponse:
        del json_mode, temperature, max_tokens
        start = time.perf_counter()
        self.calls.append(messages)

        if self._fail_with:
            raise LLMUnavailableError(self._fail_with, details={"provider": "fake"})

        if self._responder is not None:
            content = self._responder(messages)
        else:
            content = json.dumps(
                {
                    "status": "abstained",
                    "answer": (
                        "Mock test provider active (LLM_PROVIDER=fake): configure "
                        "LLM_PROVIDER=local_openai_compatible with Ollama to generate "
                        "real natural-language responses."
                    ),
                    "cited_evidence_ids": [],
                    "abstention_reason": "mock_provider_configured",
                }
            )
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return LLMResponse(
            content=content,
            provider="fake",
            model_id=self._model_id,
            model_class="fake",
            prompt_tokens=None,
            completion_tokens=None,
            latency_ms=elapsed_ms,
        )
