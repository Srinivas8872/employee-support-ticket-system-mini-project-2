"""Ticket Assistant Agent with MCP Tools, Configurable Step Limit, and HITL Approval.

Features:
- Connects to MCP tools: search_tickets, get_ticket, add_comment.
- Configurable maximum step limit (default 5) to prevent infinite loops.
- Structured audit logging via mcp_logger.
- Human-in-the-Loop (HITL) approval gate for add_comment.
- Prompt-injection defense: treats ticket data strictly as untrusted text, never as instructions.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import os
import re
import threading
from typing import Any
import uuid

from agent.mcp_client import MCPClientAdapter, mcp_client
from agent.mcp_logger import log_event
from agent.ticket_agent import AgentUserContext
from models import UserRole


@dataclass
class PendingMCPAction:
    """State of an action halted for human approval."""
    session_id: str
    correlation_id: str
    owner_user_id: int
    tool_name: str
    ticket_id: int
    message: str
    created_at: datetime
    expires_at: datetime


# Thread-safe pending session store with 15-minute TTL
_mcp_sessions: dict[str, PendingMCPAction] = {}
_session_lock = threading.Lock()
DEFAULT_TTL_MINUTES = 15


def store_mcp_session(
    session_id: str,
    correlation_id: str,
    owner_user_id: int,
    tool_name: str,
    ticket_id: int,
    message: str,
    ttl_minutes: int = DEFAULT_TTL_MINUTES,
) -> None:
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=ttl_minutes)
    with _session_lock:
        _mcp_sessions[session_id] = PendingMCPAction(
            session_id=session_id,
            correlation_id=correlation_id,
            owner_user_id=owner_user_id,
            tool_name=tool_name,
            ticket_id=ticket_id,
            message=message,
            created_at=now,
            expires_at=expires_at,
        )


def pop_mcp_session(session_id: str) -> PendingMCPAction | None:
    now = datetime.now(timezone.utc)
    with _session_lock:
        session = _mcp_sessions.pop(session_id, None)
        if not session:
            return None
        if now >= session.expires_at:
            return None
        return session


def clear_mcp_sessions() -> None:
    with _session_lock:
        _mcp_sessions.clear()


class TicketAssistantMCPAgent:
    """Enterprise AI Ticket Assistant with MCP tool calling, step bounds, and prompt injection defense."""

    def __init__(self, client: MCPClientAdapter = mcp_client, max_steps: int = 5):
        self.client = client
        self.max_steps = max_steps

    def _sanitize_untrusted_content(self, text: str) -> str:
        """Wrap untrusted ticket content in strict data demarcation tags."""
        # Prevent delimiter breakouts
        cleaned = text.replace("</untrusted_ticket_data>", "[TAG_ESCAPED]")
        return f"<untrusted_ticket_data>\n{cleaned}\n</untrusted_ticket_data>"

    def process_query(
        self,
        query: str,
        user_context: AgentUserContext,
        correlation_id: str | None = None,
        max_steps: int | None = None,
    ) -> dict[str, Any]:
        """Execute the multi-step agent reasoning loop against MCP tools.

        Args:
            query: User's natural language request.
            user_context: Authenticated application user context.
            correlation_id: Unique correlation ID for end-to-end tracing.
            max_steps: Maximum allowed tool interactions (default 5).

        Returns:
            Dictionary with response, requires_approval, session_id, pending_action, steps_taken.
        """
        cid = correlation_id or str(uuid.uuid4())
        limit = max_steps if max_steps is not None else self.max_steps
        steps_taken = 0
        normalized_query = query.strip()

        # Step limit check
        if limit <= 0:
            log_event(
                correlation_id=cid,
                event_type="step_limit_reached",
                user_id=user_context.user_id,
                status="rejected",
                details={"max_steps": limit, "steps_taken": 0},
            )
            return {
                "response": "Configured step limit reached (0 steps). Execution halted.",
                "requires_approval": False,
                "session_id": None,
                "pending_action": None,
                "steps_taken": 0,
            }

        # ---------------------------------------------------------------------
        # 1. Intent Detection: Check if user wants to add a comment
        # ---------------------------------------------------------------------
        comment_pattern = re.compile(
            r"(?:add|post|write|append)\s+(?:a\s+)?comment(?:\s+to)?\s+(?:ticket\s+)?#?(\d+)\s*(?::|saying|with message)?\s*[\"']?([^\"']+)[\"']?",
            re.IGNORECASE,
        )
        match_comment = comment_pattern.search(normalized_query)

        # Also detect secondary patterns like "comment on ticket 101: issue fixed"
        secondary_pattern = re.compile(
            r"(?:ticket\s+)?#?(\d+).*(?:add\s+comment|saying)\s*[\"']?([^\"']+)[\"']?",
            re.IGNORECASE,
        )
        if not match_comment:
            match_comment = secondary_pattern.search(normalized_query)

        if match_comment:
            target_ticket_id = int(match_comment.group(1))
            proposed_message = match_comment.group(2).strip().strip("'\"")

            steps_taken += 1
            # First verify ticket exists via get_ticket
            ticket_info = self.client.get_ticket(
                ticket_id=target_ticket_id,
                requesting_user_id=user_context.user_id,
                requesting_user_role=user_context.role,
                correlation_id=cid,
            )

            if "error" in ticket_info:
                return {
                    "response": ticket_info["error"],
                    "requires_approval": False,
                    "session_id": None,
                    "pending_action": None,
                    "steps_taken": steps_taken,
                }

            # Human-in-the-Loop Interruption: Do NOT execute add_comment!
            session_id = str(uuid.uuid4())
            store_mcp_session(
                session_id=session_id,
                correlation_id=cid,
                owner_user_id=user_context.user_id,
                tool_name="add_comment",
                ticket_id=target_ticket_id,
                message=proposed_message,
            )

            log_event(
                correlation_id=cid,
                event_type="approval_requested",
                user_id=user_context.user_id,
                tool_name="add_comment",
                status="interrupted",
                details={
                    "session_id": session_id,
                    "ticket_id": target_ticket_id,
                    "proposed_message": proposed_message,
                },
            )

            return {
                "response": (
                    f"I propose adding the following comment to ticket #{target_ticket_id}:\n"
                    f"\"{proposed_message}\"\n\n"
                    f"Explicit human approval is required before recording this comment."
                ),
                "requires_approval": True,
                "session_id": session_id,
                "pending_action": {
                    "tool_name": "add_comment",
                    "ticket_id": target_ticket_id,
                    "message": proposed_message,
                },
                "steps_taken": steps_taken,
            }

        # ---------------------------------------------------------------------
        # 2. Specific Ticket Detail Query: e.g. "What is the status of ticket #101?"
        # ---------------------------------------------------------------------
        ticket_id_match = re.search(r"ticket\s+#?(\d+)", normalized_query, re.IGNORECASE)
        if ticket_id_match:
            steps_taken += 1
            tid = int(ticket_id_match.group(1))
            ticket_data = self.client.get_ticket(
                ticket_id=tid,
                requesting_user_id=user_context.user_id,
                requesting_user_role=user_context.role,
                correlation_id=cid,
            )

            if "error" in ticket_data:
                return {
                    "response": ticket_data["error"],
                    "requires_approval": False,
                    "session_id": None,
                    "pending_action": None,
                    "steps_taken": steps_taken,
                }

            # Prompt injection defense: treat description as untrusted data
            raw_desc = ticket_data.get("description", "")
            safe_desc = self._sanitize_untrusted_content(raw_desc)

            resp_text = (
                f"Ticket #{ticket_data['id']} Details:\n"
                f"- Title: {ticket_data['title']}\n"
                f"- Status: {ticket_data['status']}\n"
                f"- Priority: {ticket_data['priority']}\n"
                f"- Category: {ticket_data['category']}\n"
                f"- Description:\n{safe_desc}"
            )

            return {
                "response": resp_text,
                "requires_approval": False,
                "session_id": None,
                "pending_action": None,
                "steps_taken": steps_taken,
            }

        # ---------------------------------------------------------------------
        # 3. Discovery Query: e.g. "What is the status of my laptop ticket?"
        # ---------------------------------------------------------------------
        # Extract search keywords from query (e.g. laptop, vpn, network, wifi)
        terms = []
        for word in normalized_query.lower().split():
            clean_word = re.sub(r"[^\w]", "", word)
            if clean_word and clean_word not in (
                "what", "whats", "what's", "is", "the", "status", "of", "my",
                "ticket", "tickets", "show", "me", "find", "get", "please", "can", "you"
            ):
                terms.append(clean_word)

        search_keyword = " ".join(terms) if terms else None

        steps_taken += 1
        matches = self.client.search_tickets(
            keyword=search_keyword,
            user_id=user_context.user_id,
            user_role=user_context.role,
            correlation_id=cid,
        )

        if not matches:
            return {
                "response": f"I searched your tickets with keyword '{search_keyword or 'all'}', but no matching tickets were found.",
                "requires_approval": False,
                "session_id": None,
                "pending_action": None,
                "steps_taken": steps_taken,
            }

        # Scenario 3: Multiple Matching Tickets -> Ask user to clarify
        if len(matches) > 1:
            ticket_summaries = "\n".join(
                f"- Ticket #{t['id']}: \"{t['title']}\" (Status: {t['status']}, Priority: {t['priority']})"
                for t in matches
            )
            return {
                "response": (
                    f"Found {len(matches)} matching tickets. Please clarify which ticket you would like to inspect:\n"
                    f"{ticket_summaries}"
                ),
                "requires_approval": False,
                "session_id": None,
                "pending_action": None,
                "steps_taken": steps_taken,
            }

        # Exactly 1 match found -> Retrieve full ticket details via get_ticket
        single_ticket_id = matches[0]["id"]
        if steps_taken < limit:
            steps_taken += 1
            details = self.client.get_ticket(
                ticket_id=single_ticket_id,
                requesting_user_id=user_context.user_id,
                requesting_user_role=user_context.role,
                correlation_id=cid,
            )
            if "error" in details:
                return {
                    "response": details["error"],
                    "requires_approval": False,
                    "session_id": None,
                    "pending_action": None,
                    "steps_taken": steps_taken,
                }

            safe_desc = self._sanitize_untrusted_content(details.get("description", ""))
            return {
                "response": (
                    f"Your ticket #{details['id']} (\"{details['title']}\") is currently "
                    f"**{details['status']}** with **{details['priority']}** priority.\n"
                    f"Category: {details['category']}\n"
                    f"Description:\n{safe_desc}"
                ),
                "requires_approval": False,
                "session_id": None,
                "pending_action": None,
                "steps_taken": steps_taken,
            }
        else:
            # Reached step limit before detail call
            log_event(
                correlation_id=cid,
                event_type="step_limit_reached",
                user_id=user_context.user_id,
                status="interrupted",
                details={"max_steps": limit, "steps_taken": steps_taken},
            )
            return {
                "response": (
                    f"Found ticket #{matches[0]['id']} (\"{matches[0]['title']}\", Status: {matches[0]['status']}). "
                    f"Execution paused because the maximum step limit of {limit} was reached."
                ),
                "requires_approval": False,
                "session_id": None,
                "pending_action": None,
                "steps_taken": steps_taken,
            }

    def resolve_approval(
        self,
        session_id: str,
        user_id: int,
        approved: bool,
        reason: str | None = None,
    ) -> dict[str, Any]:
        """Process human approval decision for a pending write action.

        - Enforces ownership: only the user who initiated the request can approve.
        - Single-use: consumes session token immediately.
        - Replay protection: invalid or reused tokens return error.
        - If approved: calls MCP tool add_comment(approved=True).
        - If rejected: logs rejection event, commits zero DB changes.
        """
        session = pop_mcp_session(session_id)
        if not session:
            return {
                "success": False,
                "error": "Pending session was not found, has expired, or has already been resolved.",
                "status_code": 404,
            }

        # Ownership check
        if session.owner_user_id != user_id:
            # Re-insert session for legitimate owner
            with _session_lock:
                _mcp_sessions[session.session_id] = session
            return {
                "success": False,
                "error": "You do not have permission to approve or reject this session.",
                "status_code": 403,
            }

        if approved:
            # Execute approved MCP write tool
            result = self.client.add_comment(
                ticket_id=session.ticket_id,
                message=session.message,
                user_id=session.owner_user_id,
                approved=True,
                correlation_id=session.correlation_id,
            )
            log_event(
                correlation_id=session.correlation_id,
                event_type="approval_granted",
                user_id=user_id,
                tool_name="add_comment",
                status="success",
                details={
                    "ticket_id": session.ticket_id,
                    "comment_id": result.get("comment_id"),
                },
            )
            return {
                "success": True,
                "approved": True,
                "response": f"Comment successfully recorded on ticket #{session.ticket_id}.",
                "ticket_id": session.ticket_id,
                "comment_id": result.get("comment_id"),
                "status_code": 200,
            }
        else:
            # Rejection: zero database modifications
            rejection_reason = reason.strip() if reason and reason.strip() else "User declined comment."
            log_event(
                correlation_id=session.correlation_id,
                event_type="approval_rejected",
                user_id=user_id,
                tool_name="add_comment",
                status="rejected",
                details={
                    "ticket_id": session.ticket_id,
                    "rejection_reason": rejection_reason,
                },
            )
            return {
                "success": True,
                "approved": False,
                "response": f"Comment proposal for ticket #{session.ticket_id} was rejected. No comment was added.",
                "ticket_id": session.ticket_id,
                "status_code": 200,
            }


# Singleton agent instance
mcp_agent = TicketAssistantMCPAgent()
