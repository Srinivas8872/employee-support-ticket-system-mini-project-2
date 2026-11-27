# Feature Specification: SLA Tracking for Employee Support Ticket Management System

**Feature Branch**: `001-sla-tracking`

**Created**: 2026-11-27

**Status**: Draft

**Input**: User description: "Implement end-to-end Service Level Agreement (SLA) tracking so employees and support staff can understand ticket deadlines and identify overdue tickets."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Real-Time SLA Deadline Visibility & Overdue Detection (Priority: P1)

As an employee or support staff member, I need to see the exact SLA deadline and overdue status on any active ticket so that I know how much time remains before service standards are breached.

**Why this priority**: Core value of SLA tracking. Without knowing deadlines or whether a ticket is currently overdue, neither staff nor requesters can prioritize or manage response commitments.

**Independent Test**: Can be tested independently by creating tickets with high, medium, and low priorities and verifying that each ticket displays its correct calculated SLA deadline in UTC and reflects an active or overdue state according to the current time.

**Acceptance Scenarios**:

1. **Given** an employee submits a new ticket with "High" priority at 10:00 UTC, **When** the ticket is registered in the system, **Then** its SLA deadline is established at 14:00 UTC (4 calendar hours), and its initial SLA status displays as "Within SLA".
2. **Given** an employee submits a new ticket with "Medium" priority at 10:00 UTC on Monday, **When** the ticket is registered, **Then** its SLA deadline is established at 10:00 UTC on Tuesday (24 calendar hours).
3. **Given** an employee submits a new ticket with "Low" priority at 10:00 UTC on Monday, **When** the ticket is registered, **Then** its SLA deadline is established at 10:00 UTC on Thursday (72 calendar hours).
4. **Given** an active ticket whose SLA deadline has passed while its status is "Open" or "In Progress", **When** a user views the ticket on the ticket list or ticket details view, **Then** the ticket prominently displays an "Overdue" indicator with the elapsed time or overdue badge.

---

### User Story 2 - SLA Recalculation on Priority Adjustments (Priority: P2)

As a support staff member, I need the SLA deadline to automatically recalculate when an active ticket's priority is escalated or de-escalated, using the original ticket creation timestamp, so that deadline expectations remain fair, accurate, and tied to original submission time.

**Why this priority**: In real-world support operations, ticket severity often shifts upon triage. Accurate recalculation from creation time prevents artificial SLA extension or erroneous deadline distortion.

**Independent Test**: Can be tested independently by taking an existing open ticket created 2 hours ago with "Low" priority (72h SLA), updating its priority to "High" (4h SLA), and confirming the deadline instantly updates to `created_at + 4 hours` (leaving 2 hours remaining instead of granting a fresh 4 hours).

**Acceptance Scenarios**:

1. **Given** an open ticket created at 08:00 UTC with "Medium" priority (deadline 08:00 UTC next day), **When** a support staff member changes the priority to "High" at 09:00 UTC, **Then** the SLA deadline is recalculated to 12:00 UTC on the creation day (08:00 UTC + 4 hours).
2. **Given** an open ticket created at 08:00 UTC with "High" priority, **When** current time reaches 13:00 UTC (1 hour past the 12:00 UTC deadline) and the priority is changed to "Low" (72 hours), **Then** the SLA deadline is recalculated to 08:00 UTC three days after creation, and the ticket status transitions from "Overdue" back to "Within SLA".
3. **Given** an open ticket created at 08:00 UTC with "Low" priority that has been open for 10 hours, **When** its priority is escalated to "High" (4 hours from creation), **Then** the new deadline is evaluated as 12:00 UTC on the creation day and the ticket immediately transitions to "Overdue".

---

### User Story 3 - SLA Metrics & Dashboard Overview (Priority: P3)

As a support lead or employee viewing the ticket portal, I need aggregate summary counts showing active tickets within SLA versus active overdue tickets so that our team can instantly identify operational bottlenecks and workload risk.

**Why this priority**: Operational visibility. Summary metrics allow teams to balance triage effort and ensure urgent breach risks are addressed before non-urgent items.

**Independent Test**: Can be tested independently by loading the dashboard with a mixed set of active within-SLA, active overdue, resolved, and closed tickets, and confirming the summary cards report exact counts matching only active items.

**Acceptance Scenarios**:

1. **Given** 5 active tickets within SLA and 2 active tickets past their SLA deadline, **When** a user views the dashboard summary statistics, **Then** the dashboard displays "Within SLA: 5" and "Overdue: 2".
2. **Given** an overdue ticket with status "Open", **When** support staff transitions the ticket status to "Resolved" or "Closed", **Then** the overdue ticket is immediately excluded from the active overdue count, and the active ticket summary counts decrement accordingly.
3. **Given** a resolved or closed ticket whose SLA deadline was exceeded before resolution, **When** reviewing the dashboard, **Then** it does not count toward the "Active Overdue" total.

---

### User Story 4 - Lifecycle Transitions & Resolution Compliance (Priority: P4)

As an employee or support agent, I need resolved and closed tickets to preserve their historical SLA deadline without showing active overdue warnings or polluting active breach alerts.

**Why this priority**: Prevents false alarms on completed work while retaining historical compliance data for auditing and post-resolution analysis.

**Independent Test**: Can be tested independently by marking an active overdue ticket as "Resolved" and verifying that while its SLA deadline remains recorded, the active overdue badge disappears or transitions to a neutral completed state.

**Acceptance Scenarios**:

1. **Given** an active ticket that is overdue, **When** the ticket status is updated to "Resolved", **Then** the ticket is marked as completed and ceases to display an active urgent overdue alert.
2. **Given** a ticket with status "Closed", **When** viewed on the details page, **Then** its recorded SLA deadline remains visible alongside its completion details for historical reference.
3. **Given** a resolved ticket that is subsequently reopened to "In Progress", **When** current time is past its original SLA deadline, **Then** the ticket immediately returns to the active "Overdue" pool and triggers active overdue indicators.

---

### Edge Cases

- **Immediate Overdue Escalation**: A ticket created 5 hours ago as "Medium" (24h) is changed to "High" (4h). Because `created_at + 4h` is already in the past, the ticket must immediately reflect overdue status without requiring a manual refresh or background cron trigger.
- **Weekend and Holiday Invariance**: A ticket created on Friday at 18:00 UTC with a 4-hour High priority deadline must expire at 22:00 UTC Friday; calendar hours apply continuously without business-day pausing.
- **Clock Drift & Dynamic Evaluation**: The overdue evaluation must rely on dynamic comparison against current UTC time (`current_time >= sla_deadline AND status IN ('open', 'in_progress')`) rather than a static boolean stored in the database that could become desynchronized if unvisited.
- **Timezone Independence**: All deadlines, creation timestamps, and current time comparisons must be performed in UTC. Frontend clients must format deadlines localized to the viewer's local display without shifting the canonical UTC moment.
- **Zero-Duration or Negative Margin**: When a ticket is created or updated at the exact second of its deadline, it is treated as overdue once the current timestamp reaches or exceeds the deadline timestamp.
- **Existing Legacy Tickets**: Any existing tickets stored in the database prior to the SLA tracking feature must have their SLA deadline backfilled based on their recorded `created_at` timestamp and priority during migration.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST establish fixed SLA durations based on ticket priority:
  - High Priority: 4 calendar hours.
  - Medium Priority: 24 calendar hours.
  - Low Priority: 72 calendar hours.
- **FR-002**: System MUST calculate the SLA deadline automatically upon ticket creation by adding the designated priority duration to the ticket's creation timestamp (`created_at`) using UTC.
- **FR-003**: System MUST persist the calculated `sla_deadline` in the database for every ticket.
- **FR-004**: System MUST recalculate the `sla_deadline` whenever an active ticket's priority is modified, computing `new_deadline = created_at + new_priority_duration` in UTC.
- **FR-005**: System MUST dynamically determine whether a ticket is overdue by verifying that the current UTC time is greater than or equal to `sla_deadline` AND the ticket's status is an active status (`open` or `in_progress`).
- **FR-006**: System MUST ensure that tickets with terminal/inactive statuses (`resolved` or `closed`) are NOT classified as actively overdue, regardless of whether current time exceeds their `sla_deadline`.
- **FR-007**: System MUST provide SLA data fields in all ticket API read representations, including `sla_deadline` and computed status indicators (`is_overdue` or remaining duration).
- **FR-008**: System MUST display visual SLA indicators on both the Ticket List cards and the Ticket Detail view, including:
  - SLA Deadline formatted in user-friendly local date/time.
  - "Overdue" status badge for active tickets past their deadline.
  - "Within SLA" or time-remaining indicator for active tickets before their deadline.
  - Neutral or completed SLA indicator for resolved and closed tickets.
- **FR-009**: System MUST provide dashboard summary metrics displaying:
  - Total active tickets currently within SLA.
  - Total active tickets currently overdue.
- **FR-010**: System MUST maintain full backward compatibility for existing ticket APIs and preserve all existing role-based access restrictions (`employee` vs `support_staff`).
- **FR-011**: Database schema modifications MUST be delivered via a non-destructive Alembic migration that safely adds the SLA deadline column and backfills existing ticket records without dropping or recreating existing tables or data.

### Key Entities

- **Ticket**:
  - `id`: Unique identifier (Integer).
  - `title`: Ticket summary (String).
  - `description`: Optional detailed description (Text).
  - `category`: Ticket category (String).
  - `priority`: Priority classification (`low`, `medium`, `high`).
  - `status`: Lifecycle state (`open`, `in_progress`, `resolved`, `closed`).
  - `created_at`: Original submission timestamp (UTC DateTime).
  - `updated_at`: Last modification timestamp (UTC DateTime).
  - `sla_deadline`: Mandatory target completion timestamp computed from `created_at` and `priority` duration (UTC DateTime).
  - `is_overdue`: Dynamic evaluation (`true` if status in `['open', 'in_progress']` AND `current_utc >= sla_deadline`).
- **SLA Policy Definition**:
  - Mapping of Priority level to duration in hours: `{'high': 4, 'medium': 24, 'low': 72}`.
- **Dashboard SLA Summary**:
  - `active_within_sla`: Count of tickets with status in `('open', 'in_progress')` and `current_utc < sla_deadline`.
  - `active_overdue`: Count of tickets with status in `('open', 'in_progress')` and `current_utc >= sla_deadline`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of newly created tickets have an accurate SLA deadline assigned matching their priority policy (High = 4h, Medium = 24h, Low = 72h) from their creation timestamp.
- **SC-002**: 100% of active ticket priority updates trigger accurate SLA deadline recalculation based on original `created_at`.
- **SC-003**: 0% false positives for overdue tickets: resolved and closed tickets never count towards the active overdue count or display active overdue alarms.
- **SC-004**: Users viewing ticket listings or details can discern ticket SLA deadline and overdue status within 2 seconds of page load.
- **SC-005**: Summary dashboard cards accurately reflect real-time active within-SLA and active overdue counts with 100% mathematical consistency with the active ticket set.
- **SC-006**: Existing ticket creation, retrieval, updates, and authentication endpoints retain 100% API regression pass rate.

## Assumptions

- **Calendar Hour Basis**: SLA durations are measured in continuous 24-hour calendar time, without exclusion for weekends, company holidays, or off-shift business hours.
- **Creation Anchor**: Priority changes always anchor to the original `created_at` timestamp. Escalating a ticket that has already been open longer than the new priority's SLA duration will immediately mark it as overdue, which accurately reflects that the ticket has spent more time in the system than the target threshold allows.
- **Reopening Semantics**: Reopening a resolved or closed ticket returns it to an active status (`open` or `in_progress`). Its original `sla_deadline` remains unchanged; if the current time exceeds that original deadline, it immediately becomes overdue.
- **Display Localization**: The backend computes and stores all SLA timestamps in ISO 8601 UTC strings. The frontend will format dates according to the client browser's local timezone.
- **Single Source of Truth for Overdue Status**: Overdue state is never stored as a mutable static boolean column in the database; it is calculated at query/response time to prevent stale flag issues if time passes without database updates.

## Testing Expectations

### 1. Unit Tests
- Calculate deadline for `high` (+4 hours), `medium` (+24 hours), and `low` (+72 hours) from arbitrary UTC timestamps.
- Verify recalculation logic when priority changes across all combinations (e.g., Low -> High, High -> Low, Medium -> High).
- Verify dynamic overdue determination logic with timestamps before, at, and after the deadline for all ticket statuses.

### 2. API & Integration Tests
- `POST /api/v1/tickets`: Confirm response payload includes `sla_deadline` and correct initial overdue status.
- `PATCH /api/v1/tickets/{id}`: Confirm changing priority updates `sla_deadline` based on `created_at`, while changing title/category/description leaves `sla_deadline` unchanged.
- `GET /api/v1/tickets` and `GET /api/v1/tickets/{id}`: Confirm SLA fields are returned in list and detail responses.
- Status transition tests: Confirm changing status from `open` to `resolved` removes the ticket from active overdue classification even if past deadline.
- Authorization tests: Verify employee access restrictions still apply to all SLA-bearing ticket responses.

### 3. Dashboard Metric Tests
- Test calculation of active within-SLA tickets count and active overdue tickets count across a variety of test fixtures.
- Verify that closed and resolved tickets past their deadline do not increment active overdue counts.

### 4. End-to-End Tests (Playwright)
- Create a high-priority ticket through the UI and verify the SLA deadline and badge appear on the ticket card.
- Navigate to ticket detail, change priority, and verify that the updated deadline and SLA indicator render accurately.
- Verify dashboard summary statistics cards update when tickets are created, updated, and resolved.

### 5. Regression & Migration Safety Tests
- Run full existing test suite (`uv run pytest`) ensuring 0 regressions across existing user, ticket, comment, and security tests.
- Verify Alembic migration upgrades successfully against a populated database without data loss, and verifies clean downgrade/rollback behavior.
