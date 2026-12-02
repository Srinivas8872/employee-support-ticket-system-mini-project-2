"""FastAPI Router for Ticket Assistant Agent with MCP Tools.

Activity 08 / FS07 Day 15 Practical Lab:
- POST /api/v1/agent/mcp/chat
- POST /api/v1/agent/mcp/approve
- GET /api/v1/agent/mcp/logs
"""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from agent.mcp_agent import mcp_agent
from agent.mcp_logger import get_recent_logs
from agent.ticket_agent import AgentUserContext
from models import User
from routers.auth import get_current_user

router = APIRouter(
    prefix="/api/v1/agent/mcp",
    tags=["MCP Agent"],
)


# =============================================================================
# Request / Response Schemas
# =============================================================================

class MCPChatRequest(BaseModel):
    """Chat message sent to the Ticket Assistant MCP Agent."""
    message: str = Field(
        ...,
        min_length=1,
        description="The natural language question or request.",
    )
    max_steps: int | None = Field(
        None,
        ge=0,
        le=20,
        description="Optional limit on tool execution steps (defaults to 5).",
    )


class MCPPendingAction(BaseModel):
    """Action awaiting explicit human approval."""
    tool_name: str
    ticket_id: int
    message: str


class MCPChatResponse(BaseModel):
    """Response returned by the MCP Agent."""
    response: str
    requires_approval: bool = False
    session_id: str | None = None
    pending_action: MCPPendingAction | None = None
    steps_taken: int = 0


class MCPApproveRequest(BaseModel):
    """Decision payload for an action requiring human approval."""
    session_id: str = Field(
        ...,
        min_length=1,
        description="The unique session ID received when execution was interrupted.",
    )
    approved: bool = Field(
        ...,
        description="True to commit the write operation; False to reject.",
    )
    reason: str | None = Field(
        None,
        description="Optional reason or context for the decision.",
    )


class MCPApproveResponse(BaseModel):
    """Result of the approval resolution."""
    session_id: str
    approved: bool
    response: str
    ticket_id: int | None = None
    comment_id: int | None = None


# =============================================================================
# API Endpoints
# =============================================================================

@router.post(
    "/chat",
    response_model=MCPChatResponse,
    summary="Chat with the Ticket Assistant MCP Agent",
    description="Processes natural language queries using MCP tools with strict role-based scoping.",
)
def agent_mcp_chat(
    payload: MCPChatRequest,
    current_user: User = Depends(get_current_user),
) -> MCPChatResponse:
    """Execute the MCP agent loop against the authenticated user context."""
    user_context = AgentUserContext(
        user_id=current_user.id,
        name=getattr(current_user, "name", "Authenticated User"),
        role=current_user.role,
    )

    correlation_id = str(uuid.uuid4())

    result = mcp_agent.process_query(
        query=payload.message,
        user_context=user_context,
        correlation_id=correlation_id,
        max_steps=payload.max_steps,
    )

    pending_dict = result.get("pending_action")
    pending_model = None
    if pending_dict:
        pending_model = MCPPendingAction(
            tool_name=pending_dict["tool_name"],
            ticket_id=pending_dict["ticket_id"],
            message=pending_dict["message"],
        )

    return MCPChatResponse(
        response=result["response"],
        requires_approval=result.get("requires_approval", False),
        session_id=result.get("session_id"),
        pending_action=pending_model,
        steps_taken=result.get("steps_taken", 0),
    )


@router.post(
    "/approve",
    response_model=MCPApproveResponse,
    summary="Approve or Reject a pending MCP tool call",
    description="Resolves a pending write operation (e.g. add_comment) requiring human authorization.",
)
def agent_mcp_approve(
    payload: MCPApproveRequest,
    current_user: User = Depends(get_current_user),
) -> MCPApproveResponse:
    """Process human approval for a pending write action."""
    resolution = mcp_agent.resolve_approval(
        session_id=payload.session_id,
        user_id=current_user.id,
        approved=payload.approved,
        reason=payload.reason,
    )

    if not resolution["success"]:
        code = resolution.get("status_code", 400)
        raise HTTPException(
            status_code=code,
            detail=resolution.get("error", "Failed to resolve approval request."),
        )

    return MCPApproveResponse(
        session_id=payload.session_id,
        approved=resolution["approved"],
        response=resolution["response"],
        ticket_id=resolution.get("ticket_id"),
        comment_id=resolution.get("comment_id"),
    )


@router.get(
    "/logs",
    summary="Get recent MCP tool and agent audit logs",
    description="Returns structured audit logs for tracing, debugging, and verification.",
)
def agent_mcp_logs(
    limit: int = Query(50, ge=1, le=200),
    correlation_id: str | None = Query(None),
    current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    """Retrieve structured audit logs."""
    logs = get_recent_logs(limit=limit, correlation_id=correlation_id)
    return logs
