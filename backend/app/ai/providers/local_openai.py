"""OpenAI-compatible HTTP LLM adapter (Ollama local & optional hosted APIs, `AI04`).

Uses `httpx` (already installed) with explicit timeout, bounded exponential-backoff
retries for transient errors only (`429`, `5xx`, timeouts, connect errors), and strict
`LLMUnavailableError` (`503`) mapping so failures are never hidden behind fake text.
"""

from __future__ import annotations

import time
from typing import Any

import httpx

from app.ai.providers.base import (
    LLMChatMessage,
    LLMResponse,
    LLMUnavailableError,
    ModelClass,
    ProviderCapabilities,
)


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        provider_name: str,
        model_id: str,
        base_url: str,
        model_class: ModelClass,
        api_key: str = "",
        timeout_seconds: float = 60.0,
        max_retries: int = 2,
        backoff_base_seconds: float = 0.5,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._provider_name = provider_name
        self._model_id = model_id
        self._base_url = base_url.rstrip("/")
        self._model_class = model_class
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._max_retries = max(0, max_retries)
        self._backoff_base = backoff_base_seconds
        self._transport = transport

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider=self._provider_name,
            model_id=self._model_id,
            model_class=self._model_class,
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
        url = f"{self._base_url}/chat/completions"
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        payload: dict[str, Any] = {
            "model": self._model_id,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        last_err = ""
        start = time.perf_counter()

        for attempt in range(self._max_retries + 1):
            try:
                with httpx.Client(
                    timeout=self._timeout_seconds,
                    transport=self._transport,
                ) as client:
                    resp = client.post(url, json=payload, headers=headers)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                if attempt < self._max_retries:
                    time.sleep(self._backoff_base * (2**attempt))
                    continue
                raise LLMUnavailableError(
                    f"LLM provider `{self._provider_name}` ({self._model_id}) is unreachable "
                    f"after {attempt + 1} attempt(s): {last_err}",
                    details={
                        "provider": self._provider_name,
                        "model_id": self._model_id,
                        "attempts": attempt + 1,
                    },
                ) from exc

            if resp.status_code in (429, 500, 502, 503, 504):
                last_err = f"HTTP {resp.status_code}"
                if attempt < self._max_retries:
                    time.sleep(self._backoff_base * (2**attempt))
                    continue
                raise LLMUnavailableError(
                    f"LLM provider `{self._provider_name}` returned {last_err} "
                    f"after {attempt + 1} attempt(s).",
                    details={
                        "provider": self._provider_name,
                        "model_id": self._model_id,
                        "status_code": resp.status_code,
                        "attempts": attempt + 1,
                    },
                )

            if resp.status_code >= 400:
                # Permanent error (400/401/403/404): do not retry.
                raise LLMUnavailableError(
                    f"LLM provider `{self._provider_name}` rejected the request "
                    f"(HTTP {resp.status_code}). Check LLM_MODEL and credentials.",
                    details={
                        "provider": self._provider_name,
                        "model_id": self._model_id,
                        "status_code": resp.status_code,
                        "attempts": attempt + 1,
                    },
                )

            try:
                body = resp.json()
                content = str(body["choices"][0]["message"]["content"])
                usage = body.get("usage") or {}
                prompt_tokens = usage.get("prompt_tokens")
                completion_tokens = usage.get("completion_tokens")
            except (KeyError, IndexError, TypeError, ValueError) as exc:
                raise LLMUnavailableError(
                    f"LLM provider `{self._provider_name}` returned a malformed response.",
                    details={"provider": self._provider_name, "model_id": self._model_id},
                ) from exc

            elapsed_ms = int((time.perf_counter() - start) * 1000)
            return LLMResponse(
                content=content,
                provider=self._provider_name,
                model_id=self._model_id,
                model_class=self._model_class,
                prompt_tokens=int(prompt_tokens) if isinstance(prompt_tokens, int) else None,
                completion_tokens=(
                    int(completion_tokens) if isinstance(completion_tokens, int) else None
                ),
                latency_ms=elapsed_ms,
                raw_metadata={"attempts": attempt + 1},
            )

        raise LLMUnavailableError(
            f"LLM provider `{self._provider_name}` failed: {last_err}",
            details={"provider": self._provider_name, "model_id": self._model_id},
        )
