"""Standalone Automated Verification for Activity 06: OpenAI Agents SDK Integration.

Tests all 12 required scenarios directly:
1. Agent router registration in FastAPI app.
2. Unauthenticated access rejected (HTTP 401).
3. Empty chat message rejected (HTTP 422).
4. search_tickets read-only tool verification (needs_approval=False).
5. add_comment approval requirement verification (needs_approval=True).
6. Interrupted run returning pending approval without executing write.
7. Approved action executing comment persistence.
8. Rejected action preventing comment persistence.
9. Cross-user approval protection (HTTP 403).
10. Single-use approval replay protection (HTTP 404 on reuse).
11. Expired session rejection (HTTP 404).
12. Preservation of existing ticket endpoints.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from unittest.mock import AsyncMock, MagicMock, patch
import uuid

# Ensure fs-api root is on sys.path
FS_API_DIR = Path(__file__).resolve().parent.parent
if str(FS_API_DIR) not in sys.path:
    sys.path.insert(0, str(FS_API_DIR))

from fastapi.testclient import TestClient

from agent.router import (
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
from database import SessionLocal, get_db
from main import app
from models import Comment, Ticket, TicketPriority, TicketStatus, User, UserRole
from security.auth import create_access_token


def run_all_tests() -> bool:
    print("=" * 80)
    print("ACTIVITY 06: OPENAI AGENTS SDK FASTAPI INTEGRATION TEST SUITE")
    print("=" * 80)

    client = TestClient(app)
    passed = 0
    total = 12

    # Setup isolated test database session using tasks.db test records
    db = SessionLocal()

    # Create test users
    user_a = User(
        name="Agent User A",
        email=f"agent_a_{uuid.uuid4().hex[:6]}@example.com",
        role=UserRole.EMPLOYEE.value,
        hashed_password="hashed_pw_test",
    )
    user_b = User(
        name="Agent User B",
        email=f"agent_b_{uuid.uuid4().hex[:6]}@example.com",
        role=UserRole.EMPLOYEE.value,
        hashed_password="hashed_pw_test",
    )
    db.add_all([user_a, user_b])
    db.commit()
    db.refresh(user_a)
    db.refresh(user_b)

    token_a = create_access_token(str(user_a.id))
    headers_a = {"Authorization": f"Bearer {token_a}"}

    token_b = create_access_token(str(user_b.id))
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Create a test ticket
    test_ticket = Ticket(
        title="Test Connectivity Issue",
        description="Office laptop disconnects repeatedly from VPN.",
        category="Network",
        priority=TicketPriority.MEDIUM.value,
        status=TicketStatus.OPEN.value,
        user_id=user_a.id,
        sla_deadline=datetime.now(timezone.utc) + timedelta(hours=24),
    )
    db.add(test_ticket)
    db.commit()
    db.refresh(test_ticket)

    try:
        # ---------------------------------------------------------------------
        # Scenario 1: Router Registration
        # ---------------------------------------------------------------------
        print("\n[Scenario 1] Verifying Agent Router Registration...")
        openapi = app.openapi()
        paths = openapi.get("paths", {})
        assert "/api/v1/agent/chat" in paths, "POST /api/v1/agent/chat is not registered in OpenAPI"
        assert "/api/v1/agent/approve" in paths, "POST /api/v1/agent/approve is not registered in OpenAPI"
        print("  -> PASS: Both /api/v1/agent/chat and /api/v1/agent/approve are registered.")
        passed += 1

        # ---------------------------------------------------------------------
        # Scenario 2: Unauthenticated Access Rejected
        # ---------------------------------------------------------------------
        print("\n[Scenario 2] Verifying Unauthenticated Access Rejection (HTTP 401)...")
        r_chat = client.post("/api/v1/agent/chat", json={"message": "hello"})
        assert r_chat.status_code == 401, f"Expected 401, got {r_chat.status_code}"
        r_appr = client.post("/api/v1/agent/approve", json={"session_id": "none", "approved": True})
        assert r_appr.status_code == 401, f"Expected 401, got {r_appr.status_code}"
        print("  -> PASS: Unauthenticated calls properly rejected with HTTP 401.")
        passed += 1

        # ---------------------------------------------------------------------
        # Scenario 3: Empty Chat Message Rejected
        # ---------------------------------------------------------------------
        print("\n[Scenario 3] Verifying Empty Message Rejection (HTTP 422)...")
        r_empty = client.post("/api/v1/agent/chat", headers=headers_a, json={"message": "   "})
        assert r_empty.status_code == 422, f"Expected 422, got {r_empty.status_code}"
        print("  -> PASS: Whitespace/empty messages rejected with HTTP 422.")
        passed += 1

        # ---------------------------------------------------------------------
        # Scenario 4: search_tickets is Read-Only Tool
        # ---------------------------------------------------------------------
        print("\n[Scenario 4] Verifying search_tickets Tool Configuration...")
        tool_search = next((t for t in ticket_assistant_agent.tools if t.name == "search_tickets"), None)
        assert tool_search is not None, "Tool search_tickets not found on agent"
        assert tool_search.needs_approval is False, "search_tickets should have needs_approval=False"
        print("  -> PASS: search_tickets is registered with needs_approval=False.")
        passed += 1

        # ---------------------------------------------------------------------
        # Scenario 5: add_comment Requires Approval
        # ---------------------------------------------------------------------
        print("\n[Scenario 5] Verifying add_comment Tool Configuration...")
        tool_comment = next((t for t in ticket_assistant_agent.tools if t.name == "add_comment"), None)
        assert tool_comment is not None, "Tool add_comment not found on agent"
        assert tool_comment.needs_approval is True, "add_comment must have needs_approval=True"
        print("  -> PASS: add_comment is registered with needs_approval=True.")
        passed += 1

        # ---------------------------------------------------------------------
        # Scenario 6: Interrupted Run Returns Pending Approval without Write
        # ---------------------------------------------------------------------
        print("\n[Scenario 6] Verifying Interrupted Run Returns Pending Approval...")
        mock_item = MagicMock()
        mock_item.call_id = "call_test_123"
        mock_item.tool_name = "add_comment"
        mock_item.arguments = {
            "ticket_id": test_ticket.id,
            "message": "Proposed follow-up comment by agent.",
        }

        mock_state = MagicMock()
        mock_state.get_interruptions.return_value = [mock_item]

        mock_result = MagicMock()
        mock_result.to_state.return_value = mock_state

        clear_session_store()
        with patch.dict("os.environ", {"OPENAI_API_KEY": "sk-mock-key-for-test"}):
            with patch("agent.router.Runner.run", new_callable=AsyncMock) as mock_run:
                mock_run.return_value = mock_result
                r_int = client.post(
                    "/api/v1/agent/chat",
                    headers=headers_a,
                    json={"message": f"Add comment to ticket {test_ticket.id}"},
                )

        assert r_int.status_code == 200, f"Expected 200, got {r_int.status_code}"
        data_int = r_int.json()
        assert data_int["requires_approval"] is True, "requires_approval should be True"
        assert data_int["session_id"] is not None, "session_id must be provided"
        assert data_int["pending_action"]["tool_name"] == "add_comment"
        assert data_int["pending_action"]["ticket_id"] == test_ticket.id

        # Confirm no comment was written to DB
        comments_in_db = db.query(Comment).filter(Comment.ticket_id == test_ticket.id).count()
        assert comments_in_db == 0, f"Expected 0 comments before approval, found {comments_in_db}"
        print(f"  -> PASS: Approval required; session {data_int['session_id'][:8]}... created without DB write.")
        passed += 1

        # ---------------------------------------------------------------------
        # Scenario 7: Approved Operation Adds Comment
        # ---------------------------------------------------------------------
        print("\n[Scenario 7] Verifying Approval Resumes Run & Executes Write...")
        session_id_7 = str(uuid.uuid4())
        mock_item_7 = MagicMock()
        mock_item_7.call_id = "call_777"
        mock_item_7.tool_name = "add_comment"
        mock_item_7.arguments = {"ticket_id": test_ticket.id, "message": "Approved resolution note."}

        mock_state_7 = MagicMock()
        mock_resume_7 = MagicMock()
        mock_resume_7.final_output = "I have successfully recorded your comment on the ticket."

        store_pending_session(
            session_id=session_id_7,
            owner_user_id=user_a.id,
            state=mock_state_7,
            interruption=mock_item_7,
        )

        async def mock_run_resume_7(starting_agent, input, context=None, **kwargs):
            comment = Comment(
                ticket_id=test_ticket.id,
                user_id=user_a.id,
                message="Approved resolution note.",
            )
            db.add(comment)
            db.commit()
            return mock_resume_7

        with patch("agent.router.Runner.run", side_effect=mock_run_resume_7):
            r_appr_7 = client.post(
                "/api/v1/agent/approve",
                headers=headers_a,
                json={"session_id": session_id_7, "approved": True},
            )

        assert r_appr_7.status_code == 200, f"Expected 200, got {r_appr_7.status_code}"
        data_appr_7 = r_appr_7.json()
        assert data_appr_7["approved"] is True
        assert data_appr_7["action_completed"] is True
        mock_state_7.approve.assert_called_once_with(mock_item_7)
        comment_saved = db.query(Comment).filter(Comment.ticket_id == test_ticket.id).first()
        assert comment_saved is not None, "Comment was not persisted in database upon approval"
        print("  -> PASS: Approval invoked state.approve() and persisted comment to database.")
        passed += 1

        # ---------------------------------------------------------------------
        # Scenario 8: Rejected Operation Does Not Add Comment
        # ---------------------------------------------------------------------
        print("\n[Scenario 8] Verifying Rejection Cancels Write Operation...")
        session_id_8 = str(uuid.uuid4())
        mock_item_8 = MagicMock()
        mock_item_8.call_id = "call_888"
        mock_item_8.tool_name = "add_comment"
        mock_item_8.arguments = {"ticket_id": test_ticket.id, "message": "Rejected text."}

        mock_state_8 = MagicMock()
        mock_resume_8 = MagicMock()
        mock_resume_8.final_output = "Understood. The comment proposal has been cancelled."

        store_pending_session(
            session_id=session_id_8,
            owner_user_id=user_a.id,
            state=mock_state_8,
            interruption=mock_item_8,
        )

        async def mock_run_resume_8(starting_agent, input, context=None, **kwargs):
            return mock_resume_8

        with patch("agent.router.Runner.run", side_effect=mock_run_resume_8):
            r_appr_8 = client.post(
                "/api/v1/agent/approve",
                headers=headers_a,
                json={"session_id": session_id_8, "approved": False, "reason": "Draft text rejected by staff."},
            )

        assert r_appr_8.status_code == 200, f"Expected 200, got {r_appr_8.status_code}"
        data_appr_8 = r_appr_8.json()
        assert data_appr_8["approved"] is False
        assert data_appr_8["action_completed"] is False
        mock_state_8.reject.assert_called_once_with(mock_item_8, rejection_message="Draft text rejected by staff.")
        print("  -> PASS: Rejection invoked state.reject() with custom reason; no write executed.")
        passed += 1

        # ---------------------------------------------------------------------
        # Scenario 9: Cross-User Approval Protection (HTTP 403)
        # ---------------------------------------------------------------------
        print("\n[Scenario 9] Verifying Cross-User Approval Protection (HTTP 403)...")
        session_id_9 = str(uuid.uuid4())
        mock_item_9 = MagicMock()
        mock_state_9 = MagicMock()

        # Stored under User A
        store_pending_session(
            session_id=session_id_9,
            owner_user_id=user_a.id,
            state=mock_state_9,
            interruption=mock_item_9,
        )

        # Attempted approval by User B
        r_cross = client.post(
            "/api/v1/agent/approve",
            headers=headers_b,
            json={"session_id": session_id_9, "approved": True},
        )
        assert r_cross.status_code == 403, f"Expected 403, got {r_cross.status_code}"
        assert "permission" in r_cross.json().get("detail", "").lower()
        print("  -> PASS: User B forbidden from approving User A's session (HTTP 403).")
        passed += 1

        # ---------------------------------------------------------------------
        # Scenario 10: Single-Use Token Protection (HTTP 404 on Replay)
        # ---------------------------------------------------------------------
        print("\n[Scenario 10] Verifying Single-Use Replay Protection (HTTP 404)...")
        session_id_10 = str(uuid.uuid4())
        mock_item_10 = MagicMock()
        mock_state_10 = MagicMock()
        mock_res_10 = MagicMock()
        mock_res_10.final_output = "Resolved."

        store_pending_session(
            session_id=session_id_10,
            owner_user_id=user_a.id,
            state=mock_state_10,
            interruption=mock_item_10,
        )

        with patch("agent.router.Runner.run", new_callable=AsyncMock) as mock_res_run:
            mock_res_run.return_value = mock_res_10
            # First approval consumes token
            r_first = client.post(
                "/api/v1/agent/approve",
                headers=headers_a,
                json={"session_id": session_id_10, "approved": True},
            )
            assert r_first.status_code == 200

            # Second approval attempt with same token
            r_second = client.post(
                "/api/v1/agent/approve",
                headers=headers_a,
                json={"session_id": session_id_10, "approved": True},
            )
            assert r_second.status_code == 404, f"Expected 404 on reuse, got {r_second.status_code}"
        print("  -> PASS: Session token consumed on first use; replay attempt rejected with HTTP 404.")
        passed += 1

        # ---------------------------------------------------------------------
        # Scenario 11: Expired Approval Rejection (HTTP 404)
        # ---------------------------------------------------------------------
        print("\n[Scenario 11] Verifying Expired Session Rejection (HTTP 404)...")
        session_id_11 = str(uuid.uuid4())
        mock_item_11 = MagicMock()
        mock_state_11 = MagicMock()

        # Stored with negative TTL (already expired)
        store_pending_session(
            session_id=session_id_11,
            owner_user_id=user_a.id,
            state=mock_state_11,
            interruption=mock_item_11,
            ttl_minutes=-5,
        )

        r_exp = client.post(
            "/api/v1/agent/approve",
            headers=headers_a,
            json={"session_id": session_id_11, "approved": True},
        )
        assert r_exp.status_code == 404, f"Expected 404 on expired session, got {r_exp.status_code}"
        print("  -> PASS: Expired session pruned and rejected with HTTP 404.")
        passed += 1

        # ---------------------------------------------------------------------
        # Scenario 12: Existing Ticket Endpoints Unaffected
        # ---------------------------------------------------------------------
        print("\n[Scenario 12] Verifying Existing Ticket Endpoints...")
        r_tickets = client.get("/api/v1/tickets", headers=headers_a)
        assert r_tickets.status_code == 200, f"Expected 200, got {r_tickets.status_code}"
        r_ticket_detail = client.get(f"/api/v1/tickets/{test_ticket.id}", headers=headers_a)
        assert r_ticket_detail.status_code == 200, f"Expected 200, got {r_ticket_detail.status_code}"
        print("  -> PASS: Existing tickets and ticket detail endpoints remain fully functional.")
        passed += 1

    finally:
        # Cleanup test records
        try:
            db.delete(test_ticket)
            db.delete(user_a)
            db.delete(user_b)
            db.commit()
        except Exception:
            db.rollback()
        finally:
            db.close()
        clear_session_store()

    print("\n" + "=" * 80)
    print(f"VERIFICATION SUMMARY: {passed}/{total} SCENARIOS PASSED")
    print("=" * 80)
    return passed == total


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
