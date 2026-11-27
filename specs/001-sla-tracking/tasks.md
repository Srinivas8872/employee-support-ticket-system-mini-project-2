# Tasks: SLA Tracking for Employee Support Ticket System

**Input**: Design documents from `/specs/001-sla-tracking/`  
**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/tickets-api.md](contracts/tickets-api.md), [quickstart.md](quickstart.md)  
**Governance**: Adheres strictly to project Constitution v1.0.1.

## Format: `- [ ] [ID] [P?] [Story?] Description with file path`
- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Target user story (e.g. `[US1]`, `[US2]`, `[US3]`, `[US4]`)
- Explicit citations to canonical models in `data-model.md` are provided for constrained fields.

---

## Phase 1: Setup & Prerequisites

**Purpose**: Verify development environment, isolation guards, and dependencies across both services.

- [X] T001 Verify project structure, Git branch state, and working environment in `fs-api` and `ticket-frontend`
- [X] T002 [P] Verify backend testing framework and production DB safety guard in `fs-api/tests/conftest.py`
- [X] T003 [P] Verify frontend toolchain, TypeScript strict mode, and ESLint configuration in `ticket-frontend/package.json`

---

## Phase 2: Foundational (Database Migration & Domain Modeling)

**Purpose**: Core schema migration and data modeling that MUST be complete before any user story can be implemented.

**⚠️ CRITICAL**: No user story implementation can begin until this foundational phase is complete.

- [X] T004 Create non-destructive Alembic migration script in `fs-api/alembic/versions/` adding column `Ticket.sla_deadline` (`DateTime(timezone=True)`) using `batch_alter_table` and backfilling existing rows via SQL `CASE` statement based on `created_at` and `priority` per canonical definition in `data-model.md: Ticket.sla_deadline`
- [X] T005 Run migration upgrade (`uv run alembic upgrade head`) and verify column existence and backfill in SQLite without modifying production `tasks.db`
- [X] T006 Implement pure SLA calculation helpers (`calculate_sla_deadline`) for High (4h), Medium (24h), and Low (72h) in `fs-api/utils.py`
- [X] T007 [P] Extend SQLAlchemy model `Ticket` in `fs-api/models.py` with `sla_deadline` and dynamic `@property is_overdue` per canonical definition in `data-model.md: Ticket.sla_deadline`
- [X] T008 [P] Extend Pydantic schema `TicketRead` in `fs-api/schemas.py` to include `sla_deadline: datetime` and `is_overdue: bool` per `data-model.md: TicketRead`
- [X] T009 [P] Extend TypeScript entity interface `Ticket` in `ticket-frontend/src/types/ticket.ts` to include `sla_deadline: string` and `is_overdue: boolean` per `data-model.md: Ticket`

**Checkpoint**: Foundation ready — database schema, domain models, and schemas are synchronized across backend and frontend.

---

## Phase 3: User Story 1 - Real-Time SLA Deadline Visibility & Overdue Detection (Priority: P1) 🎯 MVP

**Goal**: Automatically compute and persist `sla_deadline` on ticket creation, evaluate real-time overdue status, and present deadline visibility on ticket list cards and ticket detail view.

**Independent Test**: Create tickets with High, Medium, and Low priorities; verify persisted deadlines match `created_at + duration`, and confirm overdue badges render for active tickets past deadline.

### Tests for User Story 1
- [X] T010 [P] [US1] Create unit tests in `fs-api/tests/test_sla.py` validating SLA deadline calculation across High (4h), Medium (24h), and Low (72h) priorities in UTC calendar time
- [X] T011 [P] [US1] Create API integration tests in `fs-api/tests/test_sla.py` asserting `POST /api/v1/tickets` returns populated `sla_deadline` and `is_overdue: false`

### Implementation for User Story 1
- [X] T012 [US1] Update `create_ticket` route in `fs-api/routers/tickets.py` to calculate and assign `sla_deadline = calculate_sla_deadline(created_at, priority)` upon ticket creation
- [X] T013 [P] [US1] Update `TicketCard.tsx` in `ticket-frontend/src/components/tickets/TicketCard.tsx` to render formatted SLA deadline and visual "Within SLA" / "Overdue" badges
- [X] T014 [P] [US1] Update `TicketDetailPage.tsx` in `ticket-frontend/src/pages/TicketDetailPage.tsx` to display SLA deadline metadata and dynamic overdue badge

**Checkpoint**: User Story 1 delivers an independently testable MVP. Requesters and agents see exact deadlines and overdue states.

---

## Phase 4: User Story 2 - SLA Recalculation on Priority Adjustments (Priority: P2)

**Goal**: Recalculate SLA deadline using the original `created_at` timestamp whenever an active ticket's priority is modified.

**Independent Test**: Modify the priority of an active ticket (e.g. from Low to High) and verify that `sla_deadline` immediately updates to `created_at + 4 hours`, transitioning to overdue if `now >= new_deadline`.

### Tests for User Story 2
- [X] T015 [P] [US2] Create API integration tests in `fs-api/tests/test_sla.py` verifying priority patch recalculation (Low -> High, High -> Low) and transition to overdue

### Implementation for User Story 2
- [X] T016 [US2] Update `patch_ticket` route in `fs-api/routers/tickets.py` to recalculate `ticket.sla_deadline = calculate_sla_deadline(ticket.created_at, new_priority)` when `priority` is updated on active tickets
- [X] T017 [US2] Verify frontend priority update flow in `ticket-frontend/src/pages/TicketDetailPage.tsx` reflects the updated deadline and badge without requiring page reload

**Checkpoint**: User Stories 1 & 2 work seamlessly. Priority escalation/de-escalation correctly adjusts deadlines relative to original submission time.

---

## Phase 5: User Story 3 - SLA Metrics & Dashboard Overview (Priority: P3)

**Goal**: Provide aggregate summary statistic cards on the ticket dashboard displaying active tickets within SLA versus active overdue tickets.

**Independent Test**: Load the dashboard with a known mix of tickets and verify summary cards report exact counts matching active within-SLA and active overdue tickets.

### Tests for User Story 3
- [X] T018 [P] [US3] Create tests in `fs-api/tests/test_sla.py` verifying active within-SLA and active overdue count queries
- [X] T019 [P] [US3] Create frontend tests or helper validation in `ticket-frontend/src/components/tickets/TicketSummary.test.tsx` verifying dashboard SLA count calculations

### Implementation for User Story 3
- [X] T020 [US3] Extend `TicketSummary.tsx` in `ticket-frontend/src/components/tickets/TicketSummary.tsx` to compute and render two new cards: **Active Within SLA** and **Active Overdue**
- [X] T021 [US3] Integrate SLA summary metrics with filtering and live tickets state in `ticket-frontend/src/pages/TicketListPage.tsx`

**Checkpoint**: User Stories 1, 2, and 3 complete. Dashboard provides high-level SLA health visibility at a glance.

---

## Phase 6: User Story 4 - Lifecycle Transitions & Resolution Compliance (Priority: P4)

**Goal**: Ensure resolved and closed tickets are excluded from active overdue counts and active breach alarms while preserving historical deadlines, and handle ticket reopening correctly.

**Independent Test**: Mark an overdue ticket as "Resolved" and confirm that active overdue badges are removed, active overdue counts decrement, and historical deadline remains recorded.

### Tests for User Story 4
- [X] T022 [P] [US4] Create API integration tests in `fs-api/tests/test_sla.py` verifying that tickets with `status='resolved'` and `status='closed'` return `is_overdue=false` regardless of deadline passage
- [X] T023 [P] [US4] Create reopen integration tests in `fs-api/tests/test_sla.py` verifying that reopening a ticket re-evaluates overdue state against original creation deadline

### Implementation for User Story 4
- [X] T024 [US4] Verify and update status handling in `fs-api/routers/tickets.py` to ensure transitions to/from terminal states adhere to SLA rules
- [X] T025 [P] [US4] Update `TicketCard.tsx` and `TicketDetailPage.tsx` to render neutral completed SLA indicators when ticket is in `resolved` or `closed` state

**Checkpoint**: All 4 user stories functional and independently verified.

---

## Phase 7: Polish, End-to-End Validation & Cross-Cutting Concerns

**Purpose**: End-to-end browser testing, full regression verification, migration downgrade testing, and documentation alignment.

- [X] T026 [P] Implement Playwright end-to-end integration test in `ticket-frontend/tests/e2e/sla.spec.ts` covering ticket creation, deadline display, priority changes, and dashboard summary card updates
- [X] T027 [P] Execute full backend test regression suite via `uv run pytest` in `fs-api` ensuring 0 regressions and verifying `guard_production_database` passes cleanly
- [X] T028 [P] Execute frontend linting (`npm run lint`) and production build compilation (`npm run build`) in `ticket-frontend` ensuring 0 errors and no new warnings
- [X] T029 Execute Alembic migration rollback test (`alembic downgrade -1 && alembic upgrade head`) in `fs-api` to guarantee reversibility
- [X] T030 Perform end-to-end validation scenarios documented in `specs/001-sla-tracking/quickstart.md`
- [X] T031 Update `fs-api/README.md` and `ticket-frontend/README.md` to document the SLA tracking feature and API fields

---

## Dependencies & Execution Order

### Phase Dependencies

```text
Phase 1: Setup & Prerequisites
           │
           ▼
Phase 2: Foundational (Database Migration & Domain Modeling)
           │
           ├───────────────────────────────┐
           ▼                               ▼
Phase 3: User Story 1 (P1) [MVP]    Phase 4: User Story 2 (P2)
           │                               │
           ▼                               ▼
Phase 5: User Story 3 (P3)          Phase 6: User Story 4 (P4)
           │                               │
           └───────────────┬───────────────┘
                           │
                           ▼
Phase 7: Polish & End-to-End Validation
```

### User Story Dependencies

- **User Story 1 (P1)**: Depends on Phase 2 (Foundational). Has no dependencies on other stories. Serves as the functional MVP.
- **User Story 2 (P2)**: Depends on Phase 2 (Foundational). Extends `patch_ticket` endpoint implemented in US1.
- **User Story 3 (P3)**: Depends on Phase 2 (Foundational) and consumes tickets provided by US1.
- **User Story 4 (P4)**: Depends on Phase 2 (Foundational) and integrates with status controls established in US1/US2.

---

## Parallel Execution Opportunities

### Phase 1 & 2 (Foundational)
- `T002` (Backend fixture check) and `T003` (Frontend toolchain check) can run in parallel.
- `T007` (SQLAlchemy model), `T008` (Pydantic schemas), and `T009` (TypeScript types) can be executed in parallel once `T004` (Alembic migration) is defined.

### Phase 3 (User Story 1)
- `T010` (Unit tests) and `T011` (API tests) can run in parallel.
- `T013` (TicketCard update) and `T014` (TicketDetailPage update) can run in parallel once `T009` is complete.

### Phase 4 (User Story 2)
- `T015` (API tests) can be drafted in parallel with `T016` (Router patch logic).

### Phase 5 (User Story 3)
- `T018` (Backend query tests) and `T019` (Frontend component tests) can run in parallel.

### Phase 7 (Polish & Validation)
- `T026` (Playwright test), `T027` (Backend pytest), and `T028` (Frontend lint/build) can run in parallel across independent processes.

---

## Implementation Strategy

### 1. MVP Delivery (User Story 1)
1. Complete **Phase 1: Setup** and **Phase 2: Foundational**.
2. Complete **Phase 3: User Story 1**.
3. **Verify MVP**: Verify that creating tickets calculates `sla_deadline` correctly and renders status badges.

### 2. Incremental Enhancement
1. Add **User Story 2**: Enable priority change recalculations.
2. Add **User Story 3**: Add dashboard summary metric cards.
3. Add **User Story 4**: Finalize lifecycle resolution exclusions and reopening rules.
4. Run **Phase 7: Polish & E2E Validation**: Execute Playwright suite and regression tests.
