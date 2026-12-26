"""FastAPI entrypoint for the GoAified HR/IT Helpdesk AI Agent."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from helpdesk.agent.graph import run_helpdesk_turn
from helpdesk.agent.mcp_client import check_mcp_health
from helpdesk.config import get_settings
from helpdesk.db import check_db_health, close_pool, get_conn
from helpdesk.models import AgentResponse, ChatRequest
from helpdesk.rag.ingest import ingest_knowledge_base
from helpdesk.voice.service import synthesize_speech, transcribe_audio

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    if settings.auto_ingest_on_startup and settings.embeddings_ready:
        try:
            stats = ingest_knowledge_base(force=False)
            logger.info("Startup RAG sync: %s", stats)
        except Exception as exc:
            logger.warning("Startup RAG ingestion skipped due to error: %s", exc)
    yield
    close_pool()


app = FastAPI(
    title="GoAified HR/IT Helpdesk AI Agent",
    version="1.0.0",
    description=(
        "Production-grade HR/IT helpdesk agent featuring Hybrid RAG (pgvector + Postgres FTS), "
        "official FastMCP Postgres integration, defense-in-depth guardrails (prompt-injection blocking, "
        "PII redaction, HR/IT scope enforcement), Whisper STT + OpenAI TTS voice parity, and ticket creation."
    ),
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.middleware("http")
async def disable_static_cache(request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return response


@app.get("/", include_in_schema=False)
async def serve_ui() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
async def health() -> dict[str, Any]:
    settings = get_settings()
    db = check_db_health()
    mcp = await check_mcp_health()
    return {
        "status": "ok" if db.get("connected") else "degraded",
        "llm_provider": settings.llm_provider,
        "llm_configured": settings.llm_configured,
        "openai_configured": settings.openai_configured,
        "monday_configured": settings.monday_configured,
        "default_employee_id": settings.default_employee_id,
        "database": db,
        "mcp_server": mcp,
        "models": {
            "chat": settings.active_chat_model,
            "embedding": settings.active_embedding_model,
            "stt": settings.active_stt_model,
            "tts": settings.active_tts_label,
        },
    }


@app.post("/api/chat", response_model=AgentResponse)
async def chat(req: ChatRequest) -> AgentResponse:
    """Process a text HR/IT query through guardrails, LangGraph, RAG, and MCP."""
    return await run_helpdesk_turn(
        user_query=req.message,
        channel="text",
        employee_id=req.employee_id,
        session_id=req.session_id,
    )


@app.post("/api/voice", response_model=AgentResponse)
async def voice(
    audio: Annotated[UploadFile, File()],
    employee_id: Annotated[str | None, Form()] = None,
    session_id: Annotated[str, Form()] = "default",
) -> AgentResponse:
    """Transcribe spoken audio -> run the exact same guardrailed agent -> synthesize PII-redacted TTS."""
    settings = get_settings()
    if not settings.llm_configured:
        key_name = "GROQ_API_KEY" if settings.llm_provider == "groq" else "OPENAI_API_KEY"
        raise HTTPException(
            status_code=503,
            detail=f"{key_name} is not configured. Copy .env.example to .env and add your key.",
        )

    audio_bytes = await audio.read()
    try:
        transcript = transcribe_audio(audio_bytes, filename=audio.filename or "recording.webm")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Whisper transcription failed")
        raise HTTPException(status_code=502, detail=f"Speech-to-text failed: {exc}") from exc

    if not transcript:
        raise HTTPException(status_code=400, detail="Could not detect any speech in the recording.")

    # Exact same guardrails, RAG, MCP, PII redaction, and audit log as text!
    response = await run_helpdesk_turn(
        user_query=transcript,
        channel="voice",
        employee_id=employee_id,
        session_id=session_id,
    )

    try:
        audio_b64, mime = await synthesize_speech(response.answer)
        response.audio_base64 = audio_b64
        response.audio_mime_type = mime
    except Exception as exc:
        logger.warning("TTS synthesis failed (returning text + transcript): %s", exc)

    return response


@app.get("/api/employees")
def list_employees() -> list[dict[str, Any]]:
    """List non-sensitive employee choices for the UI switcher."""
    try:
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT employee_id, full_name, role_title, department, office_location
                FROM employees
                ORDER BY employee_id ASC
                """
            )
            return cur.fetchall()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/employees/{employee_id}/summary")
def get_employee_summary(employee_id: str) -> dict[str, Any]:
    """Return live non-sensitive profile, leave balances, pending leaves, IT assets, and tickets."""
    emp_id = employee_id.strip().upper()
    try:
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT e.employee_id, e.full_name, e.work_email, e.department,
                       e.role_title, e.manager_id, m.full_name AS manager_name,
                       e.office_location, e.employment_type, e.join_date::text, e.status
                FROM employees e
                LEFT JOIN employees m ON e.manager_id = m.employee_id
                WHERE e.employee_id = %s
                """,
                (emp_id,),
            )
            profile = cur.fetchone()
            if not profile:
                raise HTTPException(status_code=404, detail=f"Employee {emp_id} not found.")

            cur.execute(
                """
                SELECT leave_year,
                       annual_total, annual_used, (annual_total - annual_used) AS annual_remaining,
                       sick_total, sick_used, (sick_total - sick_used) AS sick_remaining,
                       casual_total, casual_used, (casual_total - casual_used) AS casual_remaining,
                       comp_off_total, comp_off_used, (comp_off_total - comp_off_used) AS comp_off_remaining
                FROM leave_balances
                WHERE employee_id = %s
                ORDER BY leave_year DESC
                LIMIT 1
                """,
                (emp_id,),
            )
            leave_balance = cur.fetchone()

            cur.execute(
                """
                SELECT request_id, leave_type, start_date::text, end_date::text,
                       days_count::float, status, reason
                FROM leave_requests
                WHERE employee_id = %s
                ORDER BY start_date DESC
                LIMIT 6
                """,
                (emp_id,),
            )
            leave_requests = cur.fetchall()

            cur.execute(
                """
                SELECT asset_id, asset_type, model_name, assigned_date::text,
                       warranty_expiry::text, asset_status
                FROM it_assets
                WHERE employee_id = %s
                ORDER BY assigned_date ASC
                """,
                (emp_id,),
            )
            assets = cur.fetchall()

            cur.execute(
                """
                SELECT ticket_id, category, priority, summary, status, external_ref, created_at::text
                FROM tickets
                WHERE employee_id = %s
                ORDER BY created_at DESC
                LIMIT 10
                """,
                (emp_id,),
            )
            tickets = cur.fetchall()

        total_remaining = 0
        if leave_balance:
            total_remaining = (
                leave_balance["annual_remaining"]
                + leave_balance["sick_remaining"]
                + leave_balance["casual_remaining"]
                + leave_balance["comp_off_remaining"]
            )
        return {
            "profile": profile,
            "leave_balance": leave_balance,
            "total_leave_remaining": total_remaining,
            "leave_requests": leave_requests,
            "assets": assets,
            "tickets": tickets,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/tickets")
def list_tickets(limit: int = 30, employee_id: str | None = None) -> list[dict[str, Any]]:
    """List recent HR/IT support tickets stored in Postgres (optionally filtered by employee)."""
    safe_limit = max(1, min(limit, 100))
    try:
        with get_conn() as conn, conn.cursor() as cur:
            if employee_id:
                cur.execute(
                    """
                    SELECT t.ticket_id, t.employee_id, e.full_name, t.category, t.priority,
                           t.summary, t.description, t.status, t.external_ref, t.created_at::text
                    FROM tickets t
                    LEFT JOIN employees e ON t.employee_id = e.employee_id
                    WHERE t.employee_id = %s
                    ORDER BY t.created_at DESC
                    LIMIT %s
                    """,
                    (employee_id.strip().upper(), safe_limit),
                )
            else:
                cur.execute(
                    """
                    SELECT t.ticket_id, t.employee_id, e.full_name, t.category, t.priority,
                           t.summary, t.description, t.status, t.external_ref, t.created_at::text
                    FROM tickets t
                    LEFT JOIN employees e ON t.employee_id = e.employee_id
                    ORDER BY t.created_at DESC
                    LIMIT %s
                    """,
                    (safe_limit,),
                )
            return cur.fetchall()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/audit-log")
def list_audit_logs(limit: int = 30) -> list[dict[str, Any]]:
    """Return recent security and observability audit records."""
    safe_limit = max(1, min(limit, 100))
    try:
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT log_id, session_id, channel, employee_id, user_query_redacted,
                       status, injection_flagged, out_of_scope, pii_redacted,
                       pii_types, tools_used, ticket_id, latency_ms, created_at::text
                FROM audit_logs
                ORDER BY created_at DESC
                LIMIT %s
                """,
                (safe_limit,),
            )
            return cur.fetchall()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/ingest")
def trigger_ingest(force: bool = False) -> dict[str, int]:
    """Manually re-index HR/IT policy markdown files into pgvector."""
    return ingest_knowledge_base(force=force)
