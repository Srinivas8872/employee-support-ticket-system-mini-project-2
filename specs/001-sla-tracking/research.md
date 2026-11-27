# Technical Research: SLA Tracking for Employee Support Ticket System

**Feature**: `001-sla-tracking`  
**Phase**: Phase 0 (Research & Technical Decisions)  
**Date**: 2026-11-27

---

## 1. SLA Duration & Calculation Engine

### Problem
Tickets must have an assigned deadline based on fixed priority thresholds (High: 4 hours, Medium: 24 hours, Low: 72 hours). The calculation must start from the ticket's creation timestamp (`created_at`), count continuous calendar hours (including weekends), use UTC, and recalculate whenever an active ticket's priority is modified.

### Decision
Implement an isolated, pure-function SLA calculation utility in `fs-api/services/sla.py` (or `fs-api/sla.py` / `fs-api/utils.py`):
```python
SLA_DURATIONS_HOURS = {
    TicketPriority.HIGH: 4,
    TicketPriority.MEDIUM: 24,
    TicketPriority.LOW: 72,
}

def calculate_sla_deadline(created_at: datetime, priority: str | TicketPriority) -> datetime:
    priority_enum = TicketPriority(priority) if isinstance(priority, str) else priority
    hours = SLA_DURATIONS_HOURS.get(priority_enum, 72)
    return created_at + timedelta(hours=hours)
```
- During `POST /api/v1/tickets`:
  When a ticket is created, `now = datetime.now(timezone.utc)`. `ticket.created_at = now`, `ticket.sla_deadline = calculate_sla_deadline(now, priority)`.
- During `PATCH /api/v1/tickets/{id}`:
  If `patch_in.priority` is provided and the ticket status is active (`open`, `in_progress`), recalculate: `ticket.sla_deadline = calculate_sla_deadline(ticket.created_at, new_priority)`.

### Rationale
- Pure calculation with standard library `datetime.timedelta` introduces zero external dependencies.
- Anchoring to `created_at` prevents priority manipulation from resetting the total time the ticket has been open.
- Immediate deterministic calculation in the router avoids asynchronous queue latency.

### Alternatives Considered
- *Business-hour calendars (skipping weekends/nights)*: Rejected because the specification explicitly mandates continuous calendar hours including weekends.
- *Dynamic lookup on every query without storing deadline*: Storing `sla_deadline` in the database is explicitly required by the specification and allows fast range queries, indexing, and sorting.

---

## 2. Dynamic Overdue State Computation vs. Stored Boolean

### Problem
A ticket is overdue when `current_time >= sla_deadline` and its status is active (`open`, `in_progress`). Resolved and closed tickets must not be considered overdue. How should this state be evaluated without creating stale database flags?

### Decision
Calculate the overdue state dynamically:
1. **At ORM Model Level**:
   ```python
   @property
   def is_overdue(self) -> bool:
       if self.status in (TicketStatus.RESOLVED.value, TicketStatus.CLOSED.value):
           return False
       now = datetime.now(timezone.utc)
       deadline = self.sla_deadline
       if deadline.tzinfo is None:
           deadline = deadline.replace(tzinfo=timezone.utc)
       return now >= deadline
   ```
2. **At Pydantic Schema Level**:
   `TicketRead` includes `is_overdue: bool`. Pydantic reads the model property or uses a computed field when serializing responses.
3. **At Frontend Level**:
   The frontend `Ticket` interface receives `sla_deadline: string` and `is_overdue: boolean`. In addition, client components can verify `isOverdue(ticket)` client-side using `Date.now()` to ensure real-time accuracy even if the page remains open without fetching.

### Rationale
- Storing `is_overdue` as a database column would require continuous polling, background cron workers, or Celery beat jobs to flip false to true as clocks tick forward.
- Computing at query/serialization time ensures 100% real-time accuracy with zero cron complexity and zero risk of stale data.

### Alternatives Considered
- *Periodic cron job / Celery task to update database rows*: Rejected because it adds infrastructure overhead (Redis/RabbitMQ/Celery), violates Principle V (Simplicity & Dependency Discipline), and introduces a latency gap between actual breach and database flag update.
- *Database generated column (SQLite GENERATED ALWAYS AS)*: Rejected because SQLite's `CURRENT_TIMESTAMP` cannot be used in deterministic generated column expressions.

---

## 3. Safe Alembic Database Migration & Backfill Strategy

### Problem
The existing SQLite database has existing tickets in `tasks.db` without an `sla_deadline` column. SQLite enforces foreign keys, and existing migrations must not be broken or altered. The migration must add the column and backfill existing tickets safely.

### Decision
Create a new Alembic migration script (e.g. `add_sla_deadline_to_tickets.py`):
1. Use Alembic's `op.batch_alter_table("tickets")` to safely add `sla_deadline`:
   ```python
   with op.batch_alter_table("tickets", schema=None) as batch_op:
       batch_op.add_column(
           sa.Column("sla_deadline", sa.DateTime(timezone=True), nullable=True)
       )
   ```
2. Execute a SQL backfill statement within the migration to populate `sla_deadline` for all pre-existing rows using SQLite's native `datetime()` function:
   ```python
   op.execute("""
       UPDATE tickets
       SET sla_deadline = CASE
           WHEN priority = 'high' THEN datetime(created_at, '+4 hours')
           WHEN priority = 'medium' THEN datetime(created_at, '+24 hours')
           WHEN priority = 'low' THEN datetime(created_at, '+72 hours')
           ELSE datetime(created_at, '+72 hours')
       END
       WHERE sla_deadline IS NULL
   """)
   ```
3. Set the column to non-nullable (or enforce non-nullable at the application/ORM level while keeping the migration compatible across SQLite version variants).
4. Provide a clean `downgrade()` implementation that drops the `sla_deadline` column via `batch_op.drop_column('sla_deadline')`.

### Rationale
- Batch alter operations in Alembic preserve SQLite table constraints and indexes.
- In-place SQL backfill ensures existing databases upgrade without needing data export/import scripts.
- Existing tests in `conftest.py` automatically run `alembic upgrade head` and verify that the migration executes cleanly.

### Alternatives Considered
- *Adding column with static default value*: Would result in incorrect deadlines for existing tickets because deadlines depend on each ticket's unique `created_at` timestamp.
- *Python-level loop in migration*: Slower and requires loading ORM models inside migration scripts. The direct SQL `UPDATE ... CASE` executes atomically in milliseconds.

---

## 4. Dashboard SLA Summary Metrics Architecture

### Problem
The dashboard requires visible summary counts for:
- Active tickets within SLA
- Active overdue tickets

### Decision
Support dual-layer calculation:
1. **Frontend Client-Side Aggregation (in `TicketSummary.tsx`)**:
   `TicketListPage.tsx` fetches all tickets (up to 100 for overview). `TicketSummary.tsx` currently aggregates status counts (`open`, `in_progress`, `resolved`, `closed`). We extend `TicketSummary` to calculate:
   ```ts
   const withinSlaCount = tickets.filter(
     t => (t.status === 'open' || t.status === 'in_progress') && !t.is_overdue
   ).length;
   const overdueCount = tickets.filter(
     t => (t.status === 'open' || t.status === 'in_progress') && t.is_overdue
   ).length;
   ```
   Add two new responsive summary cards to the dashboard:
   - **Active Within SLA** (Emerald / Green theme)
   - **Overdue Tickets** (Rose / Red theme with breach emphasis)
2. **Backend List/Filter Support**:
   Ensure `GET /api/v1/tickets` returns `sla_deadline` and `is_overdue` on every item, and optionally allow client filtering by SLA status if desired.

### Rationale
- Fits immediately into the existing `TicketSummary.tsx` pattern without changing component lifecycle or adding unnecessary server roundtrips.
- Guarantees instant synchronization between the cards and the visible ticket list.

---

## 5. UI/UX Visual Indicators & Accessibility

### Problem
Tickets in both the list and detail pages must clearly indicate deadline information and overdue status without violating WCAG AA accessibility standards or breaking responsive styling.

### Decision
1. **TicketCard Component (`src/components/tickets/TicketCard.tsx`)**:
   - Add an SLA status row displaying:
     - Formatted deadline date/time: e.g., `Due: Nov 28, 2026, 2:00 PM`.
     - High-contrast visual badge:
       - Active Overdue: Red badge `OVERDUE` (with `aria-label="Overdue SLA breach"`).
       - Active Within SLA: Green/neutral badge `WITHIN SLA` or countdown text (e.g. `3h remaining`).
       - Resolved/Closed: Subdued badge `RESOLVED` / `CLOSED` indicating SLA clock stopped.
2. **TicketDetailPage Component (`src/pages/TicketDetailPage.tsx`)**:
   - Prominently display the SLA Deadline in the ticket metadata grid.
   - Show dynamic badge and time difference relative to now.
3. **Accessibility**:
   - Contrast ratio $\ge 4.5:1$ on text/badges.
   - Distinct semantic icons/text rather than color alone to convey overdue status.

---

## 6. End-to-End Testing with Playwright

### Problem
The project requires at least one Playwright end-to-end test verifying the SLA workflow (ticket creation, deadline display, priority changes, and dashboard summary updates).

### Decision
Create a lightweight, standalone Playwright test script in `ticket-frontend/tests/e2e/sla.spec.ts` (or Python Playwright `tests/test_e2e_sla.py`):
1. **Scenario Flow**:
   - Start Vite frontend and FastAPI backend in test mode.
   - Log in or select an existing requester.
   - Create a High-priority ticket -> Verify card renders with 4-hour SLA deadline and "WITHIN SLA" badge.
   - Open ticket details -> Update priority from High to Low -> Verify deadline recalculates to `created_at + 72 hours`.
   - Update ticket status to "Resolved" -> Verify active overdue badge is absent and SLA clock is closed.
   - Verify Dashboard statistics show correct counts for "Within SLA" and "Overdue".

### Rationale
- Validates the entire full-stack integration from DOM interaction to backend persistence.
