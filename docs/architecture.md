# System Architecture Documentation

**Project**: Employee Support Ticket Management System  
**Version**: 1.0.1  
**Last Updated**: 2026-11-27  

---

## 1. System Overview

The **Employee Support Ticket Management System** is a production-ready, full-stack enterprise web application designed for internal workplace support operations. It allows employees to submit support tickets, track resolutions, adjust priorities during triage, collaborate via threaded comments, and monitor Service Level Agreement (SLA) deadlines in real time.

The system is architected as two decoupled, independently deployable services:
1. **Backend (`fs-api`)**: A high-performance RESTful API service built with **Python 3.14+**, **FastAPI**, **SQLAlchemy 2.x**, **SQLite**, and **Alembic**.
2. **Frontend (`ticket-frontend`)**: A modern, accessible Single Page Application (SPA) built with **React 19**, **TypeScript 6**, and **Vite 8**.

---

## 2. High-Level Architecture Flow Diagram

```mermaid
flowchart TD
    subgraph ClientBrowser ["Client Browser (http://localhost:5173)"]
        UI["React 19 Presentation Layer\n(Pages & UI Components)"]
        State["Client State & Filtering\n(Active, Overdue, Category)"]
        Services["Frontend Service Layer\n(ticketService, userService, commentService)"]
        HTTPClient["API Client (src/services/api.ts)\nFetch + RFC 7807 Error Parser"]
        
        UI --> State
        UI --> Services
        Services --> HTTPClient
    end

    subgraph BackendGateway ["FastAPI Backend (http://localhost:8000)"]
        CORS["CORS Middleware & Security Headers"]
        Routers["REST API Routers\n(/tickets, /users, /comments, /auth, /tasks)"]
        AuthDep["Auth & RBAC Dependencies\n(JWT Bearer, Argon2, get_current_user)"]
        SLAEngine["SLA Calculation Utilities\n(High: 4h, Med: 24h, Low: 72h UTC)"]
        Pydantic["Pydantic v2 Schemas & Validation"]
        ErrorHandler["RFC 7807 Problem Details Handler\n(application/problem+json)"]
        
        HTTPClient <-->|REST API / JSON| CORS
        CORS --> Routers
        Routers --> AuthDep
        Routers --> SLAEngine
        Routers --> Pydantic
        Routers -.-> ErrorHandler
    end

    subgraph DatabaseLayer ["Database & Persistence Layer"]
        ORM["SQLAlchemy 2.x Declarative Models\n(Ticket, User, Comment, TaskModel, Project)"]
        DynamicProps["Dynamic Evaluation\n(@property Ticket.is_overdue)"]
        Alembic["Alembic Migration Engine\n(Batch Alter Table & Backfills)"]
        SQLiteDB[("SQLite 3 Database (tasks.db)\nPRAGMA foreign_keys = ON")]
        
        Routers --> ORM
        ORM --> DynamicProps
        ORM <--> SQLiteDB
        Alembic -.->|Versioned Migrations| SQLiteDB
    end
```

---

## 3. Frontend Architecture (`ticket-frontend`)

### 3.1 Technical Stack
- **Framework**: React 19.3.1 (functional components, React hooks).
- **Language**: TypeScript 6.0.3 strictly configured (`noImplicitAny`, strict null checks).
- **Bundler & Tooling**: Vite 8.3.6, ESLint 10.
- **Routing**: Lightweight HTML5 History API navigation (`?ticketId=:id`).

### 3.2 Component Layering
```text
src/
├── components/
│   ├── tickets/         # Ticket cards, list view, summary metrics, filters, modal forms, status controls
│   ├── comments/        # Chronological threaded comments and comment input forms
│   ├── common/          # Reusable UI primitives (Badge, Button, Modal, Alert, Spinner, Input)
│   └── layout/          # Page layout chrome (Header, PageContainer)
├── pages/               # Top-level views (TicketListPage, TicketDetailPage)
├── services/            # Centralized API service layer (ticketService, userService, commentService, api)
├── types/               # Strict TypeScript interface definitions (zero any)
└── config/              # Centralized environment configuration (VITE_API_BASE_URL)
```

### 3.3 Design & Accessibility
- **WCAG 2.1 AA Compliance**: High-contrast ratios ($\ge 4.5:1$), keyboard-trapped modal dialogs, and clear ARIA alerts.
- **Zero Mock API Layer**: Connects directly to verified backend REST endpoints.
- **Reactive SLA Display**: Automatically formats UTC ISO timestamps into the viewer's local browser timezone and presents high-contrast semantic badges (`WITHIN SLA`, `OVERDUE`, `SLA MET`).

---

## 4. Backend Architecture (`fs-api`)

### 4.1 Technical Stack
- **Framework**: FastAPI 0.165.0 running on Uvicorn ASGI server.
- **Language**: Python 3.14+ managed via `uv`.
- **ORM & Database**: SQLAlchemy 2.x declarative mappings over SQLite 3.
- **Data Validation**: Pydantic v2 schemas for all inputs and outputs.
- **Migrations**: Alembic 1.20.1 for version-controlled schema evolution.

### 4.2 Application Architecture
- **`main.py`**: Initializes the FastAPI application, registers global exception handlers for RFC 7807 Problem Details, applies CORS middleware, and mounts routers.
- **`database.py`**: Configures SQLite engine and activates foreign key constraints (`PRAGMA foreign_keys = ON`) on every connection.
- **`models.py`**: Declarative models defining relational tables:
  - `User`: Roles (`employee`, `support_staff`), unique email constraint, Argon2 hashed password.
  - `Ticket`: Priority (`low`, `medium`, `high`), status (`open`, `in_progress`, `resolved`, `closed`), user foreign key, `sla_deadline`, and `@property is_overdue`.
  - `Comment`: Contextual progress messages attached to tickets with cascading delete.
  - `TaskModel` & `Project`: Legacy task management models with user ownership.
- **`routers/`**: Decoupled route controllers for tickets, users, comments, auth, and tasks.
- **`security/`**: JWT token generation/validation, password hashing utilities, and authentication dependency injections.
- **`utils.py`**: Pure date and calculation helpers.

---

## 5. Database & Persistence Architecture

- **Engine**: SQLite 3 with enforced foreign keys.
- **Production Database**: Located at `fs-api/tasks.db`.
- **Migration Governance**:
  - Changes are recorded as timestamped/hashed Python scripts in `fs-api/alembic/versions/`.
  - SQLite compatibility is maintained using Alembic's `batch_alter_table` context.
  - Historical data is backfilled atomically during migrations via SQLite `CASE` statements.
  - Rollback capability is strictly preserved in `downgrade()`.

---

## 6. Authentication, Authorization & Security

1. **Password Security**: Passwords are saved as one-way cryptographic hashes generated by Argon2 (`pwdlib[argon2]`).
2. **Session Verification**: Stateless JWT Bearer tokens signed with a 256-bit secret key, passed in the HTTP `Authorization: Bearer <token>` header.
3. **Role-Based Access Control (RBAC)**:
   - `employee`: Restrained tenant access. Can only retrieve and manipulate their own tickets and tasks.
   - `support_staff`: Administrative role. Authorized to inspect, triage, update, and resolve tickets across all users.
4. **Security Hardening**:
   - HTTP security headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Strict-Transport-Security`.
   - Production secret validation: Enforces minimum entropy for JWT signing secrets.

---

## 7. SLA Tracking Engine

The Service Level Agreement engine enforces predictable operational response standards:

| Priority | SLA Duration | Calculation Formula |
| :--- | :---: | :--- |
| **High** | 4 hours | `created_at + 4 calendar hours` |
| **Medium** | 24 hours | `created_at + 24 calendar hours` |
| **Low** | 72 hours | `created_at + 72 calendar hours` |

### Key Architectural Behaviors
- **UTC Standardization**: All deadlines and comparisons are computed in continuous calendar UTC hours (including weekends and holidays).
- **Dynamic Overdue Evaluation**: Overdue state is **never** saved as a mutable boolean column in SQLite. It is dynamically computed at read time:
  $$\text{is\_overdue} = (\text{now}_{\text{UTC}} \ge \text{sla\_deadline}) \land (\text{status} \in \{\text{'open'}, \text{'in\_progress'}\})$$
- **Terminal State Immunity**: When a ticket transitions to `resolved` or `closed`, `is_overdue` immediately evaluates to `False`, rendering the neutral `SLA MET` badge.
- **Priority Escalation/De-escalation**: When an active ticket's priority is modified via `PATCH`, `sla_deadline` is recalculated anchored to the original `created_at` timestamp.

---

## 8. API Communication & Error Handling

All RESTful endpoints strictly follow RFC 7807 Problem Details (`application/problem+json`) for error responses:
```json
{
  "type": "https://example.com/errors/not-found",
  "title": "Ticket Not Found",
  "status": 404,
  "detail": "Ticket with ID 42 was not found in the system.",
  "instance": "/api/v1/tickets/42"
}
```
Client responses are parsed by `src/services/api.ts`, which extracts `problemDetails` and surfaces human-readable error messages through accessible `<Alert>` banners.

---

## 9. Testing & Quality Verification Architecture

The application enforces a multi-tier testing pyramid:

1. **Backend Integration Testing**:
   - Built on `pytest` and `httpx` (FastAPI `TestClient`).
   - Ephemeral database isolation: `conftest.py` spins up temporary SQLite instances for test suites.
   - Production database safety: `guard_production_database` ensures `tasks.db` hash and size remain 100% unaltered.
   - 103 test cases verifying auth, RBAC, comment cascades, security headers, and SLA calculations.
2. **Frontend Quality Verification**:
   - ESLint 10 enforcing strict React Hooks, Refresh, and TypeScript rules (0 errors gate).
   - TypeScript strict compiler check (`tsc -b`).
   - Vite production bundle optimization (`vite build`).
3. **End-to-End Browser Testing**:
   - Playwright test specification (`tests/e2e/sla.spec.ts`) validating user creation, deadline presentation, priority changes, and dashboard summary updates.
