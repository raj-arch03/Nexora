"""Factory selecting the configured `LLMProvider` from environment settings (`AI04`)."""

from __future__ import annotations

from app.ai.providers.base import LLMProvider
from app.ai.providers.fake import FakeLLMProvider
from app.ai.providers.local_openai import OpenAICompatibleProvider
from app.config.settings import Settings, get_settings
from app.core.exceptions import ValidationFailedError


def get_llm_provider(settings: Settings | None = None) -> LLMProvider:
    cfg = settings or get_settings()
    name = cfg.llm_provider.strip().lower()

    if name == "fake":
        return FakeLLMProvider()

    if name == "local_openai_compatible":
        return OpenAICompatibleProvider(
            provider_name="local_openai_compatible",
            model_id=cfg.llm_model,
            base_url=cfg.llm_base_url,
            model_class="local",
            api_key=cfg.llm_api_key,
            timeout_seconds=cfg.llm_timeout_seconds,
            max_retries=cfg.llm_max_retries,
        )

    if name == "openai":
        if not cfg.llm_api_key.strip():
            raise ValidationFailedError(
                "LLM_PROVIDER=openai requires LLM_API_KEY in environment.",
                details={"provider": "openai"},
            )
        base_url = (
            "https://api.openai.com/v1"
            if "host.docker.internal" in cfg.llm_base_url
            else cfg.llm_base_url
        )
        return OpenAICompatibleProvider(
            provider_name="openai",
            model_id=cfg.llm_model,
            base_url=base_url,
            model_class="hosted",
            api_key=cfg.llm_api_key,
            timeout_seconds=cfg.llm_timeout_seconds,
            max_retries=cfg.llm_max_retries,
        )

    raise ValidationFailedError(
        f"Unsupported LLM_PROVIDER `{cfg.llm_provider}`.",
        details={"allowed": ["fake", "placeholder", "local_openai_compatible", "openai"]},
    )
