# AGENTS.md - Employee Support Ticket Management System

Enterprise full-stack support ticket portal with real-time SLA tracking and RBAC.

## 1. Architecture Map & Technologies
- `fs-api/`: Backend REST API (Python >=3.14, FastAPI 0.165, SQLAlchemy 2.x, Pydantic v2, Alembic, uv).
- `ticket-frontend/`: Frontend SPA (React 19, TypeScript 6, Vite 8, ESLint 10).
- `specs/001-sla-tracking/`: Spec Kit artifacts (`spec.md`, `plan.md`, `tasks.md`).
- `docs/architecture.md`: Comprehensive system architecture and data flows.

## 2. Database & API Structure
- **Database**: SQLite `fs-api/tasks.db` (`PRAGMA foreign_keys = ON` in `fs-api/database.py`).
- **Migrations**: Alembic versioned batch migrations in `fs-api/alembic/versions/`.
- **API Endpoints**: `/api/v1/tickets`, `/api/v1/users`, `/api/v1/comments`, `/api/v1/auth`, `/api/v1/tasks`.
- **Errors**: RFC 7807 Problem Details (`application/problem+json`).

## 3. Authentication & Authorization Locations
- **Password Hashing**: Argon2 via `pwdlib[argon2]` in `fs-api/security/auth.py`.
- **Session Tokens**: Stateless JWT Bearer tokens created in `fs-api/security/auth.py`.
- **Auth Routes**: `POST /api/v1/auth/login`, `POST /api/v1/auth/register` in `fs-api/routers/auth.py`.
- **RBAC**: `get_current_user`, `require_role` in `fs-api/security/auth.py` (`employee` vs `support_staff`).

## 4. Exact Execution Commands
- **Backend Dev Server**: `cd fs-api && uv run uvicorn main:app --reload --port 8000`
- **Frontend Dev Server**: `cd ticket-frontend && npm run dev` (runs on `http://localhost:5173`)
- **Backend Tests**: `cd fs-api && uv run python -m pytest tests/ -v` (103 tests, isolated DB)
- **Frontend Quality & Build**: `cd ticket-frontend && npm run lint && npm run build`

## 5. Important Coding Conventions
- **Contract Isolation**: Frontend accesses backend strictly via `src/services/api.ts`; never raw `fetch` in UI.
- **Strict Types**: Zero `any` in TypeScript; Python 3.14+ type hints on routes and public functions.
- **Database Safety**: Tests must use `tests/conftest.py` ephemeral fixtures; NEVER touch or mutate `tasks.db`.
- **SLA Engine**: High (4h), Medium (24h), Low (72h) in continuous UTC calendar hours.
  `sla_deadline` persisted; `@property is_overdue` computed on read (never stored as stale DB flag).
  Priority patches recalculate deadline anchored to original `created_at`.
