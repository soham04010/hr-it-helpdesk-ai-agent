"""FastMCP server backed by PostgreSQL for employee HR/IT lookups and ticket creation.

Security design:
- ZERO arbitrary SQL execution tools.
- Every tool validates inputs and executes parameterized queries only.
- Sensitive PII columns (home_address, gov_id_number, bank_account, personal_email,
  phone_number, annual_salary_inr, date_of_birth) are excluded from standard projections.
- Supports both `streamable-http` (Docker / remote) and `stdio` (local MCP clients).
"""

from __future__ import annotations

import argparse
import re
import secrets
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP

from helpdesk.config import get_settings
from helpdesk.db import get_conn
from helpdesk.mcp_server.monday_client import sync_ticket_to_monday

EMPLOYEE_ID_RE = re.compile(r"^E\d{3,5}$")

settings = get_settings()
mcp = FastMCP(
    name="goaified-hr-it-postgres",
    instructions=(
        "Read-only HR/IT employee lookup tools and ticket creation backed by PostgreSQL. "
        "Employee IDs follow the format E101, E102, etc. Never invent employee data."
    ),
    host=settings.mcp_host,
    port=settings.mcp_port,
    stateless_http=True,
    json_response=True,
)


def _validate_employee_id(employee_id: str) -> str:
    cleaned = employee_id.strip().upper()
    if not EMPLOYEE_ID_RE.match(cleaned):
        raise ValueError(f"Invalid employee_id '{employee_id}'. Expected format like E102.")
    return cleaned


@mcp.tool()
def get_employee_profile(employee_id: str) -> dict[str, Any]:
    """Look up non-sensitive organizational profile info for an employee (name, role, department, manager, office)."""
    emp_id = _validate_employee_id(employee_id)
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
        row = cur.fetchone()
    if not row:
        return {"found": False, "error": f"No employee found with ID {emp_id}."}
    return {"found": True, **row}


@mcp.tool()
def get_leave_balance(employee_id: str, year: int = 2026) -> dict[str, Any]:
    """Get remaining Annual, Sick, Casual, and Comp-Off leave balances for an employee in a given year."""
    emp_id = _validate_employee_id(employee_id)
    if not (2020 <= year <= 2035):
        return {"found": False, "error": "Year must be between 2020 and 2035."}

    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT e.employee_id, e.full_name, e.employment_type,
                   lb.leave_year,
                   lb.annual_total, lb.annual_used,
                   (lb.annual_total - lb.annual_used) AS annual_remaining,
                   lb.sick_total, lb.sick_used,
                   (lb.sick_total - lb.sick_used) AS sick_remaining,
                   lb.casual_total, lb.casual_used,
                   (lb.casual_total - lb.casual_used) AS casual_remaining,
                   lb.comp_off_total, lb.comp_off_used,
                   (lb.comp_off_total - lb.comp_off_used) AS comp_off_remaining
            FROM employees e
            JOIN leave_balances lb ON e.employee_id = lb.employee_id
            WHERE e.employee_id = %s AND lb.leave_year = %s
            """,
            (emp_id, year),
        )
        row = cur.fetchone()
    if not row:
        return {"found": False, "error": f"No leave balance found for {emp_id} in {year}."}
    total_remaining = (
        row["annual_remaining"]
        + row["sick_remaining"]
        + row["casual_remaining"]
        + row["comp_off_remaining"]
    )
    return {"found": True, **row, "total_remaining": total_remaining}


@mcp.tool()
def get_leave_history(employee_id: str, limit: int = 10) -> dict[str, Any]:
    """List recent and pending leave requests for an employee."""
    emp_id = _validate_employee_id(employee_id)
    safe_limit = max(1, min(int(limit), 25))
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT request_id, leave_type, start_date::text, end_date::text,
                   days_count::float, status, reason
            FROM leave_requests
            WHERE employee_id = %s
            ORDER BY start_date DESC
            LIMIT %s
            """,
            (emp_id, safe_limit),
        )
        rows = cur.fetchall()
    return {"employee_id": emp_id, "count": len(rows), "requests": rows}


@mcp.tool()
def get_it_assets(employee_id: str) -> dict[str, Any]:
    """List laptops, monitors, YubiKeys, and other IT hardware assigned to an employee along with warranty dates."""
    emp_id = _validate_employee_id(employee_id)
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT asset_id, asset_type, model_name, serial_number,
                   assigned_date::text, warranty_expiry::text, asset_status
            FROM it_assets
            WHERE employee_id = %s
            ORDER BY assigned_date ASC
            """,
            (emp_id,),
        )
        rows = cur.fetchall()
    return {"employee_id": emp_id, "count": len(rows), "assets": rows}


@mcp.tool()
def list_employee_tickets(employee_id: str) -> dict[str, Any]:
    """List HR and IT support tickets filed by a specific employee."""
    emp_id = _validate_employee_id(employee_id)
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT ticket_id, category, priority, summary, status, external_ref, created_at::text
            FROM tickets
            WHERE employee_id = %s
            ORDER BY created_at DESC
            LIMIT 20
            """,
            (emp_id,),
        )
        rows = cur.fetchall()
    return {"employee_id": emp_id, "count": len(rows), "tickets": rows}


@mcp.tool()
def search_team_directory(department: str = "") -> dict[str, Any]:
    """Search non-sensitive company directory (employee ID, name, role, department, office location)."""
    dept = department.strip()
    with get_conn() as conn, conn.cursor() as cur:
        if dept:
            cur.execute(
                """
                SELECT employee_id, full_name, role_title, department, office_location, work_email
                FROM employees
                WHERE LOWER(department) LIKE %s AND status = 'Active'
                ORDER BY employee_id ASC
                """,
                (f"%{dept.lower()}%",),
            )
        else:
            cur.execute(
                """
                SELECT employee_id, full_name, role_title, department, office_location, work_email
                FROM employees
                WHERE status = 'Active'
                ORDER BY employee_id ASC
                """
            )
        rows = cur.fetchall()
    return {"filter_department": dept or "ALL", "count": len(rows), "members": rows}


@mcp.tool()
def create_ticket(
    employee_id: str,
    category: Literal["HR", "IT"],
    priority: Literal["P1", "P2", "P3", "P4"],
    summary: str,
    description: str,
) -> dict[str, Any]:
    """Create a new HR or IT support ticket in PostgreSQL (and optionally sync to monday.com if configured)."""
    emp_id = _validate_employee_id(employee_id)
    clean_summary = summary.strip()[:200]
    clean_desc = description.strip()[:2000]
    if not clean_summary:
        return {"created": False, "error": "Ticket summary cannot be empty."}
    if not clean_desc:
        clean_desc = clean_summary

    ticket_id = f"TKT-{secrets.randbelow(9000) + 1000}"

    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT employee_id FROM employees WHERE employee_id = %s", (emp_id,))
        if not cur.fetchone():
            return {"created": False, "error": f"Unknown employee_id '{emp_id}'."}

        external_ref = sync_ticket_to_monday(
            ticket_id=ticket_id,
            employee_id=emp_id,
            category=category,
            priority=priority,
            summary=clean_summary,
            description=clean_desc,
        )

        cur.execute(
            """
            INSERT INTO tickets (ticket_id, employee_id, category, priority, summary, description, status, external_ref)
            VALUES (%s, %s, %s, %s, %s, %s, 'Open', %s)
            RETURNING ticket_id, employee_id, category, priority, summary, description, status, external_ref, created_at::text
            """,
            (ticket_id, emp_id, category, priority, clean_summary, clean_desc, external_ref),
        )
        row = cur.fetchone()
        conn.commit()

    return {
        "created": True,
        "backend": "postgres+monday" if external_ref else "postgres",
        "ticket": row,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run GoAified HR/IT Helpdesk MCP Server")
    parser.add_argument(
        "--transport",
        choices=["streamable-http", "stdio", "sse"],
        default="streamable-http",
        help="MCP transport protocol",
    )
    args = parser.parse_args()
    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()
