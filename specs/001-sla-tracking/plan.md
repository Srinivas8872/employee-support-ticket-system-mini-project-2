# Implementation Plan: SLA Tracking for Employee Support Ticket System

**Branch**: `001-sla-tracking` | **Date**: 2026-11-27 | **Spec**: [specs/001-sla-tracking/spec.md](file:///f:/Seanergy.ai/AI%20Generalist%20Training/Employee-Support-Ticket-System/specs/001-sla-tracking/spec.md)

**Input**: Feature specification from `/specs/001-sla-tracking/spec.md`

## Summary

Implement end-to-end Service Level Agreement (SLA) tracking for the Employee Support Ticket Management System to calculate, persist, recalculate, and display ticket deadlines and overdue status.

### Technical Approach
1. **Database Schema & Safe Migration**:
   - Create a safe, new Alembic migration in `fs-api/alembic/versions/` adding `sla_deadline` (DateTime with UTC timezone) to the `tickets` table using Alembic `batch_alter_table` for SQLite compatibility.
   - Execute an in-migration SQL backfill computing `sla_deadline` for all pre-existing tickets based on their `created_at` timestamp and priority (High: +4h, Medium: +24h, Low: +72h).
2. **Backend Domain & Calculation Logic**:
   - Implement pure calculation utilities in `fs-api/utils.py` (or `fs-api/services/sla.py`) using Python standard library `datetime` and `timedelta` in continuous calendar UTC hours.
   - Update `Ticket` model in `fs-api/models.py` with `sla_deadline` and a dynamic `@property is_overdue` that evaluates whether `current_utc >= sla_deadline` for active tickets (`open`, `in_progress`), returning `False` for `resolved` and `closed` tickets.
   - Update `TicketRead` Pydantic model in `fs-api/schemas.py` to expose `sla_deadline: datetime` and `is_overdue: bool`.
   - Update `create_ticket` in `fs-api/routers/tickets.py` to set initial `sla_deadline`.
   - Update `patch_ticket` in `fs-api/routers/tickets.py` to recalculate `sla_deadline = created_at + new_priority_duration` when priority changes on an active ticket.
3. **Frontend Presentation & Service Layer**:
   - Update `Ticket` TypeScript interface in `ticket-frontend/src/types/ticket.ts` to include `sla_deadline: string` and `is_overdue: boolean`.
   - Enhance `TicketCard.tsx` with formatted SLA deadline dates and visual high-contrast status badges (`OVERDUE`, `WITHIN SLA`).
   - Enhance `TicketDetailPage.tsx` with SLA metadata and time-remaining indicators.
   - Extend `TicketSummary.tsx` with two responsive dashboard metric cards: **Active Within SLA** and **Active Overdue**.
4. **Verification & Testing Strategy**:
   - Unit tests for SLA deadline calculation and recalculation.
   - API integration tests (`fs-api/tests/test_sla.py`) verifying ticket creation, patching, and status transitions against an isolated test database.
   - Full regression suite run with `uv run pytest`.
   - Frontend static verification with `npm run lint` and `npm run build`.
   - Playwright end-to-end test validating the complete UI lifecycle.

---

## Technical Context

**Language/Version**:
- Backend: Python >= 3.14 (managed via `uv`)
- Frontend: TypeScript 6.0.3, React 19.3.1 (built with Vite 8.3.6)

**Primary Dependencies**:
- Backend: FastAPI 0.165.0, Uvicorn 0.54.0, SQLAlchemy 2.x, Alembic 1.20.1, Pydantic v2
- Frontend: React 19.3.1, React DOM 19.3.1, Vite 8.3.6, ESLint 10

**Storage**:
- SQLite 3 with runtime foreign key enforcement (`PRAGMA foreign_keys = ON`) managed via Alembic migrations.

**Testing**:
- Backend: pytest 9.2.0, HTTPX 0.28.1 (FastAPI TestClient) with isolated test databases and production database safety guards.
- Frontend: ESLint 10, TypeScript (`tsc --noEmit`), Playwright E2E browser automation.

**Target Platform**:
- Cross-platform web application (Linux/Windows/macOS servers, modern evergreen browsers).

**Project Type**:
- Full-stack web application (`fs-api` REST backend + `ticket-frontend` Single Page Application).

**Performance Goals**:
- < 50ms p95 latency for ticket retrieval and calculation.
- Instant client-side SLA status rendering without background queue polling.

**Constraints**:
- Continuous calendar hours including weekends.
- Dynamic overdue calculation without storing stale boolean columns in SQLite.
- Safe Alembic migration without deleting or recreating tables.
- Zero `any` in TypeScript.
- Type annotations for route signatures, public functions, and important application logic.

---

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / Gate | Requirement | Status | Verification / Mitigation |
|---|---|---|---|
| **Principle I: Contract-First & Domain Isolation** | Strict isolation between `fs-api` and `ticket-frontend`. Dedicated services. No mock inventing. | **PASS** | `ticketService.ts` handles all HTTP calls. API contracts explicitly defined in `contracts/tickets-api.md`. |
| **Principle II: Strict Type Safety & Static Verification** | Strict TypeScript (zero `any`). Python type annotations on routes/public functions. Pydantic v2 & SQLAlchemy 2.x. | **PASS** | Formal `Ticket` TypeScript interface updated. Pydantic `TicketRead` strictly typed. SQLAlchemy 2.x declarative mapping. |
| **Principle III: Test-Driven Verification & Isolation Gates** | Isolated test DB for backend tests. Alembic migrations verified. ESLint 0 errors / no new warnings. Production build clean. | **PASS** | Tests execute against temporary SQLite instances via `conftest.py`. Production `tasks.db` guarded. Lint & build pass. |
| **Principle IV: RFC 7807 Error Handling & Accessibility** | RFC 7807 Problem Details preserved on endpoints. 100/100 Lighthouse target with WCAG AA compliance. | **PASS** | RFC 7807 problem details preserved. UI components use semantic HTML, accessible ARIA labels, and high contrast. |
| **Principle V: Simplicity & Dependency Discipline** | Minimal dependencies. Native standard APIs (`datetime`, `timedelta`, Fetch API). | **PASS** | Zero new external dependencies added. Standard library used for calculations. |

---

## Project Structure

### Documentation (this feature)

```text
specs/001-sla-tracking/
├── plan.md              # Implementation plan (this document)
├── research.md          # Phase 0: Technical research and decisions
├── data-model.md        # Phase 1: Data models, entities, and state transitions
├── contracts/           # Phase 1: Interface contracts and OpenAPI specifications
│   └── tickets-api.md   # Ticket API contract modifications
├── quickstart.md        # Phase 1: Verification and execution guide
└── checklists/
    └── requirements.md  # Specification quality validation checklist
```

### Source Code Layout

```text
fs-api/
├── alembic/
│   └── versions/
│       └── <hash>_add_sla_deadline_to_tickets.py  # New migration + backfill
├── models.py                                      # Updated Ticket model with sla_deadline & is_overdue
├── schemas.py                                     # Updated TicketRead schema with sla_deadline & is_overdue
├── utils.py                                       # SLA calculation helper functions
├── routers/
│   └── tickets.py                                 # Creation and patch recalculation logic
└── tests/
    ├── test_sla.py                                # Dedicated SLA unit and integration tests
    └── conftest.py                                # Test DB isolation & production DB safety guard

ticket-frontend/
├── src/
│   ├── types/
│   │   └── ticket.ts                              # Updated Ticket interface & summary types
│   ├── components/
│   │   └── tickets/
│   │       ├── TicketCard.tsx                     # SLA deadline & overdue visual badges
│   │       └── TicketSummary.tsx                  # "Active Within SLA" & "Active Overdue" statistic cards
│   └── pages/
│       └── TicketDetailPage.tsx                   # SLA deadline metadata display
└── tests/
    └── e2e/
        └── sla.spec.ts                            # Playwright end-to-end integration test
```

**Structure Decision**: Retains the existing two-tier root layout (`fs-api` for FastAPI backend, `ticket-frontend` for Vite/React frontend) with modular file placement adhering to project rules.

---

## Implementation Steps & Verification Plan

### Phase 1: Backend Database & Schema Extension
1. **Alembic Migration**:
   - Generate migration script `fs-api/alembic/versions/<hash>_add_sla_deadline_to_tickets.py`.
   - Implement `batch_alter_table` to add `sla_deadline: DateTime(timezone=True)`.
   - Add SQL backfill `UPDATE tickets SET sla_deadline = CASE ...`.
   - Implement clean `downgrade()` dropping the column.
2. **Model & Schema Updates**:
   - Update `Ticket` in `fs-api/models.py` with `sla_deadline` and `@property is_overdue`.
   - Add SLA calculation helpers in `fs-api/utils.py`.
   - Update `TicketRead` in `fs-api/schemas.py`.
3. **Router Logic**:
   - Update `create_ticket` in `fs-api/routers/tickets.py` to assign `sla_deadline = calculate_sla_deadline(created_at, priority)`.
   - Update `patch_ticket` in `fs-api/routers/tickets.py` to recalculate `sla_deadline` if priority is patched on an active ticket.
4. **Backend Automated Tests**:
   - Implement `fs-api/tests/test_sla.py` testing high (4h), medium (24h), low (72h) calculations, priority change recalculation, overdue detection, and resolved/closed exclusion.
   - Run `uv run pytest` to verify 0 regressions across existing suites.

### Phase 2: Frontend UI & Service Integration
1. **Type Definitions**:
   - Update `ticket-frontend/src/types/ticket.ts` with `sla_deadline: string` and `is_overdue: boolean`.
2. **TicketCard & TicketDetailPage Components**:
   - In `TicketCard.tsx`, render SLA deadline and visual badge indicators.
   - In `TicketDetailPage.tsx`, display formatted SLA deadline and live overdue status.
3. **Dashboard Summary Statistics**:
   - In `TicketSummary.tsx`, add metrics calculation and summary cards for **Active Within SLA** and **Active Overdue**.
4. **Frontend Verification**:
   - Run `npm run lint` (0 errors, no new warnings).
   - Run `npm run build` (successful compilation).

### Phase 3: End-to-End Validation
1. **Playwright E2E Test**:
   - Implement `ticket-frontend/tests/e2e/sla.spec.ts` covering ticket creation, SLA badge rendering, priority adjustment recalculation, and dashboard metric updates.
   - Execute Playwright test suite against live dev servers.

---

## Complexity Tracking

> No constitution violations or unjustified complexity introduced. All functionality utilizes native language constructs and existing architectural layers.

| Aspect | Decision | Justification |
|---|---|---|
| Overdue Evaluation | Dynamic computation via `@property` | Avoids heavy background worker infrastructure (Celery/cron) and prevents stale database state. |
| Database Migration | Alembic batch alter + SQLite SQL backfill | Fully non-destructive, atomic, and compatible with SQLite foreign key constraints. |
| Dashboard Counts | Client-side aggregation in `TicketSummary.tsx` | Instant responsive updates matching the current ticket list without adding extra backend roundtrips. |
