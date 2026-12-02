
from datetime import datetime, timedelta, timezone

import jwt

from config import settings
from models import User, UserRole
from security.auth import create_access_token, decode_access_token, verify_password


def register_test_user(client, email="test@example.com"):
    return client.post(
        "/auth/register",
        json={
            "name": "Test Employee",
            "email": email,
            "password": "SecurePass123!",
        },
    )


def test_register_user_success(client, db_session):
    response = register_test_user(client)

    assert response.status_code == 201
    assert response.json()["email"] == "test@example.com"
    assert "hashed_password" not in response.json()

    user = db_session.query(User).filter(
        User.email == "test@example.com"
    ).first()

    assert user is not None
    assert user.role == UserRole.EMPLOYEE.value
    assert user.hashed_password != "SecurePass123!"
    assert verify_password("SecurePass123!", user.hashed_password)


def test_registration_rejects_duplicate_email(client):
    register_test_user(client)

    response = register_test_user(client)

    assert response.status_code == 409


def test_public_registration_cannot_assign_support_role(client, db_session):
    response = client.post(
        "/auth/register",
        json={
            "name": "Test Employee",
            "email": "role@example.com",
            "password": "SecurePass123!",
            "role": "support_staff",
        },
    )

    assert response.status_code == 201

    user = db_session.query(User).filter(
        User.email == "role@example.com"
    ).first()

    assert user.role == UserRole.EMPLOYEE.value


def test_login_returns_jwt(client):
    register_test_user(client)

    response = client.post(
        "/token",
        data={
            "username": "test@example.com",
            "password": "SecurePass123!",
        },
    )

    assert response.status_code == 200

    token_data = response.json()
    assert token_data["token_type"] == "bearer"
    assert "access_token" in token_data

    payload = decode_access_token(token_data["access_token"])
    assert payload["sub"] == "1"


def test_login_rejects_wrong_password(client):
    register_test_user(client)

    response = client.post(
        "/token",
        data={
            "username": "test@example.com",
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def _assert_rejected_credentials(client, token: str) -> None:
    """Assert that a Bearer token is rejected with HTTP 401 and Problem Details."""
    response = client.get(
        "/api/v1/tickets",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401
    assert response.headers.get("www-authenticate") == "Bearer"
    assert "application/problem+json" in response.headers.get("content-type", "")
    data = response.json()
    assert data["status"] == 401
    assert data["detail"] == "Could not validate credentials"


def test_jwt_missing_sub_claim_returns_401(client):
    """A valid, unexpired JWT without a 'sub' claim returns HTTP 401."""
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {"iat": now, "exp": now + timedelta(minutes=15)},
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    _assert_rejected_credentials(client, token)


def test_jwt_non_integer_sub_claim_returns_401(client):
    """A valid, unexpired JWT with a non-integer 'sub' claim returns HTTP 401."""
    token = create_access_token("abc")
    _assert_rejected_credentials(client, token)


def test_jwt_nonexistent_user_id_returns_401(client):
    """A valid, unexpired JWT referencing a missing user ID returns HTTP 401."""
    token = create_access_token("999999")
    _assert_rejected_credentials(client, token)
