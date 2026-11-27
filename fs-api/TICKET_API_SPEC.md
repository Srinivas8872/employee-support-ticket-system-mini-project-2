# Ticket Management API – Specification

## 1. Objective
Extend the existing FastAPI application with a persistent Ticket Management API using SQLAlchemy, SQLite and Alembic.

Existing Project and Task APIs must continue working.

## 2. Database Models

### User
- id: Integer, primary key
- name: String, required
- email: String, required, unique
- role: String, employee or support_staff
- created_at: DateTime

### Ticket
- id: Integer, primary key
- title: String, required
- description: Text
- category: String, required
- priority: low, medium or high
- status: open, in_progress, resolved or closed
- user_id: Foreign key referencing users.id
- created_at: DateTime
- updated_at: DateTime

### Comment
- id: Integer, primary key
- message: Text, required
- ticket_id: Foreign key referencing tickets.id
- user_id: Foreign key referencing users.id
- created_at: DateTime

Relationships:
- One User can create multiple Tickets.
- One Ticket can contain multiple Comments.
- One User can write multiple Comments.

## 3. API Endpoints

### Users
- POST /api/v1/users – Create user (201)
- GET /api/v1/users – List users (200)
- GET /api/v1/users/{user_id} – Retrieve user (200)

### Tickets
- POST /api/v1/tickets – Create ticket (201)
- GET /api/v1/tickets – List tickets (200)
- GET /api/v1/tickets/{ticket_id} – Retrieve ticket (200)
- PATCH /api/v1/tickets/{ticket_id} – Partially update ticket (200)
- DELETE /api/v1/tickets/{ticket_id} – Delete ticket (204)

### Comments
- POST /api/v1/tickets/{ticket_id}/comments – Add comment (201)
- GET /api/v1/tickets/{ticket_id}/comments – List comments (200)

## 4. Pagination and Filtering

GET /api/v1/tickets must support:
- status: Optional status filter
- priority: Optional priority filter
- skip: Pagination offset, default 0
- limit: Page size, default 10, maximum 100

Example:
GET /api/v1/tickets?status=open&priority=high&skip=0&limit=10

Response:
- items: List of matching tickets
- total: Total matching records
- skip: Current offset
- limit: Current page size

## 5. Validation Rules
- User email must be unique.
- User role must be employee or support_staff.
- Ticket title and category are required.
- Ticket priority and status must use supported values.
- Ticket user_id must reference an existing user.
- Comment message must not be empty.
- Comment ticket_id and user_id must reference existing records.
- Pagination values must be valid.

## 6. Error Handling
- 404: Requested resource does not exist.
- 409: Duplicate email or conflicting resource.
- 422: Invalid request data.
- 500: Unexpected server error.

Use consistent JSON error responses.

## 7. Technical Requirements
- FastAPI for REST endpoints.
- SQLAlchemy ORM for database operations.
- SQLite using the existing tasks.db database.
- Alembic for database migrations.
- Pydantic for request and response validation.
- pytest and httpx for integration testing.
- Use a separate test database for tests.
- Use ORM/parameterized queries to prevent SQL injection.
- Seed data must be synthetic.

## 8. Constraints
- Do not delete or recreate existing database tables.
- Do not break existing Project and Task endpoints.
- Preserve existing Alembic migration history.
- Add new tables through a new Alembic migration.
- Keep implementation modular and documented.