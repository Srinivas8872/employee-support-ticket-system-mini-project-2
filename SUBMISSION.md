# FS05 SLA Tracking Mini-Project: Final Submission Report

Enterprise Employee Support Ticket Management System with Real-Time SLA Tracking and Role-Based Access Control (RBAC).

---

## 1. Project Overview & SLA Business Rules

The Employee Support Ticket Management System enables organizations to manage internal support workflows with real-time Service Level Agreement (SLA) monitoring and role-based visibility.

### SLA Priority & Deadline Rules
SLA targets are measured in **continuous UTC calendar hours** anchored to ticket creation time (`created_at`):
- **High Priority**: **4 hours** continuous calendar SLA
- **Medium Priority**: **24 hours** continuous calendar SLA
- **Low Priority**: **72 hours** continuous calendar SLA

### Architectural & State Rules
1. **Dynamic Overdue Evaluation**:
   - `sla_deadline` (UTC datetime) is persisted upon creation and priority update.
   - `is_overdue` is computed dynamically on read via `@property` in Python and runtime comparison in TypeScript. Stale boolean flags are never stored in the database.
2. **Priority Recalculation**:
   - When a ticket's priority is modified, the new `sla_deadline` is calculated anchored strictly to the original `created_at` timestamp:
     $$\text{sla\_deadline} = \text{created\_at} + \Delta t_{\text{new priority}}$$
3. **Terminal Lifecycle States**:
   - Tickets in terminal states (`resolved` or `closed`) are exempted from overdue breach and display a neutral `SLA MET` badge.

---

## 2. Spec-Driven Development Workflow

The feature was engineered following the **Spec-Kit** lifecycle:

```mermaid
flowchart LR
    A["1. Specification\n(spec.md)"] --> B["2. Architecture Plan\n(plan.md)"]
    B --> C["3. Task Breakdown\n(tasks.md)"]
    C --> D["4. Implementation\n(Backend + Frontend)"]
    D --> E["5. Verification\n(Unit, API, E2E)"]
```

1. **Specification (`specs/001-sla-tracking/spec.md`)**:
   - Formulated unambiguous functional requirements, user personas (`Employee` vs `Support Staff`), acceptance scenarios, and edge cases.
   - Bounded the SLA rules to continuous UTC calendar hours with dynamic overdue calculation.
2. **Architecture Plan (`specs/001-sla-tracking/plan.md`)**:
   - Designed schema migrations (`sla_deadline` column on `tickets` table).
   - Designed SLA utility helper functions (`calculate_sla_deadline`).
   - Planned contract updates (`TicketRead`, `TicketCreate`, `TicketPatch`) and RFC 7807 problem details error handling.
   - Mapped frontend component hierarchy (`TicketSummary`, `TicketCard`, `TicketStatusControl`).
3. **Task Generation (`specs/001-sla-tracking/tasks.md`)**:
   - Decomposed feature into 23 ordered tasks across backend models, migrations, endpoints, UI cards, metrics, and test automation.
4. **Implementation**:
   - Executed Alembic batch migration `e49a1bc2d874`.
   - Updated FastAPI routers and Pydantic schemas.
   - Integrated dynamic SLA cards and badges in React 19.
5. **Verification**:
   - Isolated regression tests and end-to-end browser scenarios via Playwright.

---

## 3. Implementation Summary

### Backend (`fs-api/`)
- **Technology Stack**: Python 3.14, FastAPI 0.165, SQLAlchemy 2.x, Alembic, Pydantic v2, uv.
- **Database Migration**: Batch migration `e49a1bc2d874_add_sla_tracking_fields.py` added `sla_deadline` (DATETIME) to `tickets` with backward-compatible SQLite batch operations.
- **SLA Engine (`utils.py`)**: `calculate_sla_deadline(created_at, priority)` computes continuous calendar deadlines.
- **RBAC & Auth (`routers/auth.py`, `security/auth.py`)**: Argon2 password hashing via `pwdlib[argon2]`, stateless JWT Bearer token generation, and role checks (`require_role` / `check_ticket_access`). Support staff sees all tickets; employees access only their own tickets.
- **Endpoints**:
  - `POST /api/v1/tickets`: Assigns authenticated user ID, calculates and sets `sla_deadline`.
  - `PATCH /api/v1/tickets/{id}`: Recalculates `sla_deadline` when `priority` changes; validates permissions.
  - `GET /api/v1/tickets`: Paginated ticket list with computed `is_overdue` property.

### Frontend (`ticket-frontend/`)
- **Technology Stack**: React 19, TypeScript 6, Vite 8, ESLint 10.
- **Dashboard Metrics (`TicketSummary.tsx`)**: Real-time counter cards for `Active Within SLA` and `Active Overdue`.
- **Card Badges (`TicketCard.tsx`)**: Shows `WITHIN SLA` (green), `OVERDUE` (red), or `SLA MET` (neutral) alongside formatted deadline timestamps.
- **Detail View & Controls (`TicketDetailPage.tsx`, `TicketStatusControl.tsx`)**: Interactive priority modification (triggering live deadline recalculation) and status advancement to `resolved` or `closed`.

---

## 4. Test Evidence & Quality Results

### A. Backend Test Suite
Executed using isolated ephemeral test database fixtures (`tests/conftest.py`):
```text
Command: cd fs-api && uv run python -m pytest tests/ -v
Result:  103 passed, 1 warning in 39.44s (100% pass rate)
```

| Test Module | Coverage Scope | Tests Passed | Status |
| :--- | :--- | :---: | :---: |
| `tests/test_sla.py` | SLA calculation, priority recalculation, overdue detection | 14 / 14 | ✅ Passed |
| `tests/test_auth.py` | Argon2 hashing, JWT issuance, duplicate prevention | 5 / 5 | ✅ Passed |
| `tests/test_ticket_authorization.py` | Employee vs Support Staff access boundaries | 11 / 11 | ✅ Passed |
| `tests/test_task_authorization.py` | Legacy task ownership & role boundary checks | 9 / 9 | ✅ Passed |
| `tests/test_tickets.py` | CRUD, pagination, filtering, input validation | 26 / 26 | ✅ Passed |
| `tests/test_comments.py` | Ticket comment creation, cascade deletion | 9 / 9 | ✅ Passed |
| `tests/test_users.py` | User management and retrieval | 15 / 15 | ✅ Passed |
| `tests/test_security_hardening.py` | Defensive headers, CORS policy, secret strength | 6 / 6 | ✅ Passed |
| `tests/test_api_regression.py` | Root endpoints, 404/422/500 problem details | 8 / 8 | ✅ Passed |
| **Total** | **Full Backend Suite** | **103 / 103** | **100% Pass** |

### B. Frontend Lint & Build Quality
```text
Command: cd ticket-frontend && npm run lint
Result:  0 errors, 0 warnings (Strict TypeScript, zero `any`)

Command: cd ticket-frontend && npm run build
Result:  Built in 5.41s, 39 modules transformed, dist/ generated cleanly
```

### C. Playwright E2E Test Suite
Executed using dedicated test database `fs-api/e2e_test.db` with dual-server orchestration:
```text
Command: cd ticket-frontend && npx playwright test
Result:  4 passed in 12.6s (100% pass rate)
```

| Scenario | Tested Workflow | Duration | Status |
| :--- | :--- | :---: | :---: |
| 1. Dashboard SLA Summary Cards | Verifies `Active Within SLA` and `Active Overdue` metric cards display with live queue counts | 1.3s | ✅ Passed |
| 2. High-Priority Ticket Creation | Creates High-priority ticket and asserts dynamic `WITHIN SLA` badge and 4h deadline | 2.2s | ✅ Passed |
| 3. Priority Recalculation | Changes active ticket priority to Low and verifies SLA deadline recalculates to 72h | 1.8s | ✅ Passed |
| 4. Status Resolution | Resolves active ticket and asserts status changes with neutral `SLA MET` badge | 1.7s | ✅ Passed |

---

## 5. Peer Review Status

- **Status**: **Pending Peer Review**
- **Record**: No formal peer-review record or sign-off currently exists in the repository.
- **Action**: Awaiting peer review upon submission. Reviewers should assess `specs/001-sla-tracking/` against FS05 grading criteria.

---

## 6. AI Usage Note & Verification Methodology

### Tools Used
- **AI Assistant**: Antigravity (powered by Google DeepMind Gemini model).
- **Tooling Integrations**: Spec-Kit workflow commands, code search, and automated test runners.

### Scope of Assistance
1. Generated structured Spec-Kit artifacts (`spec.md`, `plan.md`, `tasks.md`).
2. Diagnosed Playwright component selector mismatches (e.g., text input vs select, dynamic DOM IDs).
3. Configured Playwright multi-server orchestration (`playwright.config.ts`) with strict database path isolation.

### Independent Verification
- Every AI output was verified through test execution.
- No code was committed without passing 103 backend pytest tests and 4 Playwright browser scenarios.
- Database integrity was validated before and after execution: `tasks.db` remained strictly untouched.

---

## 7. 3-Minute Demo Presentation Script

1. **Minute 1: Dashboard Overview & Metric Cards (0:00 - 1:00)**
   - Open browser to `http://localhost:5173`.
   - Highlight the SLA Summary Cards: **Active Within SLA** (green) and **Active Overdue** (red).
   - Point out that counts update dynamically based on real-time continuous evaluation.

2. **Minute 2: High Priority Ticket Creation (1:00 - 2:00)**
   - Click **+ Create Ticket**.
   - Enter title `Emergency Database Failover`, category `Infrastructure`, select priority `High (4h SLA)`, select employee `Alice Montgomery`.
   - Submit form and observe the newly created ticket card showing the **WITHIN SLA** badge and an SLA deadline exactly 4 hours ahead.

3. **Minute 3: Priority Recalculation & Resolution (2:00 - 3:00)**
   - Click into the newly created ticket to open the details view.
   - Change priority dropdown from `High` to `Low (72h SLA)`.
   - Point out the instant recalculation of the SLA deadline anchored to the original creation timestamp.
   - Change ticket status from `Open` to `Resolved`.
   - Point out the badge transitioning to the neutral **SLA MET** state.

---

## 8. Known Limitations

1. **Continuous Calendar Hours vs Business Hours**:
   - The current specification mandates continuous calendar hours in UTC across all 7 days. Business hours scheduling (e.g., 9 AM - 5 PM excluding weekends and holidays) is not included in the current specification scope.
2. **Frontend Authentication Architecture**:
   - The frontend was built for internal portal usage and relies on API client headers or proxy authentication rather than a user-facing login form. Playwright tests inject the JWT Bearer token into browser request headers.

---

## 9. Final Safety & Submission Confirmation

- [x] Production database `fs-api/tasks.db` unmodified (SHA256: `a388459cd9164b0e7e4e3ff152a006bbe16d35852155ac1ae54643a11f7e77f1`).
- [x] E2E testing strictly isolated to `fs-api/e2e_test.db`.
- [x] Secrets and environment variables (`.env`) excluded from version control via `.gitignore`.
- [x] All 103 backend tests, frontend lint/build, and 4 Playwright E2E tests passing with zero failures.
