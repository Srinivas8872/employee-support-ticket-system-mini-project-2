"""Comprehensive Ticket and Comment Authorization, Ownership, and Role-Based Access Tests for Day 12 Batch 4."""

from datetime import timedelta
from fastapi import Depends
import pytest
from models import Comment, Ticket, TicketPriority, TicketStatus, User, UserRole
from security.auth import create_access_token, hash_password


# ==========================================
# Helpers
# ==========================================

def register_and_login_user(
    client,
    name="Employee User",
    email="emp@example.com",
    password="Password123!",
) -> tuple[dict[str, str], int]:
    """Register an employee via public registration, login via /token, and return (headers, user_id)."""
    reg_res = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    user_id = reg_res.json()["id"]

    login_res = client.post(
        "/token",
        data={"username": email, "password": password},
    )
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, user_id


def create_support_staff_user(
    db_session,
    client,
    name="Support Staff",
    email="support@example.com",
    password="Password123!",
) -> tuple[dict[str, str], int]:
    """Create a support staff user directly in database and login, returning (headers, user_id)."""
    user = User(
        name=name,
        email=email,
        role=UserRole.SUPPORT_STAFF.value,
        hashed_password=hash_password(password),
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    login_res = client.post(
        "/token",
        data={"username": email, "password": password},
    )
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, user.id


# ==========================================
# Part 3.A: Authentication Checks
# ==========================================

def test_unauthenticated_ticket_and_comment_endpoints_return_401(client):
    """Verify that requests missing Bearer tokens return HTTP 401 with WWW-Authenticate header."""
    endpoints = [
        ("GET", "/api/v1/tickets", None),
        ("POST", "/api/v1/tickets", {"title": "No Auth", "category": "General"}),
        ("GET", "/api/v1/tickets/1", None),
        ("PATCH", "/api/v1/tickets/1", {"title": "Patched No Auth"}),
        ("DELETE", "/api/v1/tickets/1", None),
        ("GET", "/api/v1/tickets/1/comments", None),
        ("POST", "/api/v1/tickets/1/comments", {"message": "Comment No Auth"}),
    ]

    for method, path, json_data in endpoints:
        if method == "GET":
            res = client.get(path)
        elif method == "POST":
            res = client.post(path, json=json_data)
        elif method == "PATCH":
            res = client.patch(path, json=json_data)
        elif method == "DELETE":
            res = client.delete(path)

        assert res.status_code == 401, f"{method} {path} did not return 401"
        assert "bearer" in res.headers.get("www-authenticate", "").lower()
        assert "application/problem+json" in res.headers.get("content-type", "")
        data = res.json()
        assert data["type"] == "about:blank"
        assert data["status"] == 401


def test_invalid_bearer_token_returns_401(client):
    """Verify malformed or invalid token returns HTTP 401 with WWW-Authenticate header."""
    headers = {"Authorization": "Bearer invalid.token.value"}
    res = client.get("/api/v1/tickets", headers=headers)
    assert res.status_code == 401
    assert "bearer" in res.headers.get("www-authenticate", "").lower()


def test_expired_bearer_token_returns_401(client):
    """Verify expired JWT token returns HTTP 401."""
    expired_token = create_access_token(
        subject="expired@example.com",
        expires_delta=timedelta(minutes=-10),
    )
    headers = {"Authorization": f"Bearer {expired_token}"}
    res = client.get("/api/v1/tickets", headers=headers)
    assert res.status_code == 401
    assert "bearer" in res.headers.get("www-authenticate", "").lower()


# ==========================================
# Part 3.B: Employee Ownership Checks
# ==========================================

def test_employee_can_access_own_ticket_and_comments(client):
    """Employee who owns a ticket can list, view, update, add comments, read comments, and delete it."""
    headers, user_id = register_and_login_user(client, email="emp_owner@example.com")

    # 1. Create ticket
    create_res = client.post(
        "/api/v1/tickets",
        json={"title": "Owner Ticket", "category": "Hardware", "priority": "high"},
        headers=headers,
    )
    assert create_res.status_code == 201
    ticket_id = create_res.json()["id"]

    # 2. List tickets contains own ticket (paginated response: items list)
    list_res = client.get("/api/v1/tickets", headers=headers)
    assert list_res.status_code == 200
    ticket_ids = [t["id"] for t in list_res.json()["items"]]
    assert ticket_id in ticket_ids

    # 3. Retrieve own ticket
    get_res = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == ticket_id

    # 4. Patch own ticket
    patch_res = client.patch(
        f"/api/v1/tickets/{ticket_id}",
        json={"title": "Updated Owner Ticket", "status": "in_progress"},
        headers=headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["title"] == "Updated Owner Ticket"
    assert patch_res.json()["status"] == "in_progress"

    # 5. Add comment to own ticket
    comm_res = client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        json={"message": "Owner adding notes"},
        headers=headers,
    )
    assert comm_res.status_code == 201
    assert comm_res.json()["ticket_id"] == ticket_id
    assert comm_res.json()["user_id"] == user_id

    # 6. List comments on own ticket
    list_comm_res = client.get(f"/api/v1/tickets/{ticket_id}/comments", headers=headers)
    assert list_comm_res.status_code == 200
    assert len(list_comm_res.json()) == 1

    # 7. Delete own ticket
    del_res = client.delete(f"/api/v1/tickets/{ticket_id}", headers=headers)
    assert del_res.status_code == 204


def test_employee_cross_tenant_access_forbidden(client):
    """Employee B cannot view, update, delete, comment on, or read comments of Employee A's ticket."""
    headers_a, user_a_id = register_and_login_user(client, name="User A", email="emp_a@example.com")
    headers_b, user_b_id = register_and_login_user(client, name="User B", email="emp_b@example.com")

    # Employee A creates a ticket (valid priority: low, medium, high)
    create_res = client.post(
        "/api/v1/tickets",
        json={"title": "Confidential Issue A", "category": "HR", "priority": "high"},
        headers=headers_a,
    )
    assert create_res.status_code == 201
    ticket_id = create_res.json()["id"]

    # Employee B tries to list tickets -> Employee A's ticket MUST NOT be in the list
    list_b = client.get("/api/v1/tickets", headers=headers_b)
    assert list_b.status_code == 200
    b_ticket_ids = [t["id"] for t in list_b.json()["items"]]
    assert ticket_id not in b_ticket_ids

    # Employee B tries to GET Ticket A -> HTTP 403 Forbidden
    get_res = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers_b)
    assert get_res.status_code == 403
    assert "application/problem+json" in get_res.headers.get("content-type", "")
    assert get_res.json()["detail"] == "You do not have permission to access this ticket"

    # Employee B tries to PATCH Ticket A -> HTTP 403 Forbidden
    patch_res = client.patch(
        f"/api/v1/tickets/{ticket_id}",
        json={"title": "Hacked Title"},
        headers=headers_b,
    )
    assert patch_res.status_code == 403
    assert patch_res.json()["detail"] == "You do not have permission to access this ticket"

    # Employee B tries to POST comment to Ticket A -> HTTP 403 Forbidden
    comm_post = client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        json={"message": "Intruder comment"},
        headers=headers_b,
    )
    assert comm_post.status_code == 403
    assert comm_post.json()["detail"] == "You do not have permission to access this ticket"

    # Employee B tries to GET comments from Ticket A -> HTTP 403 Forbidden
    comm_get = client.get(f"/api/v1/tickets/{ticket_id}/comments", headers=headers_b)
    assert comm_get.status_code == 403
    assert comm_get.json()["detail"] == "You do not have permission to access this ticket"

    # Employee B tries to DELETE Ticket A -> HTTP 403 Forbidden
    del_res = client.delete(f"/api/v1/tickets/{ticket_id}", headers=headers_b)
    assert del_res.status_code == 403
    assert del_res.json()["detail"] == "You do not have permission to access this ticket"

    # Verify Ticket A still exists and is intact
    check_res = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers_a)
    assert check_res.status_code == 200
    assert check_res.json()["title"] == "Confidential Issue A"


# ==========================================
# Part 3.C: Support Staff Authorization Checks
# ==========================================

def test_support_staff_can_access_any_ticket_and_comments(client, db_session):
    """Support staff can list all tickets, view any ticket, update status/priority, add comments, read comments, and delete."""
    headers_emp, emp_id = register_and_login_user(client, name="Employee User", email="emp_support_target@example.com")
    headers_staff, staff_id = create_support_staff_user(db_session, client, name="Staff User", email="staff_hero@example.com")

    # Employee creates a ticket
    create_res = client.post(
        "/api/v1/tickets",
        json={"title": "Printer Jam", "category": "Hardware", "priority": "low"},
        headers=headers_emp,
    )
    assert create_res.status_code == 201
    ticket_id = create_res.json()["id"]

    # 1. Support staff lists tickets -> employee ticket is included
    list_res = client.get("/api/v1/tickets", headers=headers_staff)
    assert list_res.status_code == 200
    staff_view_ids = [t["id"] for t in list_res.json()["items"]]
    assert ticket_id in staff_view_ids

    # 2. Support staff retrieves employee ticket
    get_res = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers_staff)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == ticket_id
    assert get_res.json()["user_id"] == emp_id

    # 3. Support staff updates ticket status and priority
    patch_res = client.patch(
        f"/api/v1/tickets/{ticket_id}",
        json={"status": "resolved", "priority": "high"},
        headers=headers_staff,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "resolved"
    assert patch_res.json()["priority"] == "high"

    # 4. Support staff adds a comment to employee ticket
    comm_post = client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        json={"message": "Issue investigated and printer restarted."},
        headers=headers_staff,
    )
    assert comm_post.status_code == 201
    assert comm_post.json()["ticket_id"] == ticket_id
    assert comm_post.json()["user_id"] == staff_id  # Derived from staff member's token

    # 5. Support staff reads comments on employee ticket
    comm_get = client.get(f"/api/v1/tickets/{ticket_id}/comments", headers=headers_staff)
    assert comm_get.status_code == 200
    assert len(comm_get.json()) >= 1
    assert comm_get.json()[0]["message"] == "Issue investigated and printer restarted."

    # 6. Support staff can delete the ticket
    del_res = client.delete(f"/api/v1/tickets/{ticket_id}", headers=headers_staff)
    assert del_res.status_code == 204


# ==========================================
# Part 3.D: Identity and Ownership Protection
# ==========================================

def test_ticket_creation_ignores_client_provided_user_id(client, db_session):
    """POST /api/v1/tickets ignores spoofed user_id in body and derives ownership strictly from JWT."""
    headers_emp1, emp1_id = register_and_login_user(client, email="emp_spoof1@example.com")
    headers_emp2, emp2_id = register_and_login_user(client, email="emp_victim2@example.com")

    # Employee 1 attempts to create a ticket on behalf of Employee 2
    spoofed_payload = {
        "title": "Spoofed Ownership Ticket",
        "category": "Security",
        "priority": "medium",
        "user_id": emp2_id,
    }
    create_res = client.post("/api/v1/tickets", json=spoofed_payload, headers=headers_emp1)
    assert create_res.status_code == 201
    ticket_data = create_res.json()

    # The server MUST assign ownership to Employee 1 (token owner), not Employee 2
    assert ticket_data["user_id"] == emp1_id
    assert ticket_data["user_id"] != emp2_id


def test_comment_creation_ignores_client_provided_user_id(client):
    """POST /api/v1/tickets/{id}/comments ignores spoofed user_id and sets author to current_user.id."""
    headers, user_id = register_and_login_user(client, email="comment_spoof@example.com")

    t_res = client.post(
        "/api/v1/tickets",
        json={"title": "Comment Spoof Target", "category": "Testing"},
        headers=headers,
    )
    ticket_id = t_res.json()["id"]

    # Client passes user_id=999999 in comment body
    comm_res = client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        json={"message": "Forged author comment", "user_id": 999999},
        headers=headers,
    )
    assert comm_res.status_code == 201
    comm_data = comm_res.json()
    assert comm_data["user_id"] == user_id
    assert comm_data["user_id"] != 999999


def test_patch_ticket_cannot_change_ticket_user_id(client, db_session):
    """PATCH /api/v1/tickets/{id} does not allow reassigning ticket user_id."""
    headers_emp1, emp1_id = register_and_login_user(client, email="patch_owner@example.com")
    headers_staff, staff_id = create_support_staff_user(db_session, client, email="patch_staff@example.com")

    # Create ticket
    t_res = client.post(
        "/api/v1/tickets",
        json={"title": "Immutable Ownership Ticket", "category": "Testing"},
        headers=headers_emp1,
    )
    ticket_id = t_res.json()["id"]

    # Even support staff cannot reassign ownership via PATCH (user_id is ignored/omitted)
    patch_res = client.patch(
        f"/api/v1/tickets/{ticket_id}",
        json={"user_id": staff_id, "title": "New Title"},
        headers=headers_staff,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["user_id"] == emp1_id
    assert patch_res.json()["title"] == "New Title"


# ==========================================
# Part 3.E: Edge Cases & Invalid Role Tests
# ==========================================

def test_access_nonexistent_ticket_returns_404(client):
    """Authenticated operations on nonexistent tickets return HTTP 404 Problem Details."""
    headers, _ = register_and_login_user(client, email="edge_404@example.com")

    # Nonexistent ticket GET
    res_get = client.get("/api/v1/tickets/999999", headers=headers)
    assert res_get.status_code == 404
    assert "application/problem+json" in res_get.headers.get("content-type", "")

    # Nonexistent ticket PATCH
    res_patch = client.patch("/api/v1/tickets/999999", json={"title": "Ghost"}, headers=headers)
    assert res_patch.status_code == 404
    assert "application/problem+json" in res_patch.headers.get("content-type", "")

    # Nonexistent ticket DELETE
    res_del = client.delete("/api/v1/tickets/999999", headers=headers)
    assert res_del.status_code == 404
    assert "application/problem+json" in res_del.headers.get("content-type", "")

    # Nonexistent ticket comment GET
    res_comm_get = client.get("/api/v1/tickets/999999/comments", headers=headers)
    assert res_comm_get.status_code == 404
    assert "application/problem+json" in res_comm_get.headers.get("content-type", "")

    # Nonexistent ticket comment POST
    res_comm_post = client.post(
        "/api/v1/tickets/999999/comments",
        json={"message": "Ghost comment"},
        headers=headers,
    )
    assert res_comm_post.status_code == 404
    assert "application/problem+json" in res_comm_post.headers.get("content-type", "")


def test_user_with_invalid_or_unexpected_role_is_denied_access(client):
    """Verify that a user with an unexpected or unrecognized role cannot access other users' tickets."""
    # Register a standard employee
    headers_emp, emp_id = register_and_login_user(client, email="legit_emp@example.com")
    t_res = client.post(
        "/api/v1/tickets",
        json={"title": "Important Company Ticket", "category": "IT"},
        headers=headers_emp,
    )
    assert t_res.status_code == 201
    ticket_id = t_res.json()["id"]

    # Register an attacker user
    headers_attacker, attacker_id = register_and_login_user(client, email="attacker_role@example.com")

    # Override get_current_user to return an authenticated user with an unrecognized role (e.g. 'guest')
    from routers.auth import get_current_user
    from main import app

    def mock_user_with_guest_role():
        fake_user = User(
            id=attacker_id,
            name="Attacker Guest",
            email="attacker_role@example.com",
            role="guest",  # Invalid/unexpected role
        )
        return fake_user

    app.dependency_overrides[get_current_user] = mock_user_with_guest_role

    try:
        # User with unexpected role tries to access Employee's ticket -> must be denied HTTP 403
        res = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers_attacker)
        assert res.status_code == 403
        assert res.json()["detail"] == "You do not have permission to access this ticket"

        # Unexpected role user listing must NOT include the employee's ticket
        list_res = client.get("/api/v1/tickets", headers=headers_attacker)
        assert list_res.status_code == 200
        assert ticket_id not in [t["id"] for t in list_res.json()["items"]]
    finally:
        app.dependency_overrides.pop(get_current_user, None)



