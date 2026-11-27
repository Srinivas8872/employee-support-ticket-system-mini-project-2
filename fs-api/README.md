# FS API – Ticket Management & Task API

A production-grade, persistent RESTful Ticket Management and Task Tracking API built with **FastAPI**, **SQLAlchemy 2.0**, **SQLite**, and **Alembic**.

---

## 1. Project Overview

The **FS API** extends an existing Task API with a persistent, relational **Ticket Management System**. It enables employees and support staff to create, track, categorize, prioritize, update, and resolve service tickets, and attach threaded progress comments to any ticket.

Key capabilities include:
- **User Management**: Role-based profiles (`employee`, `support_staff`) with unique email enforcement.
- **Ticket Tracking**: Category, priority (`low`, `medium`, `high`), status (`open`, `in_progress`, `resolved`, `closed`), and partial update support via PATCH.
- **SLA Tracking**: Automated Service Level Agreement calculation in UTC (High: 4h, Medium: 24h, Low: 72h continuous calendar hours). Real-time overdue evaluation (`is_overdue`) anchored to original `created_at` timestamp, with dynamic recalculation upon priority changes and neutral resolution behavior.
- **Threaded Comments**: Contextual progress messages linked to tickets with cascade deletion.
- **Search & Pagination**: Offset-limit pagination with status and priority filtering.
- **RFC 7807 Error Handling**: Consistent Problem Details JSON responses for all client errors (404, 409, 422) and unexpected internal server errors (500).

---

## 2. Technology Stack

- **Framework**: [FastAPI](https://fastapi.tiangolo.com/) `0.165.0`
- **ASGI Server**: [Uvicorn](https://www.uvicorn.org/) `0.54.0`
- **ORM**: [SQLAlchemy](https://www.sqlalchemy.org/) `2.1.9`
- **Database**: SQLite 3 with enforced foreign keys (`PRAGMA foreign_keys = ON`)
- **Database Migrations**: [Alembic](https://alembic.sqlalchemy.org/) `1.20.1`
- **Data Validation & Settings**: [Pydantic v2](https://docs.pydantic.dev/) and `email-validator`
- **Package & Runtime Manager**: [uv](https://astral.sh/uv)
- **Testing**: [pytest](https://docs.pytest.org/) `9.2.0` and [httpx](https://www.python-httpx.org/) `0.28.1`

---

## 3. Project Structure

```text
fs-api/
├── alembic.ini              # Alembic migration configuration
├── alembic/                 # Alembic environment and migration versions
│   ├── env.py               # Runtime migration runner with isolated DB support
│   └── versions/            # Versioned migration scripts
│       ├── 431fb33c0fb9_create_projects_and_tasks_tables.py
│       ├── 1445eadef754_add_due_date_to_tasks.py
│       └── 638570b1b271_add_users_tickets_and_comments_tables.py
├── config.py                # Application configuration singleton
├── database.py              # SQLite engine, session factory, and FK pragma listener
├── export_openapi.py        # Utility to generate openapi.json
├── main.py                  # FastAPI application entrypoint and exception handlers
├── models.py                # SQLAlchemy 2.0 ORM models and enums
├── openapi.json             # Exported OpenAPI 3.1 specification
├── pyproject.toml           # Project metadata, dependencies, and pytest configuration
├── routers/                 # API route modules
│   ├── __init__.py
│   ├── tickets.py           # Ticket CRUD, pagination, filtering, and comment routes
│   └── users.py             # User management routes
├── schemas.py               # Pydantic v2 request/response schemas and validators
├── seed_data.py             # Idempotent synthetic data seeder for test databases
├── tasks.db                 # Production SQLite database file
├── tests/                   # Pytest automated integration test suite
│   ├── __init__.py
│   ├── conftest.py          # Isolated test DB fixture, safety guard, and TestClient
│   ├── test_api_regression.py # Regression tests for root, tasks, and 500 handler
│   ├── test_comments.py     # Comments API integration tests
│   ├── test_tickets.py      # Tickets API integration tests
│   └── test_users.py        # Users API integration tests
└── utils.py                 # Shared helper functions
```

---

## 4. Installation and Setup

### Prerequisites
- Python `>= 3.14`
- [uv](https://docs.astral.sh/uv/) package manager

### 1. Clone & Sync Dependencies
Dependencies are locked in `uv.lock`. Install dependencies into the virtual environment:
```bash
uv sync
```

### 2. Run the Development Server
Start the API server on `127.0.0.1:8000`:
```bash
uv run python main.py
```
Or with automatic reload:
```bash
uv run uvicorn main:app --reload
```

---

## 5. Database and Migrations

The production database is located at `tasks.db`. SQLite foreign key constraints are strictly activated on every database connection via an engine listener.

> [!IMPORTANT]
> **Production vs. Test Databases**:
> - `tasks.db`: Production database containing operational data. Never run test scripts against this database.
> - Automated integration tests automatically create a temporary, isolated SQLite database, apply all migrations, and destroy the database upon completion.

### Check Current Migration Status
```bash
uv run alembic current
```
*Current production head revision: `638570b1b271`*

### View Migration History
```bash
uv run alembic history
```

### Apply Migrations
To upgrade the database to the latest revision:
```bash
uv run alembic upgrade head
```

### Generate a New Migration
When making future changes to `models.py`:
```bash
uv run alembic revision --autogenerate -m "describe changes"
```

---

## 6. API Endpoints

### User Management (`/api/v1/users`)
| Method | Endpoint | Description | Status Code |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/users` | Create a new user (`employee` or `support_staff`) | 201 Created |
| `GET` | `/api/v1/users` | List all users | 200 OK |
| `GET` | `/api/v1/users/{user_id}` | Retrieve user by ID | 200 OK |

### Ticket Management (`/api/v1/tickets`)
| Method | Endpoint | Description | Status Code |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/tickets` | Create a new ticket (defaults to `status=open`, `priority=low`, computes `sla_deadline`) | 201 Created |
| `GET` | `/api/v1/tickets` | List tickets with optional status, priority, skip, and limit filters | 200 OK |
| `GET` | `/api/v1/tickets/{ticket_id}` | Retrieve ticket by ID with `sla_deadline` and `is_overdue` | 200 OK |
| `PATCH` | `/api/v1/tickets/{ticket_id}` | Partially update ticket; recalculates `sla_deadline` when priority changes | 200 OK |
| `DELETE` | `/api/v1/tickets/{ticket_id}` | Delete ticket and its associated comments | 204 No Content |

#### SLA Duration Rules & Fields
- **High**: 4 hours (`created_at + 4h`)
- **Medium**: 24 hours (`created_at + 24h`)
- **Low**: 72 hours (`created_at + 72h`)
- **Response Fields**:
  - `sla_deadline`: ISO 8601 UTC timestamp calculated from `created_at` and `priority`.
  - `is_overdue`: Boolean evaluated dynamically (`True` when `now >= sla_deadline` and status is `open` or `in_progress`). Resolved and closed tickets always return `False`.
| `GET` | `/api/v1/tickets` | List tickets with filtering (`status`, `priority`) and pagination (`skip`, `limit`) | 200 OK |
| `GET` | `/api/v1/tickets/{ticket_id}` | Retrieve ticket by ID | 200 OK |
| `PATCH` | `/api/v1/tickets/{ticket_id}` | Partially update ticket fields | 200 OK |
| `DELETE` | `/api/v1/tickets/{ticket_id}` | Delete ticket and its associated comments | 204 No Content |

### Ticket Comments (`/api/v1/tickets/{ticket_id}/comments`)
| Method | Endpoint | Description | Status Code |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/tickets/{ticket_id}/comments` | Add a comment to a ticket | 201 Created |
| `GET` | `/api/v1/tickets/{ticket_id}/comments` | List all comments for a ticket | 200 OK |

### Existing Task & Root Endpoints
| Method | Endpoint | Description | Status Code |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | Application welcome message | 200 OK |
| `GET` | `/tasks` | List all tasks (optional `completed` filter) | 200 OK |
| `GET` | `/tasks/{task_id}` | Retrieve a task by ID | 200 OK |
| `POST` | `/tasks` | Create a task | 201 Created |
| `PUT` | `/tasks/{task_id}` | Replace a task | 200 OK |
| `PATCH` | `/tasks/{task_id}` | Partially update a task | 200 OK |
| `DELETE` | `/tasks/{task_id}` | Delete a task | 204 No Content |

---

## 7. Request and Response Examples

### 1. Create a User
**Request**: `POST /api/v1/users`
```json
{
  "name": "Jane Doe",
  "email": "jane.doe@example.com",
  "role": "employee"
}
```
**Response** (`201 Created`):
```json
{
  "id": 1,
  "name": "Jane Doe",
  "email": "jane.doe@example.com",
  "role": "employee",
  "created_at": "2026-11-25T18:00:00Z"
}
```

### 2. Create a Ticket
**Request**: `POST /api/v1/tickets`
```json
{
  "title": "VPN connection drops repeatedly",
  "description": "Session terminates every 30 minutes while on remote gateway.",
  "category": "Network",
  "priority": "high",
  "user_id": 1
}
```
**Response** (`201 Created`):
```json
{
  "id": 1,
  "title": "VPN connection drops repeatedly",
  "description": "Session terminates every 30 minutes while on remote gateway.",
  "category": "Network",
  "priority": "high",
  "status": "open",
  "user_id": 1,
  "created_at": "2026-11-25T18:05:00Z",
  "updated_at": "2026-11-25T18:05:00Z"
}
```

### 3. Partially Update a Ticket (PATCH)
**Request**: `PATCH /api/v1/tickets/1`
```json
{
  "status": "in_progress",
  "priority": "medium"
}
```
**Response** (`200 OK`):
```json
{
  "id": 1,
  "title": "VPN connection drops repeatedly",
  "description": "Session terminates every 30 minutes while on remote gateway.",
  "category": "Network",
  "priority": "medium",
  "status": "in_progress",
  "user_id": 1,
  "created_at": "2026-11-25T18:05:00Z",
  "updated_at": "2026-11-25T18:10:00Z"
}
```

### 4. Add a Comment to a Ticket
**Request**: `POST /api/v1/tickets/1/comments`
```json
{
  "message": "Assigned to network engineering. Running gateway diagnostics.",
  "user_id": 2
}
```
**Response** (`201 Created`):
```json
{
  "id": 1,
  "message": "Assigned to network engineering. Running gateway diagnostics.",
  "ticket_id": 1,
  "user_id": 2,
  "created_at": "2026-11-25T18:12:00Z"
}
```

### 5. Filter and Paginate Tickets
**Request**: `GET /api/v1/tickets?status=in_progress&priority=medium&skip=0&limit=10`
**Response** (`200 OK`):
```json
{
  "items": [
    {
      "id": 1,
      "title": "VPN connection drops repeatedly",
      "description": "Session terminates every 30 minutes while on remote gateway.",
      "category": "Network",
      "priority": "medium",
      "status": "in_progress",
      "user_id": 1,
      "created_at": "2026-11-25T18:05:00Z",
      "updated_at": "2026-11-25T18:10:00Z"
    }
  ],
  "total": 1,
  "skip": 0,
  "limit": 10
}
```

---

## 8. Validation and Error Handling

All error responses strictly follow the **RFC 7807 Problem Details** standard with `application/problem+json` media type.

### Example Error Response
```json
{
  "type": "about:blank",
  "title": "Conflict",
  "status": 409,
  "detail": "A user with email 'jane.doe@example.com' already exists."
}
```

### Validation Rules
- **User Roles**: Must be either `employee` or `support_staff`.
- **Ticket Priorities**: Must be `low`, `medium`, or `high`.
- **Ticket Statuses**: Must be `open`, `in_progress`, `resolved`, or `closed`.
- **Whitespace Rejection**: Names, titles, categories, and comment messages cannot be empty or contain only whitespace.
- **PATCH Null-Handling**: Explicit `null` values for `title`, `category`, `priority`, or `status` are rejected with HTTP 422. `description` can be set to `null`.
- **Foreign Keys**: Referencing a nonexistent user or ticket returns HTTP 404.
- **Deletion Safety**: Deleting a user with active tickets or comments is blocked by SQLite foreign key restrictions (`IntegrityError` -> 409). Deleting a ticket automatically cascades to delete linked comments.

---

## 9. Testing

The project includes a comprehensive, isolated test suite.

### Run All Integration Tests
```bash
uv run pytest -v
```

> [!NOTE]
> Integration tests use `tests/conftest.py` to create a separate temporary SQLite database, apply Alembic migrations up to head, and execute all tests using FastAPI's `TestClient`. The production database `tasks.db` is protected by automated session-level SHA-256 hash assertions and is **never** touched during test execution.

---

## 10. Synthetic Seed Data

An idempotent seed data script is provided for development and testing against **explicit, isolated databases**.

> [!CAUTION]
> The seed script strictly refuses to execute against `tasks.db` or `tasks_backup.db`. It requires an explicit target path or URL.

### Safe Example: Seed an Isolated Database
1. Create a fresh development database and apply migrations:
```bash
uv run alembic upgrade head
```
2. Run the seed script against an isolated target file:
```bash
uv run python seed_data.py --target-db-path ./test_seed.db
```
Running the script multiple times is completely idempotent (no duplicates will be created).

---

## 11. OpenAPI Documentation

FastAPI provides interactive API explorers out of the box when the server is running:
- **Swagger UI**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **ReDoc**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

### Regenerate `openapi.json`
To export the latest OpenAPI 3.1 specification to `openapi.json`:
```bash
uv run python export_openapi.py
```

---

## 12. Future Improvements

Reasonable architectural enhancements for future iterations:
- **Authentication & Authorization**: JWT Bearer token authentication (OAuth2) with Role-Based Access Control (RBAC) ensuring employees can only view/edit their own tickets while support staff can triage all tickets.
- **Full-Text Search**: SQLite FTS5 extension integration for search across ticket titles and descriptions.
- **Audit Logging**: Historical change log tracking ticket status transitions and update timestamps.
- **Asynchronous Database Driver**: Transition to `aiosqlite` with SQLAlchemy async sessions for high-concurrency throughput.
