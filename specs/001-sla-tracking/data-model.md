# Data Model: SLA Tracking for Employee Support Ticket System

**Feature**: `001-sla-tracking`  
**Phase**: Phase 1 (Design & Contracts)  
**Date**: 2026-11-27

---

## 1. Entities & Fields

### Ticket Entity (`fs-api/models.py: Ticket`)

The existing `Ticket` model is extended with the `sla_deadline` column and dynamic evaluation properties.

| Field | Type | Nullable | Constraints / Index | Description |
|---|---|---|---|---|
| `id` | Integer | No | Primary Key, Indexed | Unique ticket identifier |
| `title` | String(200) | No | Non-empty | Ticket summary |
| `description` | Text | Yes | Default: None | Detailed description |
| `category` | String(100) | No | Non-empty | Support category |
| `priority` | String(20) | No | Check: in `('low', 'medium', 'high')` | Ticket urgency level |
| `status` | String(20) | No | Check: in `('open', 'in_progress', 'resolved', 'closed')` | Ticket lifecycle state |
| `user_id` | Integer | No | Foreign Key (`users.id`), Indexed | Ticket creator / owner |
| `created_at` | DateTime(tz=True) | No | Server Default: `CURRENT_TIMESTAMP` | Initial ticket submission UTC timestamp |
| `updated_at` | DateTime(tz=True) | No | Onupdate: UTC now | Last modification UTC timestamp |
| **`sla_deadline`** | **DateTime(tz=True)** | **No** | **Indexed** | **Target completion UTC timestamp computed from `created_at` + priority duration** |

#### Dynamic Computed Property (Python ORM Model & Pydantic Schema)

- **`is_overdue` (Boolean)**:
  - Evaluated dynamically in real-time.
  - Return Value:
    - `False` if `status` is `'resolved'` or `'closed'`
    - `True` if `status` is `'open'` or `'in_progress'` AND `current_time_utc >= sla_deadline`
    - `False` otherwise

---

## 2. SLA Duration Policies

Fixed durations measured in continuous calendar hours:

| Priority | Enum Key | SLA Duration | Calculation Anchor | Example (`created_at`: Mon 10:00 UTC) |
|---|---|---|---|---|
| **High** | `high` | 4 hours | `created_at` + 4 hours | Mon 14:00 UTC |
| **Medium** | `medium` | 24 hours | `created_at` + 24 hours | Tue 10:00 UTC |
| **Low** | `low` | 72 hours | `created_at` + 72 hours | Thu 10:00 UTC |

---

## 3. Lifecycle State Machine & SLA Transitions

```text
       +------------------+
       | Ticket Creation  | ---> sla_deadline = created_at + SLA_DURATIONS[priority]
       +------------------+
                 |
                 v
       +------------------+
       |   Status: OPEN   |<-------------------+
       +------------------+                    |
                 |                             |
                 | (Staff begins work)         | (Reopen)
                 v                             |
       +------------------+                    |
       |Status:IN_PROGRESS|                    |
       +------------------+                    |
                 |                             |
                 +----------------+            |
                 | (Work complete)|            |
                 v                v            |
       +------------------+ +------------------+
       | Status: RESOLVED | |  Status: CLOSED  |
       +------------------+ +------------------+
       [Clock Stopped: Not Overdue]
```

### Transition & Recalculation Rules

1. **Creation Event**:
   - `created_at = datetime.now(timezone.utc)`
   - `sla_deadline = created_at + timedelta(hours=SLA_DURATIONS[priority])`
   - Initial state: `status = 'open'`, `is_overdue = False`
2. **Priority Modification Event (when active: `open` or `in_progress`)**:
   - `sla_deadline = created_at + timedelta(hours=SLA_DURATIONS[new_priority])`
   - If `current_utc >= new_sla_deadline`, `is_overdue` immediately evaluates to `True`.
   - If `current_utc < new_sla_deadline`, `is_overdue` evaluates to `False`.
3. **Status Transition to Inactive (`resolved` or `closed`)**:
   - `sla_deadline` remains frozen at its calculated timestamp for auditing.
   - `is_overdue` immediately evaluates to `False`.
4. **Reopen Event (from `resolved`/`closed` back to `open`/`in_progress`)**:
   - `sla_deadline` remains anchored to original `created_at`.
   - `is_overdue` evaluates to `current_utc >= sla_deadline`.

---

## 4. Pydantic Request & Response Schemas (`fs-api/schemas.py`)

### `TicketRead` Schema Update

```python
class TicketRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    category: str
    priority: TicketPriority
    status: TicketStatus
    user_id: int
    created_at: datetime
    updated_at: datetime
    sla_deadline: datetime
    is_overdue: bool
```

### `TicketPatch` Schema

No new input fields required. `priority` is already an accepted patch field. When `priority` is patched, the router logic triggers recalculation of `sla_deadline`.

---

## 5. TypeScript Interfaces (`ticket-frontend/src/types/ticket.ts`)

```typescript
export type TicketPriority = 'low' | 'medium' | 'high';

export type TicketStatus =
  | 'open'
  | 'in_progress'
  | 'resolved'
  | 'closed';

export interface Ticket {
  id: number;
  title: string;
  description: string | null;
  category: string;
  priority: TicketPriority;
  status: TicketStatus;
  user_id: number;
  created_at: string;
  updated_at: string;
  sla_deadline: string;   // ISO 8601 UTC timestamp string
  is_overdue: boolean;    // Dynamically evaluated overdue flag
}

export interface TicketSummaryStats {
  total: number;
  open: number;
  inProgress: number;
  resolved: number;
  closed: number;
  activeWithinSla: number;
  activeOverdue: number;
}
```
