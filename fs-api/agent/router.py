"""FastAPI Router for OpenAI Agents SDK Ticket Assistant.

Activity 06: Integrating Agents into Applications.
Endpoints:
- POST /api/v1/agent/chat
- POST /api/v1/agent/approve
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import os
import threading
from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from agent.ticket_agent import AgentUserContext, ticket_assistant_agent
from agents import Runner, RunState, ToolApprovalItem
from database import get_db
from models import User
from routers.auth import get_current_user

router = APIRouter(
    prefix="/api/v1/agent",
    tags=["Agent"],
)


# =============================================================================
# Pydantic Schemas
# =============================================================================

class AgentChatRequest(BaseModel):
    """Chat request payload from authenticated user."""
    message: str = Field(
        ...,
        min_length=1,
        description="The natural language message or support question.",
    )


class PendingApprovalAction(BaseModel):
    """Details of the sensitive action awaiting human approval."""
    tool_name: str
    call_id: str
    ticket_id: int | None = None
    message: str | None = None
    arguments: dict[str, Any]


class AgentChatResponse(BaseModel):
    """Response payload returned to the user."""
    response: str | None = None
    requires_approval: bool = False
    session_id: str | None = None
    pending_action: PendingApprovalAction | None = None


class AgentApproveRequest(BaseModel):
    """Approval or rejection decision for a pending tool call."""
    session_id: str = Field(
        ...,
        min_length=1,
        description="The reference session ID of the pending agent run.",
    )
    approved: bool = Field(
        ...,
        description="True to approve the tool execution; False to reject.",
    )
    reason: str | None = Field(
        None,
        description="Optional justification or rejection reason.",
    )


class AgentApproveResponse(BaseModel):
    """Result of the approval evaluation and resumed run."""
    session_id: str
    approved: bool
    response: str
    action_completed: bool


# =============================================================================
# Secure Server-Side State Storage with TTL & Concurrency Protection
# =============================================================================

@dataclass
class PendingAgentSession:
    """Server-side record preserving an interrupted agent run."""
    session_id: str
    owner_user_id: int
    state: RunState[AgentUserContext]
    interruption: ToolApprovalItem
    created_at: datetime
    expires_at: datetime


# Thread-safe in-memory session store
_session_store: dict[str, PendingAgentSession] = {}
_store_lock = threading.Lock()
DEFAULT_TTL_MINUTES = 15


def _clean_expired_sessions_locked() -> None:
    """Prune expired sessions while lock is held."""
    now = datetime.now(timezone.utc)
    expired_keys = [
        k for k, s in _session_store.items() if now >= s.expires_at
    ]
    for k in expired_keys:
        del _session_store[k]


def store_pending_session(
    session_id: str,
    owner_user_id: int,
    state: RunState[AgentUserContext],
    interruption: ToolApprovalItem,
    ttl_minutes: int = DEFAULT_TTL_MINUTES,
) -> None:
    """Store an interrupted agent session bound to the authenticated owner."""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=ttl_minutes)
    with _store_lock:
        _clean_expired_sessions_locked()
        _session_store[session_id] = PendingAgentSession(
            session_id=session_id,
            owner_user_id=owner_user_id,
            state=state,
            interruption=interruption,
            created_at=now,
            expires_at=expires_at,
        )


def get_pending_session(session_id: str) -> PendingAgentSession | None:
    """Retrieve a pending session if it exists and has not expired."""
    now = datetime.now(timezone.utc)
    with _store_lock:
        session = _session_store.get(session_id)
        if session is None:
            return None
        if now >= session.expires_at:
            del _session_store[session_id]
            return None
        return session


def pop_pending_session(session_id: str) -> PendingAgentSession | None:
    """Atomically remove and return a pending session to prevent reuse."""
    now = datetime.now(timezone.utc)
    with _store_lock:
        session = _session_store.pop(session_id, None)
        if session is None:
            return None
        if now >= session.expires_at:
            return None
        return session


def clear_session_store() -> None:
    """Clear all stored sessions (used for test isolation)."""
    with _store_lock:
        _session_store.clear()


# =============================================================================
# Agent Endpoints
# =============================================================================

@router.post(
    "/chat",
    response_model=AgentChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Chat with Support Ticket Assistant",
)
async def agent_chat(
    body: AgentChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentChatResponse:
    """Send a message to the support ticket assistant.

    - Authenticates user via existing JWT Bearer token.
    - Resolves user context without accepting arbitrary user IDs.
    - If the agent proposes adding a comment, interrupts execution and returns
      a pending approval request.
    """
    clean_message = body.message.strip()
    if not clean_message:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Chat message cannot be empty or whitespace.",
        )

    # Check for configured API key before initiating live model run
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OpenAI API key is not configured on the server.",
        )

    user_context = AgentUserContext(
        user_id=current_user.id,
        name=current_user.name,
        role=current_user.role,
    )

    try:
        result = await Runner.run(
            starting_agent=ticket_assistant_agent,
            input=clean_message,
            context=user_context,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Agent execution encountered an error: {exc}",
        )

    # Check for interruptions requiring approval
    state = result.to_state()
    interruptions = state.get_interruptions()

    if interruptions:
        approval_item = interruptions[0]
        args = dict(approval_item.arguments or {})

        session_id = str(uuid.uuid4())
        store_pending_session(
            session_id=session_id,
            owner_user_id=current_user.id,
            state=state,
            interruption=approval_item,
        )

        return AgentChatResponse(
            response=f"The assistant proposes adding a comment to ticket #{args.get('ticket_id')}. Explicit human approval is required before proceeding.",
            requires_approval=True,
            session_id=session_id,
            pending_action=PendingApprovalAction(
                tool_name=approval_item.tool_name,
                call_id=approval_item.call_id,
                ticket_id=args.get("ticket_id"),
                message=args.get("message"),
                arguments=args,
            ),
        )

    final_text = getattr(result, "final_output", "") or ""
    return AgentChatResponse(
        response=final_text,
        requires_approval=False,
    )


@router.post(
    "/approve",
    response_model=AgentApproveResponse,
    status_code=status.HTTP_200_OK,
    summary="Approve or reject a pending agent action",
)
async def agent_approve(
    body: AgentApproveRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentApproveResponse:
    """Approve or reject an interrupted agent tool execution.

    - Verifies the pending session exists and has not expired.
    - Enforces ownership: only the user who initiated the chat can approve it.
    - Prevents replay: consumes the session token immediately.
    - Resumes the agent with `approve()` or `reject()`.
    """
    # 1. Retrieve and atomically pop the session to prevent reuse
    session = pop_pending_session(body.session_id)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Pending agent session was not found, has expired, or has already been resolved.",
        )

    # 2. Strict ownership verification
    if session.owner_user_id != current_user.id:
        # Re-insert the session so the legitimate owner can still act on it
        with _store_lock:
            _session_store[session.session_id] = session

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to approve or reject this agent session.",
        )

    user_context = AgentUserContext(
        user_id=current_user.id,
        name=current_user.name,
        role=current_user.role,
    )

    # 3. Apply decision to the SDK RunState
    if body.approved:
        session.state.approve(session.interruption)
    else:
        rejection_msg = body.reason.strip() if body.reason and body.reason.strip() else "User rejected comment addition."
        session.state.reject(session.interruption, rejection_message=rejection_msg)

    # 4. Resume execution through the SDK Runner
    try:
        resume_result = await Runner.run(
            starting_agent=ticket_assistant_agent,
            input=session.state,
            context=user_context,
        )
        final_text = getattr(resume_result, "final_output", "") or ""
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Resuming agent execution failed: {exc}",
        )

    return AgentApproveResponse(
        session_id=body.session_id,
        approved=body.approved,
        response=final_text if final_text else ("Comment successfully added to ticket." if body.approved else "Comment proposal cancelled by user."),
        action_completed=body.approved,
    )
