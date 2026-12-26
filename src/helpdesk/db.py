"""PostgreSQL connection helpers with safe parameterized access."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from helpdesk.config import get_settings

_pool: ConnectionPool | None = None


def _configure_connection(conn: psycopg.Connection) -> None:
    """Register pgvector adapter on every pooled connection."""
    try:
        register_vector(conn)
    except Exception:
        # Allows initial schema check before vector extension is created.
        pass


def get_pool() -> ConnectionPool:
    """Return lazily initialized global psycopg connection pool."""
    global _pool
    if _pool is None:
        settings = get_settings()
        _pool = ConnectionPool(
            conninfo=settings.database_url,
            min_size=1,
            max_size=10,
            open=True,
            kwargs={"row_factory": dict_row},
            configure=_configure_connection,
        )
    return _pool


def close_pool() -> None:
    """Cleanly close the global connection pool."""
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def get_conn() -> Iterator[psycopg.Connection]:
    """Yield a pooled PostgreSQL connection."""
    pool = get_pool()
    with pool.connection() as conn:
        yield conn


def check_db_health() -> dict[str, object]:
    """Run lightweight database + pgvector health check."""
    try:
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1 AS ok")
            cur.execute("SELECT COUNT(*) AS cnt FROM employees")
            employees = cur.fetchone()["cnt"]
            cur.execute("SELECT COUNT(*) AS cnt FROM policy_chunks")
            chunks = cur.fetchone()["cnt"]
            cur.execute("SELECT COUNT(*) AS cnt FROM tickets")
            tickets = cur.fetchone()["cnt"]
            return {
                "connected": True,
                "employees": employees,
                "policy_chunks": chunks,
                "tickets": tickets,
            }
    except Exception as exc:
        return {"connected": False, "error": str(exc)}
