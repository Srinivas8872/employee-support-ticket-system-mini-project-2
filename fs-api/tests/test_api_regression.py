import pytest
from fastapi.testclient import TestClient
from models import Project, TaskModel
from main import app


# ==========================================
# Helpers
# ==========================================

def get_authenticated_headers(client, email="regression_employee@example.com", password="SecurePass123!"):
    """Helper to register and log in a test employee and return Authorization headers."""
    client.post(
        "/auth/register",
        json={
            "name": "Regression Employee",
            "email": email,
            "password": password,
        },
    )
    login_res = client.post(
        "/token",
        data={
            "username": email,
            "password": password,
        },
    )
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def create_sample_project(db_session, name="Regression Project"):
    """Helper to create a parent Project in the test database."""
    proj = Project(name=name, description="Regression testing project")
    db_session.add(proj)
    db_session.commit()
    db_session.refresh(proj)
    return proj.id


# ==========================================
# Root & Task API Regression Tests
# ==========================================

def test_root_welcome_endpoint(client):
    """Verify existing GET / returns HTTP 200 with application welcome message."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert "FS API" in data["message"]


def test_create_and_retrieve_task(client, db_session):
    """Verify existing task creation and retrieval by ID."""
    headers = get_authenticated_headers(client, email="create_retrieve@example.com")
    proj_id = create_sample_project(db_session)

    # Create task
    task_payload = {
        "title": "Regression Task",
        "description": "Task created during regression test",
        "completed": False,
        "project_id": proj_id,
    }
    create_res = client.post("/tasks", json=task_payload, headers=headers)
    assert create_res.status_code == 201
    task_data = create_res.json()
    task_id = task_data["id"]
    assert task_data["title"] == "Regression Task"
    assert task_data["completed"] is False
    assert task_data["project_id"] == proj_id

    # Retrieve task
    get_res = client.get(f"/tasks/{task_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == task_id
    assert get_res.json()["title"] == "Regression Task"


def test_list_tasks_with_filter(client, db_session):
    """Verify existing GET /tasks endpoint with optional completed filter."""
    headers = get_authenticated_headers(client, email="list_filter@example.com")
    proj_id = create_sample_project(db_session)

    client.post("/tasks", json={"title": "Pending Task", "completed": False, "project_id": proj_id}, headers=headers)
    client.post("/tasks", json={"title": "Done Task", "completed": True, "project_id": proj_id}, headers=headers)

    # List all
    all_res = client.get("/tasks", headers=headers)
    assert all_res.status_code == 200
    assert len(all_res.json()) >= 2

    # Filter completed=True
    done_res = client.get("/tasks?completed=true", headers=headers)
    assert done_res.status_code == 200
    for t in done_res.json():
        assert t["completed"] is True


def test_update_and_patch_task(client, db_session):
    """Verify existing PUT /tasks/{id} and PATCH /tasks/{id} behavior."""
    headers = get_authenticated_headers(client, email="update_patch@example.com")
    proj_id = create_sample_project(db_session)
    task = client.post("/tasks", json={"title": "Initial", "description": "Init", "completed": False, "project_id": proj_id}, headers=headers).json()
    task_id = task["id"]

    # PUT update
    put_res = client.put(f"/tasks/{task_id}", json={"title": "PUT Updated", "description": "PUT desc", "completed": True}, headers=headers)
    assert put_res.status_code == 200
    assert put_res.json()["title"] == "PUT Updated"
    assert put_res.json()["completed"] is True

    # PATCH partial update
    patch_res = client.patch(f"/tasks/{task_id}", json={"completed": False}, headers=headers)
    assert patch_res.status_code == 200
    assert patch_res.json()["title"] == "PUT Updated"
    assert patch_res.json()["completed"] is False


def test_delete_task_success(client, db_session):
    """Verify existing DELETE /tasks/{id} returns 204 and removes task."""
    headers = get_authenticated_headers(client, email="delete_task@example.com")
    proj_id = create_sample_project(db_session)
    task = client.post("/tasks", json={"title": "To Delete", "completed": False, "project_id": proj_id}, headers=headers).json()
    task_id = task["id"]

    del_res = client.delete(f"/tasks/{task_id}", headers=headers)
    assert del_res.status_code == 204

    # Verify subsequent GET returns 404 Problem Details
    get_res = client.get(f"/tasks/{task_id}", headers=headers)
    assert get_res.status_code == 404
    assert "application/problem+json" in get_res.headers.get("content-type", "")
    assert get_res.json()["title"] == "Not Found"


def test_missing_task_returns_404_problem_details(client):
    """Verify accessing nonexistent task returns HTTP 404 with application/problem+json."""
    headers = get_authenticated_headers(client, email="missing_task@example.com")
    response = client.get("/tasks/999999", headers=headers)
    assert response.status_code == 404
    assert "application/problem+json" in response.headers.get("content-type", "")
    data = response.json()
    assert data["type"] == "about:blank"
    assert data["status"] == 404
    assert data["title"] == "Not Found"


def test_invalid_task_payload_returns_422_problem_details(client):
    """Verify invalid request payload on /tasks returns HTTP 422 with application/problem+json."""
    headers = get_authenticated_headers(client, email="invalid_payload@example.com")
    response = client.post("/tasks", json={"title": "", "project_id": "not-an-int"}, headers=headers)
    assert response.status_code == 422
    assert "application/problem+json" in response.headers.get("content-type", "")
    data = response.json()
    assert data["type"] == "about:blank"
    assert data["status"] == 422
    assert data["title"] == "Unprocessable Entity"
    assert data["detail"] == "Invalid request data"


# ==========================================
# Generic 500 Exception Handler Test
# ==========================================

def test_generic_exception_handler_returns_safe_500():
    """Verify unhandled exceptions trigger 500 Problem Details without leaking trace details.
    
    Uses a temporary test route attached via include_router during test execution only.
    """
    from fastapi import APIRouter
    temp_router = APIRouter()

    @temp_router.get("/temp-raise-500")
    def trigger_internal_error():
        raise RuntimeError("Confidential database internal server error details")

    app.include_router(temp_router)
    try:
        with TestClient(app, raise_server_exceptions=False) as test_client:
            response = test_client.get("/temp-raise-500")
            assert response.status_code == 500
            assert "application/problem+json" in response.headers.get("content-type", "")
            data = response.json()
            assert data["type"] == "about:blank"
            assert data["status"] == 500
            assert data["title"] == "Internal Server Error"
            assert data["detail"] == "An unexpected error occurred"
            # Ensure confidential detail is NOT exposed
            assert "Confidential" not in response.text
    finally:
        # Clean up temporary test route
        app.router.routes = [r for r in app.router.routes if getattr(r, "path", None) != "/temp-raise-500"]
