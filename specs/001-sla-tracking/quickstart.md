# Quickstart & Verification Guide: SLA Tracking

**Feature**: `001-sla-tracking`  
**Phase**: Phase 1 (Validation Guide)  
**Date**: 2026-11-27

---

## 1. Prerequisites

- Python 3.14+ with `uv` installed
- Node.js 18+ with `npm` installed
- Active virtual environment synchronized via `uv sync` in `fs-api`
- Frontend packages installed via `npm install` in `ticket-frontend`

---

## 2. Database Migration Setup & Verification

Before running tests, apply the non-destructive Alembic migration to update the schema and backfill historical SLA deadlines:

```bash
# In fs-api/ directory
cd fs-api

# Check current revision
uv run alembic current

# Apply migration to head
uv run alembic upgrade head

# Verify column addition and backfill in SQLite
uv run python -c "from database import engine; from sqlalchemy import text; print(engine.connect().execute(text('SELECT id, priority, created_at, sla_deadline FROM tickets LIMIT 3')).fetchall())"
```

---

## 3. Automated Test Execution

### 3.1 Backend Tests (Isolated Database)

Run the dedicated SLA tests and full regression suite:

```bash
# In fs-api/ directory
cd fs-api

# 1. Run SLA unit and API tests
uv run pytest tests/test_sla.py -v

# 2. Run full regression suite (must have 0 failures)
uv run pytest -v
```

### 3.2 Frontend Static Analysis & Build Verification

Ensure strict TypeScript compilation and ESLint pass without errors:

```bash
# In ticket-frontend/ directory
cd ticket-frontend

# 1. Run ESLint (must have 0 errors and no newly introduced warnings)
npm run lint

# 2. Run strict TypeScript check and Vite build
npm run build
```

---

## 4. End-to-End SLA Workflow Verification (Playwright)

Run the Playwright E2E test verifying ticket creation, deadline calculation, priority change recalculation, overdue detection, and dashboard metric updates:

```bash
# In ticket-frontend/ or repo root
npx playwright test tests/e2e/sla.spec.ts
```

### Manual Verification Walkthrough

1. **Start Backend Server**:
   ```bash
   cd fs-api
   uv run uvicorn main:app --reload --port 8000
   ```
2. **Start Frontend Server**:
   ```bash
   cd ticket-frontend
   npm run dev
   ```
3. **Open Browser at `http://localhost:5173`**:
   - Verify the summary statistics at the top show two new cards: **Active Within SLA** and **Active Overdue**.
   - Click "Create Ticket" and submit a High priority ticket.
   - Verify the ticket card renders with a deadline 4 hours from now and displays the badge `WITHIN SLA`.
   - Click the ticket to open the details view.
   - Change the priority to "Low" using the status/edit controls.
   - Verify the SLA deadline updates to 72 hours from the original creation time.
   - Change ticket status to "Resolved".
   - Return to dashboard: verify that the ticket is excluded from active SLA metrics and does not show an active overdue warning.
