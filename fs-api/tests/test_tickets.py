import pytest
from models import Comment, Ticket, TicketPriority, TicketStatus, User


# ==========================================
# Helpers
# ==========================================

def create_sample_user(client, name="Ticket Creator", email="creator@example.com", role="employee", password="Password123!"):
    """Helper to create/register a test user, log in, and return (user_id, headers)."""
    client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    login_res = client.post(
        "/token",
        data={"username": email, "password": password},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    users_res = client.get("/api/v1/users")
    user_id = next(u["id"] for u in users_res.json() if u["email"] == email)
    return user_id, headers


# ==========================================
# 1. Ticket Creation Tests
# ==========================================

def test_create_ticket_success(client):
    """Create a valid ticket with an existing user and verify HTTP 201, fields, and defaults."""
    user_id, headers = create_sample_user(client, email="ticket_creator_1@example.com")

    payload = {
        "title": "Network connectivity issue",
        "description": "Unable to connect to internal VPN server",
        "category": "Network",
        "priority": "high",
        "user_id": user_id,
    }
    response = client.post("/api/v1/tickets", json=payload, headers=headers)

    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    assert data["title"] == "Network connectivity issue"
    assert data["description"] == "Unable to connect to internal VPN server"
    assert data["category"] == "Network"
    assert data["priority"] == "high"
    assert data["status"] == "open"  # Default status
    assert data["user_id"] == user_id
    assert "created_at" in data
    assert "updated_at" in data


def test_create_ticket_default_priority(client):
    """Ticket created without explicit priority defaults to 'low' and status 'open'."""
    user_id, headers = create_sample_user(client, email="ticket_creator_2@example.com")

    payload = {
        "title": "Minor typo in documentation",
        "category": "Documentation",
        "user_id": user_id,
    }
    response = client.post("/api/v1/tickets", json=payload, headers=headers)

    assert response.status_code == 201
    data = response.json()
    assert data["priority"] == "low"
    assert data["status"] == "open"
    assert data["description"] is None


def test_create_ticket_unauthenticated_returns_401(client):
    """Attempting to create a ticket without authentication returns HTTP 401 Unauthorized."""
    payload = {
        "title": "Orphan ticket",
        "category": "General",
        "priority": "low",
        "user_id": 999999,
    }
    response = client.post("/api/v1/tickets", json=payload)

    assert response.status_code == 401
    assert "bearer" in response.headers.get("www-authenticate", "").lower()
    data = response.json()
    assert data["status"] == 401
    assert data["title"] == "Unauthorized"


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {"title": "", "category": "General", "priority": "low"},
        {"title": "   ", "category": "General", "priority": "low"},
        {"title": "Valid Title", "category": "", "priority": "low"},
        {"title": "Valid Title", "category": "General", "priority": "urgent"},
    ],
    ids=["empty_title", "whitespace_title", "empty_category", "invalid_priority"],
)
def test_create_ticket_rejects_invalid_payloads(client, invalid_payload):
    """Empty/whitespace title, empty category, and invalid priority return HTTP 422 Problem Details."""
    _, headers = create_sample_user(client, email="ticket_invalid_create@example.com")
    response = client.post("/api/v1/tickets", json=invalid_payload, headers=headers)

    assert response.status_code == 422
    assert "application/problem+json" in response.headers.get("content-type", "")
    data = response.json()
    assert data["type"] == "about:blank"
    assert data["title"] == "Unprocessable Entity"
    assert data["status"] == 422
    assert data["detail"] == "Invalid request data"


# ==========================================
# 2. Ticket Retrieval Tests
# ==========================================

def test_get_ticket_by_id_success(client):
    """Retrieve an existing ticket and verify HTTP 200 with all fields."""
    user_id, headers = create_sample_user(client, email="ticket_retrieval@example.com")
    create_res = client.post(
        "/api/v1/tickets",
        json={
            "title": "Hardware replacement",
            "category": "Hardware",
            "priority": "medium",
            "user_id": user_id,
        },
        headers=headers,
    )
    assert create_res.status_code == 201
    ticket_id = create_res.json()["id"]

    get_res = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers)
    assert get_res.status_code == 200
    data = get_res.json()
    assert data["id"] == ticket_id
    assert data["title"] == "Hardware replacement"
    assert data["category"] == "Hardware"
    assert data["priority"] == "medium"
    assert data["status"] == "open"
    assert data["user_id"] == user_id


def test_get_nonexistent_ticket_returns_404(client):
    """Retrieving a nonexistent ticket returns HTTP 404 Problem Details."""
    _, headers = create_sample_user(client, email="ticket_not_found@example.com")
    response = client.get("/api/v1/tickets/999999", headers=headers)

    assert response.status_code == 404
    assert "application/problem+json" in response.headers.get("content-type", "")
    data = response.json()
    assert data["status"] == 404
    assert data["title"] == "Not Found"


# ==========================================
# 3. Ticket Update (PATCH) Tests
# ==========================================

def test_patch_ticket_partial_update_preserves_unsupplied_fields(client):
    """Partial update via PATCH modifies only supplied fields and preserves the rest."""
    user_id, headers = create_sample_user(client, email="ticket_patch@example.com")
    ticket = client.post(
        "/api/v1/tickets",
        json={
            "title": "Original Title",
            "description": "Original Description",
            "category": "Support",
            "priority": "low",
            "user_id": user_id,
        },
        headers=headers,
    ).json()

    patch_res = client.patch(
        f"/api/v1/tickets/{ticket['id']}",
        json={"title": "Updated Title", "status": "in_progress"},
        headers=headers,
    )
    assert patch_res.status_code == 200
    updated = patch_res.json()
    assert updated["id"] == ticket["id"]
    assert updated["title"] == "Updated Title"
    assert updated["status"] == "in_progress"
    # Preserved fields
    assert updated["description"] == "Original Description"
    assert updated["category"] == "Support"
    assert updated["priority"] == "low"
    assert updated["user_id"] == user_id


def test_patch_ticket_set_description_to_null(client):
    """Verify description can be explicitly cleared by setting to null."""
    user_id, headers = create_sample_user(client, email="ticket_patch_desc@example.com")
    ticket = client.post(
        "/api/v1/tickets",
        json={
            "title": "Ticket with description",
            "description": "Needs clearing",
            "category": "Support",
            "user_id": user_id,
        },
        headers=headers,
    ).json()

    patch_res = client.patch(
        f"/api/v1/tickets/{ticket['id']}",
        json={"description": None},
        headers=headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["description"] is None


@pytest.mark.parametrize("field", ["title", "category", "priority", "status"])
def test_patch_ticket_rejects_explicit_null_for_required_fields(client, field):
    """Explicit null for required fields in PATCH must be rejected with HTTP 422."""
    user_id, headers = create_sample_user(client, email=f"ticket_null_{field}@example.com")
    ticket = client.post(
        "/api/v1/tickets",
        json={"title": "Test Title", "category": "General", "user_id": user_id},
        headers=headers,
    ).json()

    response = client.patch(f"/api/v1/tickets/{ticket['id']}", json={field: None}, headers=headers)
    assert response.status_code == 422
    assert "application/problem+json" in response.headers.get("content-type", "")


@pytest.mark.parametrize(
    "invalid_patch",
    [
        {"title": ""},
        {"title": "   "},
        {"category": ""},
        {"category": "   "},
        {"priority": "urgent"},
        {"status": "deleted"},
    ],
)
def test_patch_ticket_rejects_empty_whitespace_or_unsupported_enums(client, invalid_patch):
    """Empty strings, whitespace-only, and invalid enum values are rejected with HTTP 422."""
    user_id, headers = create_sample_user(client, email="ticket_invalid_patch@example.com")
    ticket = client.post(
        "/api/v1/tickets",
        json={"title": "Test Title", "category": "General", "user_id": user_id},
        headers=headers,
    ).json()

    response = client.patch(f"/api/v1/tickets/{ticket['id']}", json=invalid_patch, headers=headers)
    assert response.status_code == 422
    assert "application/problem+json" in response.headers.get("content-type", "")


def test_patch_nonexistent_ticket_returns_404(client):
    """PATCH on a nonexistent ticket returns HTTP 404 Problem Details."""
    _, headers = create_sample_user(client, email="patch_not_found@example.com")
    response = client.patch("/api/v1/tickets/999999", json={"title": "New Title"}, headers=headers)
    assert response.status_code == 404
    assert "application/problem+json" in response.headers.get("content-type", "")


# ==========================================
# 4. Ticket Deletion Tests
# ==========================================

def test_delete_ticket_success_and_cascades_comments(client, db_session):
    """Deleting a ticket returns 204 and automatically removes associated comments via cascade."""
    user_id, headers = create_sample_user(client, email="ticket_delete@example.com")
    ticket = client.post(
        "/api/v1/tickets",
        json={"title": "To be deleted", "category": "Temp", "user_id": user_id},
        headers=headers,
    ).json()
    ticket_id = ticket["id"]

    # Add comments
    c1 = client.post(f"/api/v1/tickets/{ticket_id}/comments", json={"message": "Comment 1"}, headers=headers)
    c2 = client.post(f"/api/v1/tickets/{ticket_id}/comments", json={"message": "Comment 2"}, headers=headers)
    assert c1.status_code == 201
    assert c2.status_code == 201

    # Delete ticket
    del_res = client.delete(f"/api/v1/tickets/{ticket_id}", headers=headers)
    assert del_res.status_code == 204
    assert del_res.text == ""

    # Verify ticket is gone (subsequent GET returns 404)
    get_res = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers)
    assert get_res.status_code == 404

    # Verify associated comments are removed from the database
    remaining_comments = (
        db_session.query(Comment)
        .filter(Comment.ticket_id == ticket_id)
        .all()
    )
    assert len(remaining_comments) == 0


def test_delete_nonexistent_ticket_returns_404(client):
    """Deleting a nonexistent ticket returns HTTP 404 Problem Details."""
    _, headers = create_sample_user(client, email="del_not_found@example.com")
    response = client.delete("/api/v1/tickets/999999", headers=headers)
    assert response.status_code == 404
    assert "application/problem+json" in response.headers.get("content-type", "")


# ==========================================
# 5. Filtering and Pagination Tests
# ==========================================

def test_tickets_filtering_and_pagination(client):
    """Verify status filter, priority filter, combined filter, and pagination envelope."""
    user_id, headers = create_sample_user(client, email="filter_user@example.com")

    # Create distinct test tickets
    created_tickets = [
        {"title": "T1", "category": "Bug", "priority": "high"},
        {"title": "T2", "category": "Feature", "priority": "medium"},
        {"title": "T3", "category": "Bug", "priority": "high"},
        {"title": "T4", "category": "Support", "priority": "low"},
    ]
    t_ids = []
    for payload in created_tickets:
        res = client.post("/api/v1/tickets", json=payload, headers=headers)
        assert res.status_code == 201
        t_ids.append(res.json()["id"])

    # Update T1 to closed
    client.patch(f"/api/v1/tickets/{t_ids[0]}", json={"status": "closed"}, headers=headers)

    # 1. Filter by priority=high
    res_high = client.get("/api/v1/tickets?priority=high", headers=headers)
    assert res_high.status_code == 200
    data_high = res_high.json()
    assert data_high["total"] == 2
    for item in data_high["items"]:
        assert item["priority"] == "high"

    # 2. Filter by status=closed
    res_closed = client.get("/api/v1/tickets?status=closed", headers=headers)
    assert res_closed.status_code == 200
    data_closed = res_closed.json()
    assert data_closed["total"] == 1
    assert data_closed["items"][0]["id"] == t_ids[0]
    assert data_closed["items"][0]["status"] == "closed"

    # 3. Combined filter: status=open & priority=high
    res_comb = client.get("/api/v1/tickets?status=open&priority=high", headers=headers)
    assert res_comb.status_code == 200
    data_comb = res_comb.json()
    assert data_comb["total"] == 1
    assert data_comb["items"][0]["id"] == t_ids[2]

    # 4. Pagination: skip=1, limit=2
    res_page = client.get("/api/v1/tickets?skip=1&limit=2", headers=headers)
    assert res_page.status_code == 200
    data_page = res_page.json()
    assert data_page["total"] >= 4
    assert data_page["skip"] == 1
    assert data_page["limit"] == 2
    assert len(data_page["items"]) == 2


@pytest.mark.parametrize(
    "query_params",
    [
        "skip=-1",
        "limit=0",
        "limit=101",
        "status=invalid_status",
        "priority=invalid_priority",
    ],
)
def test_tickets_invalid_query_parameters_return_422(client, query_params):
    """Invalid pagination (skip < 0, limit < 1, limit > 100) and invalid enums return HTTP 422."""
    _, headers = create_sample_user(client, email=f"param_user_{hash(query_params)}@example.com")
    response = client.get(f"/api/v1/tickets?{query_params}", headers=headers)
    assert response.status_code == 422
    assert "application/problem+json" in response.headers.get("content-type", "")
