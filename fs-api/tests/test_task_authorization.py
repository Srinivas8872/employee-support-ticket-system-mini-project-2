"""Comprehensive Task Authorization and Ownership Tests for Day 12 Activity 2."""

from datetime import timedelta
import pytest
from models import Project, TaskModel, User, UserRole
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
    """Register an employee via public registration, login via /token, and return auth header and user ID."""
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
    """Create a support staff user directly in database (not via public registration) and login."""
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


def create_sample_project(db_session, name="Auth Test Project") -> int:
    """Create a sample project to satisfy foreign key constraint on tasks."""
    proj = Project(name=name, description="Project for auth tests")
    db_session.add(proj)
    db_session.commit()
    db_session.refresh(proj)
    return proj.id


# ==========================================
# A. Unauthenticated Requests
# ==========================================

def test_unauthenticated_requests_return_401(client):
    """Verify missing Bearer tokens return HTTP 401 with WWW-Authenticate header."""
    endpoints = [
        ("GET", "/tasks", None),
        ("POST", "/tasks", {"title": "No Auth", "project_id": 1}),
        ("GET", "/tasks/1", None),
        ("PUT", "/tasks/1", {"title": "Update", "description": ""}),
        ("PATCH", "/tasks/1", {"title": "Patch"}),
        ("DELETE", "/tasks/1", None),
    ]

    for method, path, json_data in endpoints:
        if method == "GET":
            res = client.get(path)
        elif method == "POST":
            res = client.post(path, json=json_data)
        elif method == "PUT":
            res = client.put(path, json=json_data)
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
        assert data["title"] == "Unauthorized"


# ==========================================
# B. Invalid and Expired Tokens
# ==========================================

def test_invalid_token_rejected_with_401(client):
    """Verify completely invalid or tampered JWT is rejected with HTTP 401."""
    headers = {"Authorization": "Bearer invalid.jwt.token"}
    res = client.get("/tasks", headers=headers)
    assert res.status_code == 401
    assert "bearer" in res.headers.get("www-authenticate", "").lower()
    assert res.json()["status"] == 401


def test_expired_token_rejected_with_401(client):
    """Verify expired JWT token created via token utilities is rejected with HTTP 401."""
    expired_token = create_access_token(
        subject="1",
        expires_delta=timedelta(minutes=-10),
    )
    headers = {"Authorization": f"Bearer {expired_token}"}
    res = client.get("/tasks", headers=headers)
    assert res.status_code == 401
    assert "bearer" in res.headers.get("www-authenticate", "").lower()
    assert res.json()["status"] == 401


# ==========================================
# C. Employee Ownership
# ==========================================

def test_employee_ownership_forbidden_cross_access(client, db_session):
    """Verify Employee B cannot access, update, or delete Employee A's task (HTTP 403)."""
    headers_a, id_a = register_and_login_user(
        client, name="Employee A", email="emp_a@test.com"
    )
    headers_b, id_b = register_and_login_user(
        client, name="Employee B", email="emp_b@test.com"
    )
    proj_id = create_sample_project(db_session, "Ownership Project")

    # Employee A creates a task
    create_res = client.post(
        "/tasks",
        json={
            "title": "Task of Employee A",
            "description": "Original description",
            "completed": False,
            "project_id": proj_id,
        },
        headers=headers_a,
    )
    assert create_res.status_code == 201
    task_id = create_res.json()["id"]

    # 1. Employee A can retrieve the task
    get_a = client.get(f"/tasks/{task_id}", headers=headers_a)
    assert get_a.status_code == 200
    assert get_a.json()["id"] == task_id

    # 2. Employee B cannot retrieve the task -> 403
    get_b = client.get(f"/tasks/{task_id}", headers=headers_b)
    assert get_b.status_code == 403
    assert get_b.json()["status"] == 403
    assert get_b.json()["title"] == "Forbidden"

    # 3. Employee B cannot update the task via PUT -> 403
    put_b = client.put(
        f"/tasks/{task_id}",
        json={"title": "Hacked Title", "description": "Hacked", "completed": True},
        headers=headers_b,
    )
    assert put_b.status_code == 403

    # 4. Employee B cannot partially update via PATCH -> 403
    patch_b = client.patch(
        f"/tasks/{task_id}",
        json={"completed": True},
        headers=headers_b,
    )
    assert patch_b.status_code == 403

    # 5. Employee B cannot delete the task -> 403
    del_b = client.delete(f"/tasks/{task_id}", headers=headers_b)
    assert del_b.status_code == 403

    # Verify task remains unchanged after forbidden attempts
    verify_res = client.get(f"/tasks/{task_id}", headers=headers_a)
    assert verify_res.status_code == 200
    task_state = verify_res.json()
    assert task_state["title"] == "Task of Employee A"
    assert task_state["description"] == "Original description"
    assert task_state["completed"] is False
    assert task_state["owner_id"] == id_a


# ==========================================
# D. Employee Task Listing
# ==========================================

def test_employee_task_listing_isolation_and_filter(client, db_session):
    """Verify employees list only their own tasks and completed filter works correctly."""
    headers_a, id_a = register_and_login_user(
        client, name="Listing Emp A", email="list_a@test.com"
    )
    headers_b, id_b = register_and_login_user(
        client, name="Listing Emp B", email="list_b@test.com"
    )
    proj_id = create_sample_project(db_session, "Listing Project")

    # Employee A creates 1 pending and 1 completed task
    client.post(
        "/tasks",
        json={"title": "A Pending", "completed": False, "project_id": proj_id},
        headers=headers_a,
    )
    client.post(
        "/tasks",
        json={"title": "A Done", "completed": True, "project_id": proj_id},
        headers=headers_a,
    )

    # Employee B creates 1 pending task
    client.post(
        "/tasks",
        json={"title": "B Pending", "completed": False, "project_id": proj_id},
        headers=headers_b,
    )

    # Employee A lists all tasks: should see only A's 2 tasks
    list_a = client.get("/tasks", headers=headers_a)
    assert list_a.status_code == 200
    items_a = list_a.json()
    assert len(items_a) == 2
    for t in items_a:
        assert t["owner_id"] == id_a

    # Employee B lists all tasks: should see only B's 1 task
    list_b = client.get("/tasks", headers=headers_b)
    assert list_b.status_code == 200
    items_b = list_b.json()
    assert len(items_b) == 1
    assert items_b[0]["owner_id"] == id_b

    # Test completed filter for Employee A
    done_a = client.get("/tasks?completed=true", headers=headers_a)
    assert done_a.status_code == 200
    assert len(done_a.json()) == 1
    assert done_a.json()[0]["title"] == "A Done"

    pending_a = client.get("/tasks?completed=false", headers=headers_a)
    assert pending_a.status_code == 200
    assert len(pending_a.json()) == 1
    assert pending_a.json()[0]["title"] == "A Pending"


# ==========================================
# E. Support Staff Access
# ==========================================

def test_support_staff_can_access_all_tasks(client, db_session):
    """Verify Support Staff can list, read, update, patch, and delete any employee's task."""
    headers_a, id_a = register_and_login_user(
        client, name="Worker A", email="worker_a@test.com"
    )
    headers_b, id_b = register_and_login_user(
        client, name="Worker B", email="worker_b@test.com"
    )
    headers_support, id_sup = create_support_staff_user(
        db_session, client, name="Staff Tech", email="staff_tech@test.com"
    )
    proj_id = create_sample_project(db_session, "Support Staff Project")

    # Employee A creates Task 1
    task_1 = client.post(
        "/tasks",
        json={"title": "Task 1", "description": "From A", "project_id": proj_id},
        headers=headers_a,
    ).json()

    # Employee B creates Task 2
    task_2 = client.post(
        "/tasks",
        json={"title": "Task 2", "description": "From B", "project_id": proj_id},
        headers=headers_b,
    ).json()

    # 1. Support staff lists all tasks: sees tasks from both employees
    all_tasks = client.get("/tasks", headers=headers_support)
    assert all_tasks.status_code == 200
    task_ids = [t["id"] for t in all_tasks.json()]
    assert task_1["id"] in task_ids
    assert task_2["id"] in task_ids

    # 2. Support staff retrieves another employee's task
    get_sup = client.get(f"/tasks/{task_1['id']}", headers=headers_support)
    assert get_sup.status_code == 200
    assert get_sup.json()["id"] == task_1["id"]

    # 3. Support staff updates another employee's task via PUT
    put_sup = client.put(
        f"/tasks/{task_1['id']}",
        json={"title": "Support Modified Title", "description": "Modified", "completed": True},
        headers=headers_support,
    )
    assert put_sup.status_code == 200
    assert put_sup.json()["title"] == "Support Modified Title"
    assert put_sup.json()["completed"] is True

    # 4. Support staff partially updates another employee's task via PATCH
    patch_sup = client.patch(
        f"/tasks/{task_2['id']}",
        json={"completed": True},
        headers=headers_support,
    )
    assert patch_sup.status_code == 200
    assert patch_sup.json()["completed"] is True

    # 5. Support staff deletes another employee's task
    del_sup = client.delete(f"/tasks/{task_1['id']}", headers=headers_support)
    assert del_sup.status_code == 204

    # Verify task is deleted
    assert client.get(f"/tasks/{task_1['id']}", headers=headers_support).status_code == 404


# ==========================================
# F. Legacy Task Access (owner_id is NULL)
# ==========================================

def test_legacy_task_without_owner(client, db_session):
    """Verify legacy tasks (owner_id=None) are blocked from employees (403) but accessible to support staff."""
    headers_emp, _ = register_and_login_user(
        client, name="Ordinary Emp", email="ordinary@test.com"
    )
    headers_support, _ = create_support_staff_user(
        db_session, client, name="Senior Support", email="senior_support@test.com"
    )
    proj_id = create_sample_project(db_session, "Legacy Project")

    # Insert legacy task directly into database with owner_id = None
    legacy_task = TaskModel(
        title="Legacy Unowned Task",
        description="Created prior to ownership migration",
        completed=False,
        project_id=proj_id,
        owner_id=None,
    )
    db_session.add(legacy_task)
    db_session.commit()
    db_session.refresh(legacy_task)
    legacy_id = legacy_task.id

    # Employee cannot retrieve legacy task -> 403 Forbidden
    emp_get = client.get(f"/tasks/{legacy_id}", headers=headers_emp)
    assert emp_get.status_code == 403

    # Employee cannot update legacy task -> 403 Forbidden
    emp_put = client.put(
        f"/tasks/{legacy_id}",
        json={"title": "Attempt Update", "description": "", "completed": True},
        headers=headers_emp,
    )
    assert emp_put.status_code == 403

    # Employee cannot delete legacy task -> 403 Forbidden
    emp_del = client.delete(f"/tasks/{legacy_id}", headers=headers_emp)
    assert emp_del.status_code == 403

    # Employee task listing does not include legacy task
    emp_list = client.get("/tasks", headers=headers_emp)
    assert emp_list.status_code == 200
    assert legacy_id not in [t["id"] for t in emp_list.json()]

    # Support staff CAN list legacy task
    sup_list = client.get("/tasks", headers=headers_support)
    assert sup_list.status_code == 200
    assert legacy_id in [t["id"] for t in sup_list.json()]

    # Support staff CAN retrieve legacy task
    sup_get = client.get(f"/tasks/{legacy_id}", headers=headers_support)
    assert sup_get.status_code == 200
    assert sup_get.json()["id"] == legacy_id
    assert sup_get.json()["owner_id"] is None

    # Support staff CAN update legacy task
    sup_put = client.put(
        f"/tasks/{legacy_id}",
        json={"title": "Adopted by Support", "description": "Resolved", "completed": True},
        headers=headers_support,
    )
    assert sup_put.status_code == 200
    assert sup_put.json()["title"] == "Adopted by Support"

    # Support staff CAN delete legacy task
    sup_del = client.delete(f"/tasks/{legacy_id}", headers=headers_support)
    assert sup_del.status_code == 204


# ==========================================
# G. Missing Task
# ==========================================

def test_authenticated_missing_task_returns_404_problem_details(client):
    """Verify authenticated request for missing task returns HTTP 404 Problem Details."""
    headers, _ = register_and_login_user(
        client, name="Finder Emp", email="finder@test.com"
    )
    res = client.get("/tasks/999999", headers=headers)
    assert res.status_code == 404
    assert "application/problem+json" in res.headers.get("content-type", "")
    data = res.json()
    assert data["type"] == "about:blank"
    assert data["status"] == 404
    assert data["title"] == "Not Found"


# ==========================================
# H. Ownership Assignment Integrity
# ==========================================

def test_task_ownership_assignment_integrity(client, db_session):
    """Verify newly created task is assigned to authenticated user and client-provided owner_id is ignored."""
    headers_a, id_a = register_and_login_user(
        client, name="Creator Emp", email="creator@test.com"
    )
    proj_id = create_sample_project(db_session, "Integrity Project")

    # Send payload attempting to forge owner_id to another user ID (e.g. 88888)
    forged_payload = {
        "title": "Legitimate Title",
        "description": "Legitimate Description",
        "completed": False,
        "project_id": proj_id,
        "owner_id": 88888,
    }
    res = client.post("/tasks", json=forged_payload, headers=headers_a)
    assert res.status_code == 201
    task_data = res.json()
    task_id = task_data["id"]

    # Server MUST assign owner_id = authenticated user ID
    assert task_data["owner_id"] == id_a

    # Verify directly in database
    db_task = db_session.get(TaskModel, task_id)
    assert db_task.owner_id == id_a
    assert db_task.owner_id != 88888
