
from models import User, UserRole
from security.auth import decode_access_token, verify_password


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
