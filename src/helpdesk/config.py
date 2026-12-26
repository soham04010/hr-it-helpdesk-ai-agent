"""Application configuration loaded from environment variables.

Defaults to a 100% FREE stack:
- LLM + Whisper STT: Groq free tier (only `GROQ_API_KEY` required, no credit card)
- Embeddings (RAG): local `fastembed` (`BAAI/bge-small-en-v1.5`, 384-dim ONNX CPU)
- Text-to-Speech: `edge-tts` (free Microsoft neural voices, no API key)

Optionally supports OpenAI (`LLM_PROVIDER=openai`, `EMBEDDING_PROVIDER=openai`, `TTS_PROVIDER=openai`).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GROQ_BASE_URL = "https://api.groq.com/openai/v1"


class Settings(BaseSettings):
    """Typed runtime settings shared across API, agent, RAG, and MCP server."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Provider selection ---
    llm_provider: Literal["groq", "openai"] = "groq"
    embedding_provider: Literal["local", "openai"] = "local"
    tts_provider: Literal["edge", "openai"] = "edge"

    # --- Groq (FREE tier: LLM + Whisper STT) ---
    groq_api_key: str = Field(default="", description="Free Groq API key from console.groq.com")
    groq_chat_model: str = "openai/gpt-oss-120b"
    groq_guardrail_model: str = "openai/gpt-oss-20b"
    groq_stt_model: str = "whisper-large-v3-turbo"

    # --- Local embeddings (fastembed ONNX, FREE, no API key) ---
    local_embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dim: int = 384

    # --- Free neural TTS (edge-tts, no API key) ---
    edge_tts_voice: str = "en-IN-NeerjaNeural"

    # --- Optional OpenAI provider ---
    openai_api_key: str = Field(default="", description="Optional OpenAI API key")
    openai_chat_model: str = "gpt-4o-mini"
    openai_guardrail_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    openai_stt_model: str = "whisper-1"
    openai_tts_model: str = "tts-1"
    openai_tts_voice: str = "alloy"

    # --- PostgreSQL + pgvector ---
    database_url: str = "postgresql://helpdesk:helpdesk_secret@localhost:5432/helpdesk"

    # --- MCP server ---
    mcp_host: str = "0.0.0.0"
    mcp_port: int = 8001
    mcp_server_url: str = "http://localhost:8001/mcp"
    mcp_auth_token: str = ""

    # --- RAG & Agent ---
    knowledge_base_dir: Path = PROJECT_ROOT / "knowledge_base"
    rag_top_k: int = 5
    rag_min_similarity: float = 0.62
    max_agent_steps: int = 6
    auto_ingest_on_startup: bool = True

    # --- Guardrails ---
    enable_llm_guardrails: bool = True
    strict_pii_redaction: bool = True
    max_input_chars: int = 2000
    max_audio_mb: int = 10

    # --- Default employee context ---
    default_employee_id: str = "E102"

    # --- Optional monday.com sync ---
    monday_api_token: str = ""
    monday_board_id: str = ""

    @property
    def groq_configured(self) -> bool:
        return bool(self.groq_api_key and not self.groq_api_key.startswith("gsk_your-"))

    @property
    def openai_configured(self) -> bool:
        return bool(self.openai_api_key and not self.openai_api_key.startswith("sk-your-"))

    @property
    def llm_configured(self) -> bool:
        return self.groq_configured if self.llm_provider == "groq" else self.openai_configured

    @property
    def active_chat_model(self) -> str:
        return self.groq_chat_model if self.llm_provider == "groq" else self.openai_chat_model

    @property
    def active_guardrail_model(self) -> str:
        return (
            self.groq_guardrail_model
            if self.llm_provider == "groq"
            else self.openai_guardrail_model
        )

    @property
    def active_llm_api_key(self) -> str:
        return self.groq_api_key if self.llm_provider == "groq" else self.openai_api_key

    @property
    def active_llm_base_url(self) -> str | None:
        return GROQ_BASE_URL if self.llm_provider == "groq" else None

    @property
    def active_embedding_model(self) -> str:
        return (
            self.local_embedding_model
            if self.embedding_provider == "local"
            else self.openai_embedding_model
        )

    @property
    def active_stt_model(self) -> str:
        return self.groq_stt_model if self.llm_provider == "groq" else self.openai_stt_model

    @property
    def active_tts_label(self) -> str:
        return (
            f"edge-tts ({self.edge_tts_voice})"
            if self.tts_provider == "edge"
            else f"openai ({self.openai_tts_model})"
        )

    @property
    def embeddings_ready(self) -> bool:
        return self.embedding_provider == "local" or self.openai_configured

    @property
    def monday_configured(self) -> bool:
        return bool(self.monday_api_token and self.monday_board_id)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton settings instance."""
    return Settings()
