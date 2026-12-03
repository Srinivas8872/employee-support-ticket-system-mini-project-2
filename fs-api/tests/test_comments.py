import pytest

from models import Comment

# ==========================================
# Helpers
# ==========================================

def setup_user_and_ticket(client, email="comment_tester@example.com", password="Password123!"):
    """Helper to create/register a user, log in, create a ticket, returning (user_id, ticket_id, headers)."""
    client.post(
        "/auth/register",
        json={"name": "Comment Tester", "email": email, "password": password},
    )
    login_res = client.post(
        "/token",
        data={"username": email, "password": password},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    users_res = client.get("/api/v1/users")
    user_id = next(u["id"] for u in users_res.json() if u["email"] == email)

    t_res = client.post(
        "/api/v1/tickets",
        json={"title": "Comment Target", "category": "Testing"},
        headers=headers,
    )
    assert t_res.status_code == 201
    ticket_id = t_res.json()["id"]

    return user_id, ticket_id, headers


# ==========================================
# Comment API Tests
# ==========================================

def test_create_valid_comment_success(client):
    """Create a valid comment for an existing ticket and user, verifying HTTP 201 and returned fields."""
    user_id, ticket_id, headers = setup_user_and_ticket(client, email="comm_valid@example.com")

    payload = {
        "message": "Investigating server crash logs right now.",
        "user_id": user_id,
    }
    response = client.post(f"/api/v1/tickets/{ticket_id}/comments", json=payload, headers=headers)

    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    assert isinstance(data["id"], int)
    assert data["message"] == "Investigating server crash logs right now."
    assert data["ticket_id"] == ticket_id
    assert data["user_id"] == user_id
    assert "created_at" in data


def test_list_comments_for_ticket_success(client):
    """Retrieve comments for a ticket and verify ordering and fields."""
    user_id, ticket_id, headers = setup_user_and_ticket(client, email="comm_list@example.com")

    # Add multiple comments
    c1 = client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        json={"message": "First update", "user_id": user_id},
        headers=headers,
    ).json()
    c2 = client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        json={"message": "Second update", "user_id": user_id},
        headers=headers,
    ).json()

    response = client.get(f"/api/v1/tickets/{ticket_id}/comments", headers=headers)
    assert response.status_code == 200
    comments = response.json()
    assert len(comments) == 2
    assert comments[0]["id"] == c1["id"]
    assert comments[0]["message"] == "First update"
    assert comments[1]["id"] == c2["id"]
    assert comments[1]["message"] == "Second update"


@pytest.mark.parametrize(
    "invalid_message",
    [
        "",
        "   ",
        "\t \n",
    ],
)
def test_create_comment_rejects_empty_or_whitespace_message(client, invalid_message):
    """Empty and whitespace-only comment messages return HTTP 422 Problem Details."""
    user_id, ticket_id, headers = setup_user_and_ticket(client, email="comm_whitespace@example.com")

    response = client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        json={"message": invalid_message, "user_id": user_id},
        headers=headers,
    )
    assert response.status_code == 422
    assert "application/problem+json" in response.headers.get("content-type", "")
    data = response.json()
    assert data["status"] == 422
    assert data["title"] == "Unprocessable Entity"


def test_create_comment_nonexistent_ticket_returns_404(client):
    """Adding a comment to a nonexistent ticket returns HTTP 404 Problem Details."""
    _, _, headers = setup_user_and_ticket(client, email="comm_noticket@example.com")

    response = client.post(
        "/api/v1/tickets/999999/comments",
        json={"message": "Ghost ticket comment"},
        headers=headers,
    )
    assert response.status_code == 404
    assert "application/problem+json" in response.headers.get("content-type", "")
    assert "Ticket with ID 999999 was not found" in response.json()["detail"]


def test_create_comment_unauthenticated_returns_401(client):
    """Adding a comment without authentication returns HTTP 401 Unauthorized with WWW-Authenticate header."""
    _, ticket_id, _ = setup_user_and_ticket(client, email="comm_unauth@example.com")

    response = client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        json={"message": "Ghost user comment"},
    )
    assert response.status_code == 401
    assert "application/problem+json" in response.headers.get("content-type", "")
    assert "bearer" in response.headers.get("www-authenticate", "").lower()


def test_get_comments_nonexistent_ticket_returns_404(client):
    """Retrieving comments for a nonexistent ticket returns HTTP 404 Problem Details."""
    _, _, headers = setup_user_and_ticket(client, email="comm_nonexistent_get@example.com")
    response = client.get("/api/v1/tickets/999999/comments", headers=headers)
    assert response.status_code == 404
    assert "application/problem+json" in response.headers.get("content-type", "")


def test_comments_removed_on_parent_ticket_deletion(client, db_session):
    """Verify comments are automatically deleted when their parent ticket is deleted."""
    user_id, ticket_id, headers = setup_user_and_ticket(client, email="comm_cascade@example.com")

    # Add comment
    res = client.post(
        f"/api/v1/tickets/{ticket_id}/comments",
        json={"message": "Will be deleted", "user_id": user_id},
        headers=headers,
    )
    assert res.status_code == 201

    # Delete ticket
    del_res = client.delete(f"/api/v1/tickets/{ticket_id}", headers=headers)
    assert del_res.status_code == 204

    # Direct database check
    remaining = db_session.query(Comment).filter(Comment.ticket_id == ticket_id).all()
    assert len(remaining) == 0
