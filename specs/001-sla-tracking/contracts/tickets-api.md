# API Contract: SLA Tracking for Employee Support Ticket System

**Feature**: `001-sla-tracking`  
**Phase**: Phase 1 (Interface Contracts)  
**Date**: 2026-11-27

---

## 1. Overview

The SLA Tracking feature enriches all ticket representations with `sla_deadline` and `is_overdue` fields. All existing endpoint paths, status codes, query parameters, error responses (RFC 7807), and authorization rules are strictly preserved.

---

## 2. Modified Endpoints

### 2.1 `POST /api/v1/tickets` (Create Ticket)

Creates a new ticket. The backend calculates `sla_deadline` based on `priority` (High: 4h, Medium: 24h, Low: 72h) from `created_at`.

#### Request
- **Headers**: `Authorization: Bearer <token>`, `Content-Type: application/json`
- **Body**:
  ```json
  {
    "title": "Database connection timeout",
    "description": "API fails connecting to primary database pool",
    "category": "Database",
    "priority": "high",
    "user_id": 1
  }
  ```

#### Response (HTTP 201 Created)
- **Body**:
  ```json
  {
    "id": 42,
    "title": "Database connection timeout",
    "description": "API fails connecting to primary database pool",
    "category": "Database",
    "priority": "high",
    "status": "open",
    "user_id": 1,
    "created_at": "2026-11-27T10:00:00Z",
    "updated_at": "2026-11-27T10:00:00Z",
    "sla_deadline": "2026-11-27T14:00:00Z",
    "is_overdue": false
  }
  ```

---

### 2.2 `GET /api/v1/tickets/{ticket_id}` (Retrieve Ticket by ID)

Retrieves full details of a specific ticket, including its SLA deadline and real-time overdue evaluation.

#### Response (HTTP 200 OK)
- **Body**:
  ```json
  {
    "id": 42,
    "title": "Database connection timeout",
    "description": "API fails connecting to primary database pool",
    "category": "Database",
    "priority": "high",
    "status": "open",
    "user_id": 1,
    "created_at": "2026-11-27T10:00:00Z",
    "updated_at": "2026-11-27T10:00:00Z",
    "sla_deadline": "2026-11-27T14:00:00Z",
    "is_overdue": true
  }
  ```
*(Note: `is_overdue` evaluates to `true` if current time is past `2026-11-27T14:00:00Z` and status is `open` or `in_progress`)*.

---

### 2.3 `PATCH /api/v1/tickets/{ticket_id}` (Partially Update Ticket)

Updates one or more ticket fields. If `priority` is modified on an active ticket (`open` or `in_progress`), `sla_deadline` is recalculated using `created_at + new_priority_duration`.

#### Request
- **Body**:
  ```json
  {
    "priority": "low"
  }
  ```

#### Response (HTTP 200 OK)
- **Body**:
  ```json
  {
    "id": 42,
    "title": "Database connection timeout",
    "description": "API fails connecting to primary database pool",
    "category": "Database",
    "priority": "low",
    "status": "open",
    "user_id": 1,
    "created_at": "2026-11-27T10:00:00Z",
    "updated_at": "2026-11-27T12:00:00Z",
    "sla_deadline": "2026-11-30T10:00:00Z",
    "is_overdue": false
  }
  ```

---

### 2.4 `GET /api/v1/tickets` (List Tickets with Filtering and Pagination)

Returns a paginated list of tickets with optional status and priority filters.

#### Query Parameters
- `status`: optional (`open`, `in_progress`, `resolved`, `closed`)
- `priority`: optional (`low`, `medium`, `high`)
- `skip`: int (default: 0)
- `limit`: int (default: 10, max: 100)

#### Response (HTTP 200 OK)
- **Body**:
  ```json
  {
    "items": [
      {
        "id": 42,
        "title": "Database connection timeout",
        "description": "API fails connecting to primary database pool",
        "category": "Database",
        "priority": "low",
        "status": "open",
        "user_id": 1,
        "created_at": "2026-11-27T10:00:00Z",
        "updated_at": "2026-11-27T12:00:00Z",
        "sla_deadline": "2026-11-30T10:00:00Z",
        "is_overdue": false
      }
    ],
    "total": 1,
    "skip": 0,
    "limit": 10
  }
  ```

---

## 3. RFC 7807 Error Representations (Consistent Handling)

All error responses strictly adhere to RFC 7807 Problem Details:

### Validation Error (HTTP 422 Unprocessable Entity)
```json
{
  "type": "https://example.com/errors/validation-error",
  "title": "Validation Error",
  "status": 422,
  "detail": "Field 'priority' must be one of: 'low', 'medium', 'high'"
}
```

### Resource Not Found (HTTP 404 Not Found)
```json
{
  "type": "https://example.com/errors/not-found",
  "title": "Not Found",
  "status": 404,
  "detail": "Ticket with ID 9999 was not found."
}
```
