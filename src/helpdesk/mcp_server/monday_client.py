"""Optional monday.com GraphQL integration for syncing helpdesk tickets."""

from __future__ import annotations

import json
import logging

import httpx

from helpdesk.config import get_settings

logger = logging.getLogger(__name__)

MONDAY_API_URL = "https://api.monday.com/v2"


def sync_ticket_to_monday(
    ticket_id: str,
    employee_id: str,
    category: str,
    priority: str,
    summary: str,
    description: str,
) -> str | None:
    """Create a monday.com item if credentials are configured.

    Returns the monday.com item ID on success, or None if unconfigured or on failure.
    """
    settings = get_settings()
    if not settings.monday_configured:
        return None

    item_name = f"[{ticket_id}][{category}][{priority}] {summary} ({employee_id})"
    query = """
    mutation ($boardId: ID!, $itemName: String!, $columnValues: JSON!) {
      create_item(board_id: $boardId, item_name: $itemName, column_values: $columnValues) {
        id
      }
    }
    """
    variables = {
        "boardId": str(settings.monday_board_id),
        "itemName": item_name[:250],
        "columnValues": json.dumps({}),
    }

    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(
                MONDAY_API_URL,
                headers={
                    "Authorization": settings.monday_api_token,
                    "Content-Type": "application/json",
                },
                json={"query": query, "variables": variables},
            )
            resp.raise_for_status()
            payload = resp.json()
            item_id = payload.get("data", {}).get("create_item", {}).get("id")
            if item_id:
                logger.info("Synced %s to monday.com item %s", ticket_id, item_id)
                return f"monday:{item_id}"
            logger.warning("monday.com response missing item id: %s", payload)
            return None
    except Exception as exc:
        logger.warning("Failed to sync ticket %s to monday.com: %s", ticket_id, exc)
        return None
