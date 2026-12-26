"""Shared OpenAI-compatible client helpers supporting both Groq (free tier) and OpenAI."""

from __future__ import annotations

from openai import OpenAI

from helpdesk.config import get_settings


def get_openai_compat_client() -> OpenAI:
    """Return an OpenAI SDK client pointed at either Groq or OpenAI."""
    settings = get_settings()
    kwargs: dict[str, object] = {
        "api_key": settings.active_llm_api_key,
        "max_retries": 4,
        "timeout": 45.0,
    }
    if settings.active_llm_base_url:
        kwargs["base_url"] = settings.active_llm_base_url
    return OpenAI(**kwargs)  # type: ignore[arg-type]


def get_chat_llm(temperature: float = 0.1):
    """Return a LangChain ChatOpenAI instance pointed at either Groq or OpenAI."""
    from langchain_openai import ChatOpenAI

    settings = get_settings()
    kwargs: dict[str, object] = {
        "api_key": settings.active_llm_api_key,
        "model": settings.active_chat_model,
        "temperature": temperature,
        "max_retries": 4,
        "timeout": 45.0,
    }
    if settings.active_llm_base_url:
        kwargs["base_url"] = settings.active_llm_base_url
    return ChatOpenAI(**kwargs)  # type: ignore[arg-type]
