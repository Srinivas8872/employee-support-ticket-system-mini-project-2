"""OpenAI Agents SDK Support Ticket Assistant.

Activity 06 / Enterprise Agent Tool Calling.
Exposes two tools:
- search_tickets: Read-only tool querying SQLite backend.
- add_comment: Write tool requiring human-in-the-loop approval before database commit.
"""

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Ensure fs-api root is on sys.path
FS_API_DIR = Path(__file__).resolve().parent.parent
if str(FS_API_DIR) not in sys.path:
    sys.path.insert(0, str(FS_API_DIR))

from agents import Agent, RunContextWrapper, function_tool  # noqa: E402

from database import SessionLocal  # noqa: E402
from models import Comment, Ticket  # noqa: E402


# -----------------------------------------------------------------------------
# User Context Data Model
# -----------------------------------------------------------------------------
@dataclass
class AgentUserContext:
    """Application user context passed from authentication layer."""
    user_id: int
    name: str = "Authenticated User"
    role: str = "employee"


def get_user_id_from_context(ctx: RunContextWrapper[Any]) -> int:
    """Safely extract the authenticated user_id from runtime context."""
    context = ctx.context
    if context is None:
        raise ValueError("Application user context is missing. Cannot verify comment author.")

    if isinstance(context, dict):
        user_id = context.get("user_id") or context.get("id")
    elif hasattr(context, "user_id"):
        user_id = context.user_id
    elif hasattr(context, "id"):
        user_id = context.id
    else:
        raise ValueError(f"Unrecognized user context type: {type(context)}")

    if user_id is None:
        raise ValueError("User ID is not defined in authenticated context.")

    return int(user_id)


# -----------------------------------------------------------------------------
# 1. Read-Only Tool: search_tickets
# -----------------------------------------------------------------------------
@function_tool
def search_tickets(
    status: str | None = None,
    keyword: str | None = None,
) -> list[dict[str, Any]]:
    """Search tickets by status or keyword in title and description.

    Args:
        status: Optional status filter ('open', 'in_progress', 'resolved', 'closed').
        keyword: Optional search term to match within ticket title or description.

    Returns:
        List of matching ticket summaries containing id, title, category, priority, and status.
    """
    db = SessionLocal()
    try:
        query = db.query(Ticket)
        if status and status.strip():
            raw_status = status.strip()
            norm_status = raw_status.lower().replace(" ", "_")
            query = query.filter(
                Ticket.status.ilike(raw_status) | Ticket.status.ilike(norm_status)
            )

        if keyword and keyword.strip():
            term = f"%{keyword.strip()}%"
            query = query.filter(
                Ticket.title.ilike(term) | Ticket.description.ilike(term)
            )

        tickets = query.all()
        return [
            {
                "id": t.id,
                "title": t.title,
                "category": t.category,
                "priority": t.priority,
                "status": t.status,
            }
            for t in tickets
        ]
    finally:
        db.close()


# -----------------------------------------------------------------------------
# 2. Write Tool with Approval Gate: add_comment
# -----------------------------------------------------------------------------
@function_tool(needs_approval=True)
def add_comment(
    ctx: RunContextWrapper[Any],
    ticket_id: int,
    message: str,
) -> dict[str, Any]:
    """Add a comment to an existing support ticket. Requires human approval before execution.

    Args:
        ctx: Application runtime context containing authenticated user identity.
        ticket_id: Unique integer ID of the ticket to comment on.
        message: The comment text to add to the ticket.

    Returns:
        Confirmation dictionary with created comment ID, ticket ID, and timestamp.
    """
    if not message or not message.strip():
        raise ValueError("Comment message cannot be empty.")

    author_user_id = get_user_id_from_context(ctx)

    db = SessionLocal()
    try:
        # Validate ticket exists before persisting comment
        ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
        if not ticket:
            return {
                "success": False,
                "error": f"Ticket with ID {ticket_id} does not exist.",
            }

        # Create and persist comment using authenticated author's ID
        new_comment = Comment(
            ticket_id=ticket.id,
            user_id=author_user_id,
            message=message.strip(),
        )
        db.add(new_comment)
        db.commit()
        db.refresh(new_comment)

        return {
            "success": True,
            "comment_id": new_comment.id,
            "ticket_id": ticket.id,
            "user_id": author_user_id,
            "message": new_comment.message,
            "created_at": new_comment.created_at.isoformat() if new_comment.created_at else None,
        }
    finally:
        db.close()


# -----------------------------------------------------------------------------
# 3. Agent Definition
# -----------------------------------------------------------------------------
ticket_assistant_agent = Agent(
    name="Employee Support Ticket Assistant",
    instructions=(
        "You are an enterprise employee support ticket assistant. "
        "Your responsibilities are:\n"
        "1. Search and inspect support tickets using the `search_tickets` tool.\n"
        "2. Analyze ticket status, category, priority, and descriptions accurately.\n"
        "3. When requested to comment on or reply to a ticket, use the `add_comment` tool.\n"
        "4. Note that adding a comment is a sensitive action that requires human/backend approval. "
        "Explain what comment you propose to add, and never claim a comment has been saved or "
        "added until the `add_comment` tool has successfully executed and returned a positive confirmation.\n"
        "5. Keep responses professional, clear, and concise."
    ),
    tools=[search_tickets, add_comment],
)


# -----------------------------------------------------------------------------
# Standalone Static Verification Harness (No Live API Calls)
# -----------------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 70)
    print("VERIFYING TICKET ASSISTANT AGENT CONFIGURATION")
    print("=" * 70)
    print(f"Agent Name:        {ticket_assistant_agent.name}")
    print(f"Tools Registered:  {[t.name for t in ticket_assistant_agent.tools]}")
    for tool in ticket_assistant_agent.tools:
        print(f"  - Tool '{tool.name}':")
        print(f"      Needs Approval: {tool.needs_approval}")
        print(f"      Parameters:     {list(tool.params_json_schema.get('properties', {}).keys())}")
    print("=" * 70)
