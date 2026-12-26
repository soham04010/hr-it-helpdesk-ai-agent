"""Shared Pydantic schemas for API requests, responses, and guardrail traces."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class SourceCitation(BaseModel):
    """A grounded policy document citation returned by hybrid RAG."""

    chunk_id: str
    doc_name: str
    section: str
    excerpt: str
    similarity: float = Field(ge=0.0, le=1.0)
    rrf_score: float = 0.0


class ToolCallTrace(BaseModel):
    """Trace entry for a single RAG or MCP tool invocation."""

    tool_name: str
    source: Literal["rag", "mcp", "system"] = "mcp"
    arguments: dict[str, Any] = Field(default_factory=dict)
    result_summary: str = ""
    latency_ms: float = 0.0


class GuardrailEvent(BaseModel):
    """Detailed outcome of input and output guardrails for transparency."""

    prompt_injection_detected: bool = False
    injection_reason: str = ""
    injection_layer: str = ""
    out_of_scope: bool = False
    scope_reason: str = ""
    pii_redacted: bool = False
    pii_types_found: list[str] = Field(default_factory=list)
    pii_redaction_count: int = 0
    low_confidence_rag: bool = False


class ChatRequest(BaseModel):
    """Incoming text helpdesk query."""

    message: str = Field(..., min_length=1, max_length=4000)
    employee_id: str | None = Field(default=None, pattern=r"^E\d{3,5}$")
    session_id: str = Field(default="default", max_length=100)


class AgentResponse(BaseModel):
    """Structured response returned by both text and voice endpoints."""

    answer: str
    channel: Literal["text", "voice"] = "text"
    status: Literal["answered", "blocked_injection", "refused_out_of_scope", "unanswerable", "error"] = "answered"
    transcript: str | None = None
    audio_base64: str | None = None
    audio_mime_type: str | None = None
    sources: list[SourceCitation] = Field(default_factory=list)
    tool_calls: list[ToolCallTrace] = Field(default_factory=list)
    guardrails: GuardrailEvent = Field(default_factory=GuardrailEvent)
    ticket_created: dict[str, Any] | None = None
    latency_ms: float = 0.0
    employee_id: str = "E102"
    session_id: str = "default"
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class TicketRecord(BaseModel):
    """Persisted HR/IT support ticket."""

    ticket_id: str
    employee_id: str
    category: Literal["HR", "IT"]
    priority: Literal["P1", "P2", "P3", "P4"]
    summary: str
    description: str
    status: str
    external_ref: str | None = None
    created_at: datetime
