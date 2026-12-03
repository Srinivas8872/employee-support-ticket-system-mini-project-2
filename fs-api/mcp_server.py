"""Activity 04: Employee Support Ticket MCP Server.

Provides a Model Context Protocol (MCP) interface over stdio, exposing
read-only ticket search functionality against the Employee Support Ticket
SQLite database.
"""

import sys
from pathlib import Path
from typing import Any

# Ensure fs-api directory is in sys.path
FS_API_DIR = Path(__file__).resolve().parent
if str(FS_API_DIR) not in sys.path:
    sys.path.insert(0, str(FS_API_DIR))

try:
    from mcp.server.fastmcp import FastMCP
except (ImportError, ModuleNotFoundError):
    # In mcp 2.x+, FastMCP was renamed to MCPServer
    from mcp.server.mcpserver import MCPServer as FastMCP

from database import SessionLocal  # noqa: E402
from models import Comment, Ticket, UserRole  # noqa: E402

# -----------------------------------------------------------------------------
# MCP Server Initialization
# -----------------------------------------------------------------------------
mcp = FastMCP("Employee Support Ticket MCP Server")


# -----------------------------------------------------------------------------
# 1. Read-Only Tool: search_tickets
# -----------------------------------------------------------------------------
@mcp.tool()
def search_tickets(
    status: str | None = None,
    keyword: str | None = None,
    user_id: int | None = None,
    user_role: str | None = None,
) -> list[dict[str, Any]]:
    """Search and filter tickets by status or keyword in title and description.

    Args:
        status: Optional status filter ('open', 'in_progress', 'resolved', 'closed').
        keyword: Optional search term to match within ticket title or description.
        user_id: Optional authenticated user ID to scope search results.
        user_role: Optional authenticated user role ('employee' or 'support_staff').

    Returns:
        List of matching ticket dictionaries containing id, title, category,
        priority, status, and user_id.
    """
    db = SessionLocal()
    try:
        query = db.query(Ticket)
        # Role-based scoping: standard employees only see their own tickets
        if user_id is not None and user_role != UserRole.SUPPORT_STAFF.value:
            query = query.filter(Ticket.user_id == user_id)

        if status and status.strip():
            raw_status = status.strip()
            norm_status = raw_status.lower().replace(" ", "_")
            query = query.filter(
                Ticket.status.ilike(raw_status) | Ticket.status.ilike(norm_status)
            )
        if keyword and keyword.strip():
            term = f"%{keyword.strip()}%"
            query = query.filter(Ticket.title.ilike(term) | Ticket.description.ilike(term))

        tickets = query.all()
        return [
            {
                "id": t.id,
                "title": t.title,
                "category": t.category,
                "priority": t.priority,
                "status": t.status,
                "user_id": t.user_id,
            }
            for t in tickets
        ]
    finally:
        db.close()


# -----------------------------------------------------------------------------
# 2. Read-Only Tool: get_ticket
# -----------------------------------------------------------------------------
@mcp.tool()
def get_ticket(
    ticket_id: int,
    requesting_user_id: int | None = None,
    requesting_user_role: str | None = None,
) -> dict[str, Any]:
    """Retrieve detailed information for a specific ticket by its integer ID.

    Args:
        ticket_id: Unique integer ID of the ticket to retrieve.
        requesting_user_id: Optional ID of user requesting access.
        requesting_user_role: Optional role of requesting user ('employee' or 'support_staff').

    Returns:
        Dictionary containing ticket details, metadata, status, priority, and category.
    """
    db = SessionLocal()
    try:
        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if not ticket:
            return {"error": f"Ticket #{ticket_id} was not found."}

        # Authorization check: non-support staff cannot inspect other employees' tickets
        if (
            requesting_user_id is not None
            and requesting_user_role != UserRole.SUPPORT_STAFF.value
            and ticket.user_id != requesting_user_id
        ):
            return {
                "error": f"Access denied: You do not have permission to view ticket #{ticket_id}."
            }

        return {
            "id": ticket.id,
            "title": ticket.title,
            "description": ticket.description,
            "category": ticket.category,
            "priority": ticket.priority,
            "status": ticket.status,
            "user_id": ticket.user_id,
            "sla_deadline": ticket.sla_deadline.isoformat() if ticket.sla_deadline else None,
            "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
            "updated_at": ticket.updated_at.isoformat() if ticket.updated_at else None,
        }
    finally:
        db.close()


# -----------------------------------------------------------------------------
# 3. Governed Write Tool: add_comment
# -----------------------------------------------------------------------------
@mcp.tool()
def add_comment(
    ticket_id: int,
    message: str,
    user_id: int,
    approved: bool = False,
) -> dict[str, Any]:
    """Add a comment to an existing support ticket. Requires explicit human approval.

    Args:
        ticket_id: Unique integer ID of the ticket.
        message: The comment text to add.
        user_id: Authenticated author ID from application context (never from arbitrary model input).
        approved: Whether explicit human approval has been granted. Must be True to persist.

    Returns:
        Confirmation dictionary with created comment ID, ticket ID, and timestamp.
    """
    if not approved:
        return {
            "success": False,
            "error": "Action cancelled: Human approval is strictly required before persisting a comment.",
        }

    if not message or not message.strip():
        return {"success": False, "error": "Comment message cannot be empty."}

    db = SessionLocal()
    try:
        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if not ticket:
            return {"success": False, "error": f"Ticket #{ticket_id} does not exist."}

        new_comment = Comment(
            ticket_id=ticket.id,
            user_id=user_id,
            message=message.strip(),
        )
        db.add(new_comment)
        db.commit()
        db.refresh(new_comment)

        return {
            "success": True,
            "comment_id": new_comment.id,
            "ticket_id": ticket.id,
            "user_id": user_id,
            "message": new_comment.message,
            "created_at": new_comment.created_at.isoformat() if new_comment.created_at else None,
        }
    finally:
        db.close()


if __name__ == "__main__":
    mcp.run(transport="stdio")
