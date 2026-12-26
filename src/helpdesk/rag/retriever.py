"""Hybrid RAG retriever combining pgvector cosine similarity and Postgres FTS via RRF."""

from __future__ import annotations

import logging
import time

from helpdesk.config import get_settings
from helpdesk.db import get_conn
from helpdesk.models import SourceCitation
from helpdesk.rag.embeddings import embed_texts

logger = logging.getLogger(__name__)

RRF_K = 60


def hybrid_search(
    query: str,
    top_k: int | None = None,
    min_similarity: float | None = None,
) -> tuple[list[SourceCitation], float, bool]:
    """Retrieve grounded policy citations using Reciprocal Rank Fusion (vector + keyword).

    Returns:
        (citations, latency_ms, low_confidence)
    """
    settings = get_settings()
    k = top_k or settings.rag_top_k
    threshold = min_similarity if min_similarity is not None else settings.rag_min_similarity

    t0 = time.perf_counter()
    query_vec = embed_texts([query])[0]

    fetch_k = max(k * 2, 10)
    with get_conn() as conn, conn.cursor() as cur:
        # Vector similarity search (pgvector cosine distance)
        cur.execute(
            """
            SELECT chunk_id, doc_name, section, content,
                   GREATEST(0.0, LEAST(1.0, 1 - (embedding <=> %s::vector))) AS similarity
            FROM policy_chunks
            ORDER BY embedding <=> %s::vector
            LIMIT %s
            """,
            (query_vec, query_vec, fetch_k),
        )
        vec_rows = cur.fetchall()

        # Lexical full-text search (Postgres tsvector)
        cur.execute(
            """
            SELECT chunk_id, doc_name, section, content,
                   ts_rank_cd(fts_vector, websearch_to_tsquery('english', %s)) AS fts_rank
            FROM policy_chunks
            WHERE fts_vector @@ websearch_to_tsquery('english', %s)
            ORDER BY fts_rank DESC
            LIMIT %s
            """,
            (query, query, fetch_k),
        )
        fts_rows = cur.fetchall()

    # Merge via Reciprocal Rank Fusion (RRF)
    merged: dict[str, dict[str, object]] = {}
    for rank, row in enumerate(vec_rows, start=1):
        cid = row["chunk_id"]
        entry = merged.setdefault(
            cid,
            {
                "chunk_id": cid,
                "doc_name": row["doc_name"],
                "section": row["section"],
                "content": row["content"],
                "similarity": float(row["similarity"]),
                "rrf_score": 0.0,
            },
        )
        entry["similarity"] = max(float(entry["similarity"]), float(row["similarity"]))
        entry["rrf_score"] = float(entry["rrf_score"]) + 1.0 / (RRF_K + rank)

    for rank, row in enumerate(fts_rows, start=1):
        cid = row["chunk_id"]
        entry = merged.setdefault(
            cid,
            {
                "chunk_id": cid,
                "doc_name": row["doc_name"],
                "section": row["section"],
                "content": row["content"],
                "similarity": 0.0,
                "rrf_score": 0.0,
            },
        )
        entry["rrf_score"] = float(entry["rrf_score"]) + 1.0 / (RRF_K + rank)

    ranked = sorted(
        merged.values(),
        key=lambda x: (float(x["rrf_score"]), float(x["similarity"])),
        reverse=True,
    )[:k]

    best_sim = max((float(item["similarity"]) for item in ranked), default=0.0)
    low_confidence = (not ranked) or (best_sim < threshold)

    citations = [
        SourceCitation(
            chunk_id=str(item["chunk_id"]),
            doc_name=str(item["doc_name"]),
            section=str(item["section"]),
            excerpt=str(item["content"])[:500].strip(),
            similarity=round(float(item["similarity"]), 3),
            rrf_score=round(float(item["rrf_score"]), 5),
        )
        for item in ranked
        if float(item["similarity"]) >= threshold or (item["rrf_score"] > 0.016 and not low_confidence)
    ]

    # Always keep none if low confidence so caller clearly refuses to hallucinate
    if low_confidence:
        citations = []

    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    return citations, latency_ms, low_confidence
