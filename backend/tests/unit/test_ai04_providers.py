"""Unit tests for AI04 LLM provider abstraction, retries, timeouts, and error mapping."""

from __future__ import annotations

import json

import httpx
import pytest

from app.ai.providers.base import LLMChatMessage, LLMUnavailableError
from app.ai.providers.factory import get_llm_provider
from app.ai.providers.fake import FakeLLMProvider
from app.ai.providers.local_openai import OpenAICompatibleProvider
from app.config.settings import Settings
from app.core.exceptions import ValidationFailedError


def test_fake_provider_returns_scripted_response() -> None:
    p = FakeLLMProvider(
        responder=lambda _msgs: json.dumps(
            {
                "status": "answered",
                "answer": "Net profit was -49158.01.",
                "cited_evidence_ids": ["ev_1"],
                "abstention_reason": None,
            }
        )
    )
    res = p.generate([LLMChatMessage(role="user", content="hi")], json_mode=True)
    assert res.provider == "fake"
    assert res.model_class == "fake"
    assert "-49158.01" in res.content
    assert len(p.calls) == 1


def test_openai_compatible_retries_transient_503_then_succeeds() -> None:
    attempts = 0

    def handler(_req: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(503, text="busy")
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"status":"answered"}'}}],
                "usage": {"prompt_tokens": 50, "completion_tokens": 12},
            },
        )

    provider = OpenAICompatibleProvider(
        provider_name="local_openai_compatible",
        model_id="llama3:latest",
        base_url="http://localhost:11434/v1",
        model_class="local",
        max_retries=2,
        backoff_base_seconds=0.0,
        transport=httpx.MockTransport(handler),
    )
    res = provider.generate([LLMChatMessage(role="user", content="test")], json_mode=True)
    assert attempts == 2
    assert res.model_class == "local"
    assert res.prompt_tokens == 50
    assert res.completion_tokens == 12


def test_openai_compatible_does_not_retry_permanent_401() -> None:
    attempts = 0

    def handler(_req: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(401, text="unauthorized")

    provider = OpenAICompatibleProvider(
        provider_name="openai",
        model_id="test-model",
        base_url="https://api.example.invalid/v1",
        model_class="hosted",
        max_retries=2,
        backoff_base_seconds=0.0,
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(LLMUnavailableError) as exc_info:
        provider.generate([LLMChatMessage(role="user", content="test")])
    assert attempts == 1
    assert exc_info.value.code == "LLM_UNAVAILABLE"


def test_openai_compatible_raises_on_timeout_exhausted() -> None:
    attempts = 0

    def handler(_req: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ReadTimeout("timed out")

    provider = OpenAICompatibleProvider(
        provider_name="local_openai_compatible",
        model_id="llama3:latest",
        base_url="http://localhost:11434/v1",
        model_class="local",
        max_retries=1,
        backoff_base_seconds=0.0,
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(LLMUnavailableError):
        provider.generate([LLMChatMessage(role="user", content="test")])
    assert attempts == 2


def test_factory_validates_openai_key_and_unknown_provider() -> None:
    with pytest.raises(ValidationFailedError):
        get_llm_provider(Settings(llm_provider="openai", llm_api_key=""))
    with pytest.raises(ValidationFailedError):
        get_llm_provider(Settings(llm_provider="unknown_vendor"))
    local = get_llm_provider(Settings(llm_provider="local_openai_compatible"))
    assert local.capabilities().model_class == "local"
