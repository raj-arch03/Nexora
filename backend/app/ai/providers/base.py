"""Provider-agnostic LLM interface and typed exceptions (`AI04`).

Application code depends only on `LLMProvider` — never on vendor SDKs.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from fastapi import status

from app.core.exceptions import ExternalServiceError

ModelClass = Literal["local", "hosted", "fake"]


class LLMUnavailableError(ExternalServiceError):
    """Raised when the configured LLM provider is unreachable, times out, or fails."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "LLM_UNAVAILABLE"


@dataclass(frozen=True)
class LLMChatMessage:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class ProviderCapabilities:
    provider: str
    model_id: str
    model_class: ModelClass
    supports_json_mode: bool
    supports_seed: bool


@dataclass(frozen=True)
class LLMResponse:
    content: str
    provider: str
    model_id: str
    model_class: ModelClass
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    latency_ms: int = 0
    raw_metadata: dict[str, Any] = field(default_factory=dict)


class LLMProvider(Protocol):
    """Minimal contract shared by `fake`, local Ollama, and optional hosted adapters."""

    def capabilities(self) -> ProviderCapabilities: ...

    def generate(
        self,
        messages: list[LLMChatMessage],
        *,
        json_mode: bool = False,
        temperature: float = 0.0,
        max_tokens: int = 800,
    ) -> LLMResponse: ...
