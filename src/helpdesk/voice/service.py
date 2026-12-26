"""Speech-to-text (Groq Whisper / OpenAI Whisper) and TTS (free edge-tts / OpenAI TTS)."""

from __future__ import annotations

import base64
import io
import re

from helpdesk.config import get_settings
from helpdesk.llm import get_openai_compat_client

ALLOWED_AUDIO_EXTENSIONS = {"webm", "wav", "mp3", "m4a", "ogg", "flac", "mp4"}

_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$")
_HR_LINE_RE = re.compile(r"^\s*[-=_*~]{3,}\s*$")
_MD_FILE_RE = re.compile(r"\b([a-z0-9]+(?:_[a-z0-9]+)*)\.md\b", re.IGNORECASE)
_URL_RE = re.compile(r"https?://\S+")


def _table_to_speech(lines: list[str]) -> str:
    """Convert Markdown table lines into natural spoken sentences without pipes or dashes."""
    data_rows: list[list[str]] = []
    for raw in lines:
        if _TABLE_SEP_RE.match(raw):
            continue
        cells = [c.strip() for c in raw.strip().strip("|").split("|")]
        if any(cells):
            data_rows.append(cells)

    if not data_rows:
        return ""
    if len(data_rows) == 1:
        return ", ".join(c for c in data_rows[0] if c) + "."

    headers = data_rows[0]
    spoken_rows: list[str] = []
    for row in data_rows[1:]:
        pairs: list[str] = []
        for idx, val in enumerate(row):
            if not val:
                continue
            header = headers[idx] if idx < len(headers) else ""
            if header and idx == 0:
                pairs.append(val)
            elif header:
                pairs.append(f"{header}: {val}")
            else:
                pairs.append(val)
        if pairs:
            spoken_rows.append(", ".join(pairs))
    return ". ".join(spoken_rows) + "."


def sanitize_for_speech(text: str) -> str:
    """Turn Markdown responses into smooth, natural prose suitable for TTS playback.

    Removes table borders (|---|), horizontal rules (---), pipes, raw markdown syntax,
    URLs, and `.md` filenames so TTS never reads "dash dash dash" or "pipe".
    """
    if not text:
        return ""

    # Normalize Unicode spaces & dashes
    cleaned = (
        text.replace("\u00a0", " ")
        .replace("\u202f", " ")
        .replace("\u2011", "-")
        .replace("\u2013", " to ")
        .replace("\u2014", ", ")
    )

    # Convert fenced code blocks to simple spoken mention
    cleaned = re.sub(r"```[\s\S]*?```", " ", cleaned)

    # Process line by line to convert tables cleanly and drop horizontal rules
    out_lines: list[str] = []
    table_buf: list[str] = []

    def _flush_table() -> None:
        nonlocal table_buf
        if table_buf:
            spoken = _table_to_speech(table_buf)
            if spoken:
                out_lines.append(spoken)
            table_buf = []

    for line in cleaned.splitlines():
        stripped = line.strip()
        if not stripped:
            _flush_table()
            continue
        if _HR_LINE_RE.match(stripped):
            _flush_table()
            continue
        # Detect Markdown table lines (contain pipes or separator dashes)
        if _TABLE_SEP_RE.match(stripped) or (stripped.count("|") >= 2):
            table_buf.append(stripped)
            continue
        _flush_table()
        # Drop leading bullet/numbered-list symbols cleanly
        stripped = re.sub(r"^(?:[-*•+]\s+|\d+\.\s+)", "", stripped)
        out_lines.append(stripped)
    _flush_table()

    spoken = " ".join(out_lines)

    # Remove markdown links (keep label) and raw URLs
    spoken = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", spoken)
    spoken = _URL_RE.sub("", spoken)

    # Make policy filenames natural (e.g., hr_leave_policy.md -> HR leave policy)
    def _friendly_doc(m: re.Match[str]) -> str:
        words = m.group(1).replace("_", " ").split()
        fixed = [w.upper() if w.lower() in ("hr", "it", "sla", "vpn", "mfa") else w for w in words]
        return " ".join(fixed)

    spoken = _MD_FILE_RE.sub(_friendly_doc, spoken)

    # Turn [REDACTED_EMAIL] -> "redacted email" BEFORE stripping underscores/brackets
    spoken = re.sub(
        r"\[\s*REDACTED_([A-Z_]+)\s*\]",
        lambda m: f"redacted {m.group(1).lower().replace('_', ' ')}",
        spoken,
    )

    # Strip remaining markdown/symbols and any repeated dashes/underscores/pipes/equals
    spoken = re.sub(r"[*_`#>|]+", " ", spoken)
    spoken = re.sub(r"[-=_~]{2,}", " ", spoken)
    spoken = re.sub(r"\s+([,.!?;:])", r"\1", spoken)
    spoken = re.sub(r"([,.!?;:]){2,}", r"\1", spoken)
    spoken = re.sub(r"\s+", " ", spoken).strip()

    return spoken[:1800]


def transcribe_audio(audio_bytes: bytes, filename: str = "recording.webm") -> str:
    """Transcribe uploaded audio bytes using Groq Whisper (free) or OpenAI Whisper."""
    settings = get_settings()
    if not settings.llm_configured:
        key_name = "GROQ_API_KEY" if settings.llm_provider == "groq" else "OPENAI_API_KEY"
        raise RuntimeError(f"{key_name} is not configured for Whisper STT.")

    max_bytes = settings.max_audio_mb * 1024 * 1024
    if not audio_bytes:
        raise ValueError("Audio payload is empty.")
    if len(audio_bytes) > max_bytes:
        raise ValueError(f"Audio file exceeds {settings.max_audio_mb} MB limit.")

    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "webm"
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        ext = "webm"

    buf = io.BytesIO(audio_bytes)
    buf.name = f"voice_input.{ext}"

    client = get_openai_compat_client()
    transcript = client.audio.transcriptions.create(
        model=settings.active_stt_model,
        file=buf,
        language="en",
    )
    return transcript.text.strip()


async def synthesize_speech(redacted_text: str) -> tuple[str, str]:
    """Convert already PII-redacted response text into base64-encoded MP3 audio."""
    settings = get_settings()
    spoken = sanitize_for_speech(redacted_text)
    if not spoken:
        spoken = "I have completed your request."

    if settings.tts_provider == "edge":
        import edge_tts

        communicate = edge_tts.Communicate(spoken, voice=settings.edge_tts_voice)
        chunks: list[bytes] = []
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                chunks.append(chunk["data"])
        mp3_bytes = b"".join(chunks)
        return base64.b64encode(mp3_bytes).decode("ascii"), "audio/mpeg"

    if not settings.openai_configured:
        raise RuntimeError("OPENAI_API_KEY is not configured for OpenAI TTS.")

    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key)
    audio_resp = client.audio.speech.create(
        model=settings.openai_tts_model,
        voice=settings.openai_tts_voice,
        input=spoken,
        response_format="mp3",
    )
    return base64.b64encode(audio_resp.content).decode("ascii"), "audio/mpeg"
