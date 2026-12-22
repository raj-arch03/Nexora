"""Replaceable LLM provider adapters for Nexora AI (`AI04`)."""

from app.ai.providers.base import (
    LLMChatMessage,
    LLMProvider,
    LLMResponse,
    LLMUnavailableError,
    ProviderCapabilities,
)
from app.ai.providers.factory import get_llm_provider
from app.ai.providers.fake import FakeLLMProvider
from app.ai.providers.local_openai import OpenAICompatibleProvider

__all__ = [
    "FakeLLMProvider",
    "LLMChatMessage",
    "LLMProvider",
    "LLMResponse",
    "LLMUnavailableError",
    "OpenAICompatibleProvider",
    "ProviderCapabilities",
    "get_llm_provider",
]
