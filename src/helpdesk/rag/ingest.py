"""Section-aware Markdown chunker and idempotent pgvector ingestion pipeline."""

from __future__ import annotations

import hashlib
import logging
import re
from dataclasses import dataclass
from pathlib import Path

from helpdesk.config import get_settings
from helpdesk.rag.embeddings import embed_texts

logger = logging.getLogger(__name__)

HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")


@dataclass(frozen=True)
class PolicyChunk:
    chunk_id: str
    doc_name: str
    category: str
    section: str
    content: str
    content_hash: str


def _infer_category(doc_name: str) -> str:
    lower = doc_name.lower()
    if lower.startswith("hr_"):
        return "HR"
    if lower.startswith("it_"):
        return "IT"
    return "GENERAL"


def chunk_markdown(path: Path, max_chars: int = 1200) -> list[PolicyChunk]:
    """Split a Markdown policy document into section-preserving chunks."""
    text = path.read_text(encoding="utf-8")
    doc_name = path.name
    category = _infer_category(doc_name)

    doc_title = path.stem.replace("_", " ").title()
    current_section = doc_title
    buffer: list[str] = []
    sections: list[tuple[str, str]] = []

    for line in text.splitlines():
        match = HEADING_RE.match(line)
        if match:
            level = len(match.group(1))
            heading = match.group(2).strip()
            if buffer:
                body = "\n".join(buffer).strip()
                if body:
                    sections.append((current_section, body))
                buffer = []
            if level == 1:
                doc_title = heading
                current_section = heading
            else:
                current_section = heading
        else:
            buffer.append(line)

    if buffer:
        body = "\n".join(buffer).strip()
        if body:
            sections.append((current_section, body))

    chunks: list[PolicyChunk] = []
    for sec_idx, (section, body) in enumerate(sections, start=1):
        # Sub-split very long sections on blank lines while preserving section label
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
        sub_buf = ""
        part_idx = 1

        def _flush(part_text: str, part_num: int, sec: str = section, s_idx: int = sec_idx) -> None:
            full_text = f"[{doc_title} — {sec}]\n{part_text.strip()}"
            digest = hashlib.sha256(full_text.encode("utf-8")).hexdigest()[:16]
            chunk_id = f"{path.stem}::s{s_idx}::p{part_num}"
            chunks.append(
                PolicyChunk(
                    chunk_id=chunk_id,
                    doc_name=doc_name,
                    category=category,
                    section=sec,
                    content=full_text,
                    content_hash=digest,
                )
            )

        for para in paragraphs:
            if sub_buf and len(sub_buf) + len(para) + 2 > max_chars:
                _flush(sub_buf, part_idx)
                part_idx += 1
                sub_buf = para
            else:
                sub_buf = f"{sub_buf}\n\n{para}" if sub_buf else para

        if sub_buf:
            _flush(sub_buf, part_idx)

    return chunks


def load_all_chunks(kb_dir: Path | None = None) -> list[PolicyChunk]:
    """Load and chunk every Markdown file in the knowledge base directory."""
    settings = get_settings()
    target_dir = kb_dir or settings.knowledge_base_dir
    if not target_dir.exists():
        raise FileNotFoundError(f"Knowledge base directory not found: {target_dir}")

    all_chunks: list[PolicyChunk] = []
    for md_file in sorted(target_dir.glob("*.md")):
        all_chunks.extend(chunk_markdown(md_file))
    return all_chunks


def ingest_knowledge_base(force: bool = False) -> dict[str, int]:
    """Embed and upsert policy chunks into PostgreSQL pgvector (idempotent by hash)."""
    settings = get_settings()
    if not settings.embeddings_ready:
        logger.warning("Skipping RAG ingestion: embedding provider is not configured.")
        return {"total_chunks": 0, "embedded": 0, "skipped": 0}

    from helpdesk.db import get_conn

    chunks = load_all_chunks()
    if not chunks:
        return {"total_chunks": 0, "embedded": 0, "skipped": 0}

    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT chunk_id, content_hash FROM policy_chunks")
        existing = {row["chunk_id"]: row["content_hash"] for row in cur.fetchall()}

    to_embed = [
        c for c in chunks if force or existing.get(c.chunk_id) != c.content_hash
    ]
    skipped = len(chunks) - len(to_embed)

    if to_embed:
        vectors = embed_texts([c.content for c in to_embed])

        with get_conn() as conn, conn.cursor() as cur:
            for chunk, vec in zip(to_embed, vectors, strict=True):
                cur.execute(
                    """
                    INSERT INTO policy_chunks (chunk_id, doc_name, category, section, content, content_hash, embedding, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s::vector, NOW())
                    ON CONFLICT (chunk_id) DO UPDATE SET
                        doc_name = EXCLUDED.doc_name,
                        category = EXCLUDED.category,
                        section = EXCLUDED.section,
                        content = EXCLUDED.content,
                        content_hash = EXCLUDED.content_hash,
                        embedding = EXCLUDED.embedding,
                        updated_at = NOW()
                    """,
                    (
                        chunk.chunk_id,
                        chunk.doc_name,
                        chunk.category,
                        chunk.section,
                        chunk.content,
                        chunk.content_hash,
                        vec,
                    ),
                )
            # Prune stale chunks removed from disk
            valid_ids = [c.chunk_id for c in chunks]
            cur.execute("DELETE FROM policy_chunks WHERE NOT (chunk_id = ANY(%s))", (valid_ids,))
            conn.commit()

    logger.info(
        "RAG ingestion complete: total=%d embedded=%d skipped=%d",
        len(chunks),
        len(to_embed),
        skipped,
    )
    return {"total_chunks": len(chunks), "embedded": len(to_embed), "skipped": skipped}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(ingest_knowledge_base(force=False))
