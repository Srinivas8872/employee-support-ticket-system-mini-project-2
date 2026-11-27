import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from models import Comment, Ticket, TicketPriority, TicketStatus, User, UserRole


# ==========================================
# A. User Creation Tests
# ==========================================

def test_create_valid_employee_user(client):
    """Create a valid employee user and verify HTTP 201, returned ID, name, email, and role."""
    payload = {
        "name": "Alice Employee",
        "email": "alice.employee@example.com",
        "role": "employee",
    }
    response = client.post("/api/v1/users", json=payload)

    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    assert isinstance(data["id"], int)
    assert data["name"] == "Alice Employee"
    assert data["email"] == "alice.employee@example.com"
    assert data["role"] == "employee"
    assert "created_at" in data


def test_create_valid_support_staff_user(client):
    """Create a valid support_staff user and verify generated ID and created_at fields."""
    payload = {
        "name": "Bob Support",
        "email": "bob.support@example.com",
        "role": "support_staff",
    }
    response = client.post("/api/v1/users", json=payload)

    assert response.status_code == 201
    data = response.json()
    assert isinstance(data["id"], int)
    assert data["name"] == "Bob Support"
    assert data["email"] == "bob.support@example.com"
    assert data["role"] == "support_staff"
    assert data["created_at"] is not None


# ==========================================
# B. Duplicate Email Tests
# ==========================================

def test_create_user_duplicate_email(client, db_session):
    """Attempting to create another user with an existing email returns HTTP 409 Problem Details."""
    payload = {
        "name": "Charlie Unique",
        "email": "charlie.unique@example.com",
        "role": "employee",
    }
    # 1. First creation succeeds
    res1 = client.post("/api/v1/users", json=payload)
    assert res1.status_code == 201

    # 2. Second creation with duplicate email fails with 409
    res2 = client.post("/api/v1/users", json=payload)
    assert res2.status_code == 409
    assert "application/problem+json" in res2.headers.get("content-type", "")
    error_data = res2.json()
    assert error_data["status"] == 409
    assert error_data["title"] == "Conflict"
    assert "detail" in error_data

    # 3. Verify database contains only one user with that email
    users_with_email = (
        db_session.query(User)
        .filter(User.email == "charlie.unique@example.com")
        .all()
    )
    assert len(users_with_email) == 1


# ==========================================
# C. Input Validation Tests
# ==========================================

@pytest.mark.parametrize(
    "invalid_payload,expected_field",
    [
        ({"email": "valid@example.com", "role": "employee"}, "name missing"),
        ({"name": "Test User", "role": "employee"}, "email missing"),
        ({"name": "Test User", "email": "not-an-email", "role": "employee"}, "invalid email"),
        ({"name": "Test User", "email": "valid@example.com", "role": "admin"}, "invalid role"),
        ({"name": "", "email": "valid@example.com", "role": "employee"}, "empty name"),
        ({"name": "   ", "email": "valid@example.com", "role": "employee"}, "whitespace name"),
        ({"name": "\t \n", "email": "valid@example.com", "role": "employee"}, "newline whitespace name"),
    ],
)
def test_create_user_validation_errors(client, invalid_payload, expected_field):
    """Verify HTTP 422 Problem Details for missing or invalid user fields."""
    response = client.post("/api/v1/users", json=invalid_payload)

    assert response.status_code == 422
    assert "application/problem+json" in response.headers.get("content-type", "")
    data = response.json()
    assert data["status"] == 422
    assert data["title"] == "Unprocessable Entity"
    assert "detail" in data


# ==========================================
# D. User Retrieval Tests
# ==========================================

def test_get_user_by_id_success(client):
    """Retrieve an existing user by ID and verify HTTP 200 with correct fields."""
    # Create user
    create_res = client.post(
        "/api/v1/users",
        json={
            "name": "Dana Retrieval",
            "email": "dana.retrieval@example.com",
            "role": "employee",
        },
    )
    assert create_res.status_code == 201
    user_id = create_res.json()["id"]

    # Retrieve user
    get_res = client.get(f"/api/v1/users/{user_id}")
    assert get_res.status_code == 200
    data = get_res.json()
    assert data["id"] == user_id
    assert data["name"] == "Dana Retrieval"
    assert data["email"] == "dana.retrieval@example.com"
    assert data["role"] == "employee"
    assert "created_at" in data


def test_get_nonexistent_user_returns_404(client):
    """Retrieving a nonexistent user ID returns HTTP 404 Problem Details."""
    response = client.get("/api/v1/users/999999")

    assert response.status_code == 404
    assert "application/problem+json" in response.headers.get("content-type", "")
    data = response.json()
    assert data["status"] == 404
    assert data["title"] == "Not Found"
    assert "detail" in data


# ==========================================
# E. User Listing Tests
# ==========================================

def test_list_users_success(client):
    """Verify GET /api/v1/users returns all created users with expected fields."""
    users_to_create = [
        {"name": "User One", "email": "user1@example.com", "role": "employee"},
        {"name": "User Two", "email": "user2@example.com", "role": "support_staff"},
        {"name": "User Three", "email": "user3@example.com", "role": "employee"},
    ]
    created_ids = []
    for payload in users_to_create:
        res = client.post("/api/v1/users", json=payload)
        assert res.status_code == 201
        created_ids.append(res.json()["id"])

    # List all users
    list_res = client.get("/api/v1/users")
    assert list_res.status_code == 200
    data = list_res.json()
    assert isinstance(data, list)
    assert len(data) >= 3

    # Check that each created user exists in the list
    listed_ids = [u["id"] for u in data]
    for cid in created_ids:
        assert cid in listed_ids

    # Verify structure of items
    for item in data:
        assert "id" in item
        assert "name" in item
        assert "email" in item
        assert "role" in item
        assert "created_at" in item


# ==========================================
# F. User Deletion Safety Tests
# ==========================================

def test_no_user_deletion_api_endpoint(client):
    """Verify that there is no HTTP DELETE endpoint for users (returns 405 Method Not Allowed)."""
    response = client.delete("/api/v1/users/1")
    assert response.status_code == 405


def test_prevent_direct_db_user_deletion_with_tickets(db_session):
    """Verify that SQLite foreign key constraint and passive_deletes prevent deleting a user with tickets."""
    # Create user
    user = User(
        name="Parent User",
        email="parent.user@example.com",
        role="employee",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    # Create ticket referencing user
    ticket = Ticket(
        title="Dependent Ticket",
        description="Ticket referencing parent user",
        category="General",
        priority=TicketPriority.LOW.value,
        status=TicketStatus.OPEN.value,
        user_id=user.id,
    )
    db_session.add(ticket)
    db_session.commit()

    # Attempt to delete user directly via session: must raise IntegrityError due to FK constraint
    db_session.delete(user)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
