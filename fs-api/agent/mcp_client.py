"""MCP Client and Tool Adapter Layer.

Bridges the Ticket Assistant Agent to the Model Context Protocol (MCP) tools.
Provides structured timing, error recovery, permission scoping, and audit logging
for all three tools:
1. search_tickets (read-only)
2. get_ticket (read-only, role-scoped)
3. add_comment (governed write, requires explicit approved=True)
"""

from datetime import datetime, timezone
import time
from typing import Any
import uuid

from agent.mcp_logger import log_event
from database import SessionLocal
from models import Comment, Ticket, User, UserRole


class MCPClientAdapter:
    """Client adapter executing MCP tools with permission verification and audit logging."""

    def __init__(self, session_factory=SessionLocal):
        self.session_factory = session_factory

    def search_tickets(
        self,
        keyword: str | None = None,
        status: str | None = None,
        user_id: int | None = None,
        user_role: str | None = None,
        correlation_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """MCP Tool: search_tickets.

        Performs read-only search over tickets, filtering to the user's tickets
        if user_role is 'employee'.
        """
        cid = correlation_id or str(uuid.uuid4())
        start_time = time.perf_counter()
        db = self.session_factory()
        try:
            query = db.query(Ticket)

            # Role-based scoping: standard employees can only discover their own tickets
            if user_id is not None and user_role != UserRole.SUPPORT_STAFF.value:
                query = query.filter(Ticket.user_id == user_id)

            if status and status.strip():
                raw = status.strip()
                norm = raw.lower().replace(" ", "_")
                query = query.filter(Ticket.status.ilike(raw) | Ticket.status.ilike(norm))

            if keyword and keyword.strip():
                term = f"%{keyword.strip()}%"
                query = query.filter(Ticket.title.ilike(term) | Ticket.description.ilike(term))

            tickets = query.all()
            results = [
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

            duration_ms = (time.perf_counter() - start_time) * 1000
            log_event(
                correlation_id=cid,
                event_type="tool_call",
                user_id=user_id,
                tool_name="search_tickets",
                duration_ms=round(duration_ms, 2),
                status="success",
                details={
                    "keyword": keyword,
                    "status": status,
                    "results_count": len(results),
                },
            )
            return results
        except Exception as exc:
            duration_ms = (time.perf_counter() - start_time) * 1000
            log_event(
                correlation_id=cid,
                event_type="tool_call",
                user_id=user_id,
                tool_name="search_tickets",
                duration_ms=round(duration_ms, 2),
                status="error",
                details={"error": str(exc)},
            )
            raise
        finally:
            db.close()

    def get_ticket(
        self,
        ticket_id: int,
        requesting_user_id: int | None = None,
        requesting_user_role: str | None = None,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        """MCP Tool: get_ticket.

        Retrieves complete ticket metadata and description. Enforces role-based
        access control: non-support staff cannot read other users' tickets.
        """
        cid = correlation_id or str(uuid.uuid4())
        start_time = time.perf_counter()
        db = self.session_factory()
        try:
            ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
            if not ticket:
                duration_ms = (time.perf_counter() - start_time) * 1000
                log_event(
                    correlation_id=cid,
                    event_type="tool_call",
                    user_id=requesting_user_id,
                    tool_name="get_ticket",
                    duration_ms=round(duration_ms, 2),
                    status="error",
                    details={"ticket_id": ticket_id, "error": "Not Found"},
                )
                return {"error": f"Ticket #{ticket_id} was not found."}

            # Enforce access authorization
            if (
                requesting_user_id is not None
                and requesting_user_role != UserRole.SUPPORT_STAFF.value
                and ticket.user_id != requesting_user_id
            ):
                duration_ms = (time.perf_counter() - start_time) * 1000
                log_event(
                    correlation_id=cid,
                    event_type="tool_call",
                    user_id=requesting_user_id,
                    tool_name="get_ticket",
                    duration_ms=round(duration_ms, 2),
                    status="rejected",
                    details={
                        "ticket_id": ticket_id,
                        "error": "Unauthorized cross-user access attempt",
                    },
                )
                return {
                    "error": f"Access denied: You do not have permission to view ticket #{ticket_id}."
                }

            result = {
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

            duration_ms = (time.perf_counter() - start_time) * 1000
            log_event(
                correlation_id=cid,
                event_type="tool_call",
                user_id=requesting_user_id,
                tool_name="get_ticket",
                duration_ms=round(duration_ms, 2),
                status="success",
                details={"ticket_id": ticket_id, "ticket_title": ticket.title},
            )
            return result
        except Exception as exc:
            duration_ms = (time.perf_counter() - start_time) * 1000
            log_event(
                correlation_id=cid,
                event_type="tool_call",
                user_id=requesting_user_id,
                tool_name="get_ticket",
                duration_ms=round(duration_ms, 2),
                status="error",
                details={"ticket_id": ticket_id, "error": str(exc)},
            )
            raise
        finally:
            db.close()

    def add_comment(
        self,
        ticket_id: int,
        message: str,
        user_id: int,
        approved: bool = False,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        """MCP Tool: add_comment (Governed Write Operation).

        Persists a comment strictly after verifying approved=True.
        If approved=False, returns an error immediately with ZERO database mutations.
        """
        cid = correlation_id or str(uuid.uuid4())
        start_time = time.perf_counter()

        if not approved:
            duration_ms = (time.perf_counter() - start_time) * 1000
            log_event(
                correlation_id=cid,
                event_type="tool_call",
                user_id=user_id,
                tool_name="add_comment",
                duration_ms=round(duration_ms, 2),
                status="rejected",
                details={
                    "ticket_id": ticket_id,
                    "reason": "Human approval missing or rejected. Database write cancelled.",
                },
            )
            return {
                "success": False,
                "error": "Action cancelled: Human approval is strictly required before persisting a comment.",
            }

        if not message or not message.strip():
            return {"success": False, "error": "Comment message cannot be empty."}

        db = self.session_factory()
        try:
            ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
            if not ticket:
                duration_ms = (time.perf_counter() - start_time) * 1000
                log_event(
                    correlation_id=cid,
                    event_type="tool_call",
                    user_id=user_id,
                    tool_name="add_comment",
                    duration_ms=round(duration_ms, 2),
                    status="error",
                    details={"ticket_id": ticket_id, "error": "Ticket does not exist"},
                )
                return {"success": False, "error": f"Ticket #{ticket_id} does not exist."}

            new_comment = Comment(
                ticket_id=ticket.id,
                user_id=user_id,
                message=message.strip(),
            )
            db.add(new_comment)
            db.commit()
            db.refresh(new_comment)

            duration_ms = (time.perf_counter() - start_time) * 1000
            log_event(
                correlation_id=cid,
                event_type="tool_call",
                user_id=user_id,
                tool_name="add_comment",
                duration_ms=round(duration_ms, 2),
                status="success",
                details={
                    "ticket_id": ticket.id,
                    "comment_id": new_comment.id,
                    "author_user_id": user_id,
                },
            )

            return {
                "success": True,
                "comment_id": new_comment.id,
                "ticket_id": ticket.id,
                "user_id": user_id,
                "message": new_comment.message,
                "created_at": new_comment.created_at.isoformat() if new_comment.created_at else None,
            }
        except Exception as exc:
            db.rollback()
            duration_ms = (time.perf_counter() - start_time) * 1000
            log_event(
                correlation_id=cid,
                event_type="tool_call",
                user_id=user_id,
                tool_name="add_comment",
                duration_ms=round(duration_ms, 2),
                status="error",
                details={"ticket_id": ticket_id, "error": str(exc)},
            )
            raise
        finally:
            db.close()


# Default singleton adapter instance
mcp_client = MCPClientAdapter()
