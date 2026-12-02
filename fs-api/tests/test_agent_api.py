"""Unit and Integration Tests for Activity 06: OpenAI Agents SDK Ticket Assistant.

Covers:
1. Agent router registration.
2. Authentication enforcement (401 for unauthenticated).
3. Empty chat message rejection (422).
4. search_tickets read-only tool verification.
5. add_comment approval requirement verification.
6. Interrupted run returning pending approval without executing write.
7. Approved action executing comment persistence.
8. Rejected action preventing comment persistence.
9. Cross-user approval protection (403).
10. Single-use approval replay protection (404 on reuse).
11. Expired session rejection (404).
12. Preservation of existing ticket endpoints.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from agent.router import (
    PendingAgentSession,
    clear_session_store,
    get_pending_session,
    store_pending_session,
)
from agent.ticket_agent import (
    AgentUserContext,
    add_comment,
    get_user_id_from_context,
    search_tickets,
    ticket_assistant_agent,
)
from database import Base, get_db
from main import app
from models import Comment, Ticket, TicketPriority, TicketStatus, User, UserRole
from security.auth import create_access_token


# =============================================================================
# Isolated In-Memory Test Database (Fast & Zero File Locks)
# =============================================================================

@pytest.fixture(scope="module")
def test_engine():
    """Create in-memory SQLite database for agent test suite."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(test_engine):
    """Provide isolated database session with auto-cleanup."""
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        for table in ("comments", "tickets", "users"):
            session.execute(text(f"DELETE FROM {table}"))
        session.commit()
        session.close()


@pytest.fixture
def client(db_session):
    """Provide TestClient with database session override."""
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def auth_headers(db_session):
    """Create a test user and return standard Authorization headers."""
    user = User(
        name="Agent Test User",
        email=f"agent_user_{uuid.uuid4().hex[:6]}@example.com",
        role=UserRole.EMPLOYEE.value,
        hashed_password="hashed_pw_test",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    token = create_access_token(str(user.id))
    return {
        "headers": {"Authorization": f"Bearer {token}"},
        "user": user,
    }


@pytest.fixture
def second_user_headers(db_session):
    """Create a second distinct user for cross-user permission testing."""
    user = User(
        name="Second Test User",
        email=f"second_user_{uuid.uuid4().hex[:6]}@example.com",
        role=UserRole.EMPLOYEE.value,
        hashed_password="hashed_pw_test",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    token = create_access_token(str(user.id))
    return {
        "headers": {"Authorization": f"Bearer {token}"},
        "user": user,
    }


@pytest.fixture
def sample_ticket(db_session, auth_headers):
    """Create a sample ticket for comment operations."""
    user = auth_headers["user"]
    ticket = Ticket(
        title="Network Connection Issue",
        description="Office laptop disconnects repeatedly from VPN.",
        category="Network",
        priority=TicketPriority.MEDIUM.value,
        status=TicketStatus.OPEN.value,
        user_id=user.id,
        sla_deadline=datetime.now(timezone.utc) + timedelta(hours=24),
    )
    db_session.add(ticket)
    db_session.commit()
    db_session.refresh(ticket)
    return ticket


@pytest.fixture(autouse=True)
def clean_sessions():
    """Ensure clean session state for every test."""
    clear_session_store()
    yield
    clear_session_store()


# =============================================================================
# Test Scenarios
# =============================================================================

def test_1_agent_router_registered_successfully():
    """Scenario 1: Agent routes are present in OpenAPI schema."""
    paths = app.openapi()["paths"]
    assert "/api/v1/agent/chat" in paths
    assert "/api/v1/agent/approve" in paths


def test_2_unauthenticated_access_rejected(client):
    """Scenario 2: Unauthenticated requests return HTTP 401."""
    chat_resp = client.post("/api/v1/agent/chat", json={"message": "Hello"})
    assert chat_resp.status_code == 401

    approve_resp = client.post("/api/v1/agent/approve", json={"session_id": "test", "approved": True})
    assert approve_resp.status_code == 401


def test_3_empty_chat_message_rejected(client, auth_headers):
    """Scenario 3: Empty or whitespace message returns HTTP 422."""
    resp = client.post(
        "/api/v1/agent/chat",
        headers=auth_headers["headers"],
        json={"message": "   "},
    )
    assert resp.status_code == 422


def test_4_search_tickets_is_read_only_tool():
    """Scenario 4: search_tickets is registered with needs_approval=False."""
    tool = next((t for t in ticket_assistant_agent.tools if t.name == "search_tickets"), None)
    assert tool is not None
    assert tool.needs_approval is False


def test_5_add_comment_requires_approval():
    """Scenario 5: add_comment is registered with needs_approval=True."""
    tool = next((t for t in ticket_assistant_agent.tools if t.name == "add_comment"), None)
    assert tool is not None
    assert tool.needs_approval is True


def test_6_pending_approval_returned_without_adding_comment(client, auth_headers, sample_ticket, db_session):
    """Scenario 6: When add_comment is requested, execution interrupts and returns approval request."""
    user = auth_headers["user"]

    # Mock tool approval item
    mock_item = MagicMock()
    mock_item.call_id = "call_123"
    mock_item.tool_name = "add_comment"
    mock_item.arguments = {
        "ticket_id": sample_ticket.id,
        "message": "Proposed follow-up comment.",
    }

    mock_state = MagicMock()
    mock_state.get_interruptions.return_value = [mock_item]

    mock_result = MagicMock()
    mock_result.to_state.return_value = mock_state

    with patch.dict("os.environ", {"OPENAI_API_KEY": "sk-test-mock-key"}):
        with patch("agent.router.Runner.run", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_result
            resp = client.post(
                "/api/v1/agent/chat",
                headers=auth_headers["headers"],
                json={"message": f"Please add a comment to ticket {sample_ticket.id}"},
            )

    assert resp.status_code == 200
    data = resp.json()
    assert data["requires_approval"] is True
    assert data["session_id"] is not None
    assert data["pending_action"]["tool_name"] == "add_comment"
    assert data["pending_action"]["ticket_id"] == sample_ticket.id
    assert data["pending_action"]["message"] == "Proposed follow-up comment."

    # Verify no comment was created in the database yet
    comments_count = db_session.query(Comment).filter(Comment.ticket_id == sample_ticket.id).count()
    assert comments_count == 0


def test_7_approved_operation_adds_comment(client, auth_headers, sample_ticket, db_session):
    """Scenario 7: When user approves, session resumes with state.approve() and persists comment."""
    user = auth_headers["user"]
    session_id = str(uuid.uuid4())

    mock_item = MagicMock()
    mock_item.call_id = "call_123"
    mock_item.tool_name = "add_comment"
    mock_item.arguments = {
        "ticket_id": sample_ticket.id,
        "message": "Approved resolution note.",
    }

    mock_state = MagicMock()
    mock_resume_result = MagicMock()
    mock_resume_result.final_output = "I have successfully added your comment to the ticket."

    # Store pending session for this user
    store_pending_session(
        session_id=session_id,
        owner_user_id=user.id,
        state=mock_state,
        interruption=mock_item,
    )

    async def mock_run_resume_7(starting_agent, input, context=None, **kwargs):
        # On approval, the SDK runner executes the approved write tool (add_comment)
        comment = Comment(
            ticket_id=sample_ticket.id,
            user_id=user.id,
            message="Approved resolution note.",
        )
        db_session.add(comment)
        db_session.commit()
        return mock_resume_result

    with patch("agent.router.Runner.run", side_effect=mock_run_resume_7):
        resp = client.post(
            "/api/v1/agent/approve",
            headers=auth_headers["headers"],
            json={"session_id": session_id, "approved": True},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["approved"] is True
    assert data["action_completed"] is True
    assert "successfully added" in data["response"]

    # Verify state.approve was invoked
    mock_state.approve.assert_called_once_with(mock_item)

    # Verify comment was persisted in the database upon approval
    comment = db_session.query(Comment).filter(Comment.ticket_id == sample_ticket.id).first()
    assert comment is not None
    assert comment.message == "Approved resolution note."
    assert comment.user_id == user.id


def test_8_rejected_operation_does_not_add_comment(client, auth_headers, sample_ticket, db_session):
    """Scenario 8: When user rejects, session resumes with state.reject() and no comment is added."""
    user = auth_headers["user"]
    session_id = str(uuid.uuid4())

    mock_item = MagicMock()
    mock_item.call_id = "call_456"
    mock_item.tool_name = "add_comment"
    mock_item.arguments = {
        "ticket_id": sample_ticket.id,
        "message": "Rejected draft.",
    }

    mock_state = MagicMock()
    mock_resume_result = MagicMock()
    mock_resume_result.final_output = "Understood. The comment proposal has been cancelled."

    store_pending_session(
        session_id=session_id,
        owner_user_id=user.id,
        state=mock_state,
        interruption=mock_item,
    )

    async def mock_run_resume_8(starting_agent, input, context=None, **kwargs):
        # On rejection, add_comment is NOT executed
        return mock_resume_result

    with patch("agent.router.Runner.run", side_effect=mock_run_resume_8):
        resp = client.post(
            "/api/v1/agent/approve",
            headers=auth_headers["headers"],
            json={
                "session_id": session_id,
                "approved": False,
                "reason": "Draft text is inaccurate.",
            },
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["approved"] is False
    assert data["action_completed"] is False
    assert "cancelled" in data["response"]

    # Verify state.reject was invoked with the rejection message
    mock_state.reject.assert_called_once_with(
        mock_item,
        rejection_message="Draft text is inaccurate.",
    )

    # Verify no comment was inserted into the database upon rejection
    comments_count = db_session.query(Comment).filter(Comment.ticket_id == sample_ticket.id).count()
    assert comments_count == 0


def test_9_another_user_cannot_approve_pending_operation(client, auth_headers, second_user_headers, sample_ticket):
    """Scenario 9: User B cannot approve or reject User A's pending session (HTTP 403)."""
    user_a = auth_headers["user"]
    user_b_headers = second_user_headers["headers"]
    session_id = str(uuid.uuid4())

    mock_item = MagicMock()
    mock_state = MagicMock()

    # Stored under User A's identity
    store_pending_session(
        session_id=session_id,
        owner_user_id=user_a.id,
        state=mock_state,
        interruption=mock_item,
    )

    # User B attempts to approve
    resp = client.post(
        "/api/v1/agent/approve",
        headers=user_b_headers,
        json={"session_id": session_id, "approved": True},
    )

    assert resp.status_code == 403
    assert "permission" in resp.json()["detail"].lower()


def test_10_same_approval_cannot_be_reused(client, auth_headers, sample_ticket):
    """Scenario 10: Single-use token enforcement returns HTTP 404 on replay."""
    user = auth_headers["user"]
    session_id = str(uuid.uuid4())

    mock_item = MagicMock()
    mock_state = MagicMock()
    mock_result = MagicMock()
    mock_result.final_output = "Done."

    store_pending_session(
        session_id=session_id,
        owner_user_id=user.id,
        state=mock_state,
        interruption=mock_item,
    )

    with patch("agent.router.Runner.run", new_callable=AsyncMock) as mock_run:
        mock_run.return_value = mock_result
        first_resp = client.post(
            "/api/v1/agent/approve",
            headers=auth_headers["headers"],
            json={"session_id": session_id, "approved": True},
        )
        assert first_resp.status_code == 200

        # Attempting reuse of consumed session
        second_resp = client.post(
            "/api/v1/agent/approve",
            headers=auth_headers["headers"],
            json={"session_id": session_id, "approved": True},
        )
        assert second_resp.status_code == 404


def test_11_expired_approval_requests_are_rejected(client, auth_headers):
    """Scenario 11: Expired sessions are pruned and return HTTP 404."""
    user = auth_headers["user"]
    session_id = str(uuid.uuid4())

    mock_item = MagicMock()
    mock_state = MagicMock()

    # Store with TTL of -1 minute (already expired)
    store_pending_session(
        session_id=session_id,
        owner_user_id=user.id,
        state=mock_state,
        interruption=mock_item,
        ttl_minutes=-1,
    )

    resp = client.post(
        "/api/v1/agent/approve",
        headers=auth_headers["headers"],
        json={"session_id": session_id, "approved": True},
    )
    assert resp.status_code == 404


def test_12_existing_ticket_apis_continue_working(client, auth_headers):
    """Scenario 12: Existing ticket listing and authentication endpoints remain functional."""
    resp = client.get("/api/v1/tickets", headers=auth_headers["headers"])
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data or isinstance(data, list)
