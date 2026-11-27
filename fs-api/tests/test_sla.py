from datetime import datetime, timedelta, timezone
import pytest
from models import TicketPriority, TicketStatus
from utils import calculate_sla_deadline, is_ticket_overdue


# ==========================================
# Helpers
# ==========================================

def create_sample_user(
    client,
    name="SLA Creator",
    email="sla_creator@example.com",
    role="employee",
    password="Password123!",
):
    """Register and log in a test user, returning (user_id, auth_headers)."""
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
# T010: SLA Unit Tests (Duration & Overdue Evaluation)
# ==========================================

def test_sla_deadline_calculation_high_priority():
    """High priority SLA deadline is calculated exactly 4 calendar hours from creation."""
    base_time = datetime(2026, 11, 27, 10, 0, 0, tzinfo=timezone.utc)
    deadline = calculate_sla_deadline(base_time, "high")
    expected = datetime(2026, 11, 27, 14, 0, 0, tzinfo=timezone.utc)
    assert deadline == expected
    assert deadline - base_time == timedelta(hours=4)


def test_sla_deadline_calculation_medium_priority():
    """Medium priority SLA deadline is calculated exactly 24 calendar hours from creation."""
    base_time = datetime(2026, 11, 27, 10, 0, 0, tzinfo=timezone.utc)
    deadline = calculate_sla_deadline(base_time, "medium")
    expected = datetime(2026, 11, 28, 10, 0, 0, tzinfo=timezone.utc)
    assert deadline == expected
    assert deadline - base_time == timedelta(hours=24)


def test_sla_deadline_calculation_low_priority():
    """Low priority SLA deadline is calculated exactly 72 calendar hours from creation."""
    base_time = datetime(2026, 11, 27, 10, 0, 0, tzinfo=timezone.utc)
    deadline = calculate_sla_deadline(base_time, "low")
    expected = datetime(2026, 11, 30, 10, 0, 0, tzinfo=timezone.utc)
    assert deadline == expected
    assert deadline - base_time == timedelta(hours=72)


def test_sla_deadline_continuous_calendar_hours_over_weekend():
    """SLA calculations use continuous calendar hours including weekends."""
    friday_1800 = datetime(2026, 11, 27, 18, 0, 0, tzinfo=timezone.utc)
    # High priority (+4h) expires on Friday at 22:00 UTC
    high_deadline = calculate_sla_deadline(friday_1800, "high")
    assert high_deadline == datetime(2026, 11, 27, 22, 0, 0, tzinfo=timezone.utc)

    # Medium priority (+24h) expires on Saturday at 18:00 UTC
    med_deadline = calculate_sla_deadline(friday_1800, "medium")
    assert med_deadline == datetime(2026, 11, 28, 18, 0, 0, tzinfo=timezone.utc)

    # Low priority (+72h) expires on Monday at 18:00 UTC
    low_deadline = calculate_sla_deadline(friday_1800, "low")
    assert low_deadline == datetime(2026, 11, 30, 18, 0, 0, tzinfo=timezone.utc)


def test_is_ticket_overdue_dynamic_evaluation():
    """Verify dynamic overdue evaluation across active and terminal ticket states."""
    now = datetime(2026, 11, 27, 15, 0, 0, tzinfo=timezone.utc)
    past_deadline = datetime(2026, 11, 27, 14, 0, 0, tzinfo=timezone.utc)
    future_deadline = datetime(2026, 11, 27, 18, 0, 0, tzinfo=timezone.utc)

    # Active states past deadline -> overdue
    assert is_ticket_overdue(past_deadline, "open", current_time=now) is True
    assert is_ticket_overdue(past_deadline, "in_progress", current_time=now) is True

    # Active states before deadline -> not overdue
    assert is_ticket_overdue(future_deadline, "open", current_time=now) is False
    assert is_ticket_overdue(future_deadline, "in_progress", current_time=now) is False

    # Terminal states past deadline -> never actively overdue
    assert is_ticket_overdue(past_deadline, "resolved", current_time=now) is False
    assert is_ticket_overdue(past_deadline, "closed", current_time=now) is False


# ==========================================
# T011: API Integration Tests (Ticket Creation SLA)
# ==========================================

def test_create_ticket_with_high_priority_sla(client):
    """POST /api/v1/tickets with High priority assigns a 4-hour SLA deadline in UTC."""
    user_id, headers = create_sample_user(client, email="sla_high_test@example.com")

    payload = {
        "title": "Critical Server Outage",
        "description": "Production database is unreachable",
        "category": "Infrastructure",
        "priority": "high",
        "user_id": user_id,
    }
    response = client.post("/api/v1/tickets", json=payload, headers=headers)
    assert response.status_code == 201

    data = response.json()
    assert "sla_deadline" in data
    assert "is_overdue" in data
    assert data["is_overdue"] is False

    created_at = datetime.fromisoformat(data["created_at"].replace("Z", "+00:00"))
    deadline = datetime.fromisoformat(data["sla_deadline"].replace("Z", "+00:00"))
    assert abs((deadline - created_at) - timedelta(hours=4)) < timedelta(seconds=2)


def test_create_ticket_with_medium_priority_sla(client):
    """POST /api/v1/tickets with Medium priority assigns a 24-hour SLA deadline in UTC."""
    user_id, headers = create_sample_user(client, email="sla_med_test@example.com")

    payload = {
        "title": "Email Synchronization Delay",
        "description": "Outlook emails are syncing with a 15-minute lag",
        "category": "Email",
        "priority": "medium",
        "user_id": user_id,
    }
    response = client.post("/api/v1/tickets", json=payload, headers=headers)
    assert response.status_code == 201

    data = response.json()
    assert "sla_deadline" in data
    assert data["is_overdue"] is False

    created_at = datetime.fromisoformat(data["created_at"].replace("Z", "+00:00"))
    deadline = datetime.fromisoformat(data["sla_deadline"].replace("Z", "+00:00"))
    assert abs((deadline - created_at) - timedelta(hours=24)) < timedelta(seconds=2)


def test_create_ticket_default_low_priority_sla(client):
    """POST /api/v1/tickets without priority defaults to low priority with 72-hour SLA deadline."""
    user_id, headers = create_sample_user(client, email="sla_low_test@example.com")

    payload = {
        "title": "Software Installation Request",
        "description": "Please install VS Code on new laptop",
        "category": "Hardware/Software",
        "user_id": user_id,
    }
    response = client.post("/api/v1/tickets", json=payload, headers=headers)
    assert response.status_code == 201

    data = response.json()
    assert data["priority"] == "low"
    assert "sla_deadline" in data
    assert data["is_overdue"] is False

    created_at = datetime.fromisoformat(data["created_at"].replace("Z", "+00:00"))
    deadline = datetime.fromisoformat(data["sla_deadline"].replace("Z", "+00:00"))
    assert abs((deadline - created_at) - timedelta(hours=72)) < timedelta(seconds=2)


def test_ticket_retrieval_includes_sla_fields(client):
    """GET /api/v1/tickets/{id} returns SLA deadline and dynamic overdue state."""
    user_id, headers = create_sample_user(client, email="sla_get_test@example.com")

    create_res = client.post(
        "/api/v1/tickets",
        json={
            "title": "VPN disconnects frequently",
            "category": "Network",
            "priority": "high",
            "user_id": user_id,
        },
        headers=headers,
    )
    ticket_id = create_res.json()["id"]

    get_res = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers)
    assert get_res.status_code == 200

    ticket_data = get_res.json()
    assert ticket_data["id"] == ticket_id
    assert "sla_deadline" in ticket_data
    assert "is_overdue" in ticket_data
    assert ticket_data["is_overdue"] is False


# ==========================================
# T015: User Story 2 API Tests (Priority Patch Recalculation)
# ==========================================

def test_patch_ticket_priority_recalculates_sla_deadline(client):
    """PATCH /api/v1/tickets/{id} with new priority recalculates deadline anchored to original created_at."""
    user_id, headers = create_sample_user(client, email="sla_patch_recalc@example.com")

    # 1. Create with Low priority (72h SLA)
    create_res = client.post(
        "/api/v1/tickets",
        json={
            "title": "Printer toner replacement",
            "category": "Hardware",
            "priority": "low",
            "user_id": user_id,
        },
        headers=headers,
    )
    assert create_res.status_code == 201
    created_data = create_res.json()
    ticket_id = created_data["id"]
    orig_created_at = datetime.fromisoformat(created_data["created_at"].replace("Z", "+00:00"))
    low_deadline = datetime.fromisoformat(created_data["sla_deadline"].replace("Z", "+00:00"))
    assert abs((low_deadline - orig_created_at) - timedelta(hours=72)) < timedelta(seconds=2)

    # 2. Patch priority to High (4h SLA)
    patch_res = client.patch(
        f"/api/v1/tickets/{ticket_id}",
        json={"priority": "high"},
        headers=headers,
    )
    assert patch_res.status_code == 200
    patched_data = patch_res.json()
    assert patched_data["priority"] == "high"
    high_deadline = datetime.fromisoformat(patched_data["sla_deadline"].replace("Z", "+00:00"))

    # Deadline must be recalculated from original created_at, NOT from patched timestamp
    assert abs((high_deadline - orig_created_at) - timedelta(hours=4)) < timedelta(seconds=2)

    # 3. Patch priority to Medium (24h SLA)
    patch_res2 = client.patch(
        f"/api/v1/tickets/{ticket_id}",
        json={"priority": "medium"},
        headers=headers,
    )
    assert patch_res2.status_code == 200
    patched_data2 = patch_res2.json()
    assert patched_data2["priority"] == "medium"
    med_deadline = datetime.fromisoformat(patched_data2["sla_deadline"].replace("Z", "+00:00"))
    assert abs((med_deadline - orig_created_at) - timedelta(hours=24)) < timedelta(seconds=2)


def test_patch_priority_triggers_overdue_if_elapsed_exceeds_new_sla(client, db_session):
    """Escalating priority on a ticket that has been open longer than new SLA immediately marks it overdue."""
    from models import Ticket
    user_id, headers = create_sample_user(client, email="sla_patch_overdue@example.com")

    # Create with Low priority
    create_res = client.post(
        "/api/v1/tickets",
        json={
            "title": "Slow workstation",
            "category": "Hardware",
            "priority": "low",
            "user_id": user_id,
        },
        headers=headers,
    )
    ticket_id = create_res.json()["id"]

    # Artificially age the ticket to 10 hours ago in test database
    past_time = datetime.now(timezone.utc) - timedelta(hours=10)
    db_ticket = db_session.get(Ticket, ticket_id)
    db_ticket.created_at = past_time
    db_ticket.sla_deadline = past_time + timedelta(hours=72)
    db_session.commit()

    # Verify initially still within Low SLA (10h elapsed < 72h)
    get_res = client.get(f"/api/v1/tickets/{ticket_id}", headers=headers)
    assert get_res.json()["is_overdue"] is False

    # Escalate priority to High (4h SLA). Because 10h > 4h, it must immediately be overdue!
    patch_res = client.patch(
        f"/api/v1/tickets/{ticket_id}",
        json={"priority": "high"},
        headers=headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["priority"] == "high"
    assert patch_res.json()["is_overdue"] is True


# ==========================================
# T018: User Story 3 API Tests (Dashboard SLA Counts)
# ==========================================

def test_dashboard_active_sla_counts(client, db_session):
    """Verify listing and counting active within-SLA vs active overdue tickets."""
    from models import Ticket
    user_id, headers = create_sample_user(client, email="sla_dashboard_counts@example.com")

    # Create 2 tickets within SLA
    t1 = client.post("/api/v1/tickets", json={"title": "T1", "category": "IT", "priority": "high", "user_id": user_id}, headers=headers).json()
    t2 = client.post("/api/v1/tickets", json={"title": "T2", "category": "IT", "priority": "low", "user_id": user_id}, headers=headers).json()

    # Create 1 ticket that is overdue
    t3 = client.post("/api/v1/tickets", json={"title": "T3", "category": "IT", "priority": "high", "user_id": user_id}, headers=headers).json()
    past_deadline = datetime.now(timezone.utc) - timedelta(hours=2)
    db_ticket3 = db_session.get(Ticket, t3["id"])
    db_ticket3.sla_deadline = past_deadline
    db_session.commit()

    # Create 1 resolved ticket whose deadline has passed
    t4 = client.post("/api/v1/tickets", json={"title": "T4", "category": "IT", "priority": "high", "user_id": user_id}, headers=headers).json()
    client.patch(f"/api/v1/tickets/{t4['id']}", json={"status": "resolved"}, headers=headers)
    db_ticket4 = db_session.get(Ticket, t4["id"])
    db_ticket4.sla_deadline = past_deadline
    db_session.commit()

    # Fetch all tickets
    list_res = client.get("/api/v1/tickets?limit=100", headers=headers)
    items = list_res.json()["items"]

    active = [t for t in items if t["status"] in ("open", "in_progress")]
    within_sla = [t for t in active if not t["is_overdue"]]
    overdue = [t for t in active if t["is_overdue"]]

    assert len(within_sla) == 2
    assert len(overdue) == 1
    # Resolved ticket must NOT be counted in active overdue
    resolved_ticket = next(t for t in items if t["id"] == t4["id"])
    assert resolved_ticket["is_overdue"] is False


# ==========================================
# T022 & T023: User Story 4 API Tests (Lifecycle & Reopen)
# ==========================================

def test_resolved_and_closed_tickets_never_actively_overdue(client, db_session):
    """Resolved and closed tickets never evaluate to is_overdue=True even when past deadline."""
    from models import Ticket
    user_id, headers = create_sample_user(client, email="sla_lifecycle@example.com")

    create_res = client.post(
        "/api/v1/tickets",
        json={"title": "Account unlock", "category": "Access", "priority": "high", "user_id": user_id},
        headers=headers,
    )
    ticket_id = create_res.json()["id"]

    # Set deadline in the past
    past_time = datetime.now(timezone.utc) - timedelta(hours=5)
    db_ticket = db_session.get(Ticket, ticket_id)
    db_ticket.sla_deadline = past_time
    db_session.commit()

    # When open -> overdue
    assert client.get(f"/api/v1/tickets/{ticket_id}", headers=headers).json()["is_overdue"] is True

    # Transition to resolved -> NOT overdue
    res_patch = client.patch(f"/api/v1/tickets/{ticket_id}", json={"status": "resolved"}, headers=headers)
    assert res_patch.status_code == 200
    assert res_patch.json()["status"] == "resolved"
    assert res_patch.json()["is_overdue"] is False

    # Transition to closed -> NOT overdue
    closed_patch = client.patch(f"/api/v1/tickets/{ticket_id}", json={"status": "closed"}, headers=headers)
    assert closed_patch.status_code == 200
    assert closed_patch.json()["status"] == "closed"
    assert closed_patch.json()["is_overdue"] is False


def test_reopen_ticket_reevaluates_overdue_state(client, db_session):
    """Reopening a resolved or closed ticket immediately re-evaluates its overdue state against original SLA deadline."""
    from models import Ticket
    user_id, headers = create_sample_user(client, email="sla_reopen@example.com")

    create_res = client.post(
        "/api/v1/tickets",
        json={"title": "Shared folder permission", "category": "Access", "priority": "high", "user_id": user_id},
        headers=headers,
    )
    ticket_id = create_res.json()["id"]

    # Set deadline in the past and status resolved
    past_time = datetime.now(timezone.utc) - timedelta(hours=6)
    client.patch(f"/api/v1/tickets/{ticket_id}", json={"status": "resolved"}, headers=headers)
    db_ticket = db_session.get(Ticket, ticket_id)
    db_ticket.sla_deadline = past_time
    db_session.commit()

    # While resolved, is_overdue is False
    assert client.get(f"/api/v1/tickets/{ticket_id}", headers=headers).json()["is_overdue"] is False

    # Reopen to in_progress -> is_overdue immediately returns True
    reopen_res = client.patch(f"/api/v1/tickets/{ticket_id}", json={"status": "in_progress"}, headers=headers)
    assert reopen_res.status_code == 200
    assert reopen_res.json()["status"] == "in_progress"
    assert reopen_res.json()["is_overdue"] is True
