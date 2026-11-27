# Day 12 – Final Security Report: Employee Support Ticket System

**Project:** Employee Support Ticket Management System  
- **Backend:** `F:\Seanergy.ai\AI Generalist Training\fs-api`  
- **Frontend:** `F:\Seanergy.ai\AI Generalist Training\ticket-frontend`  
- **Activity:** Day 12 – FS04 Practical Lab: Batch 7 (Final Security Verification, Threat List & Submission Report)  
- **Date:** 2026-11-27  

---

## 1. Project and Activity Details

This report provides the final security verification, static code analysis comparison, dependency audit results, and mitigation verification for the Employee Support Ticket Management System. The application consists of a FastAPI backend (Python 3.14, SQLAlchemy 2.x, SQLite, Pydantic v2, PyJWT, Argon2id) and a React + Vite + TypeScript frontend.

---

## 2. Authentication Implementation

- **Registration (`POST /auth/register`)**: Open to employee registration; persists user with default role `employee`. Automatically prevents external creation of privileged `support_staff` users via the public endpoint.
- **Token Acquisition (`POST /token`)**: Implements OAuth2 Password flow; validates user existence, verifies submitted password against Argon2id hash, and generates a signed JWT bearer token.
- **Dependency (`get_current_user`)**: Validates `Authorization: Bearer <token>`, decodes claims (`sub`), validates integer ID format and expiration, and fetches the corresponding `User` record from SQLite. Rejects missing, malformed, or expired tokens with HTTP 401 Unauthorized and `WWW-Authenticate: Bearer`.

---

## 3. Password Hashing and JWT Security

- **Password Hashing**: Implemented in `security/auth.py` using `pwdlib.PasswordHash.recommended()` (Argon2id). Passwords are never stored in plaintext and never leaked in API response schemas.
- **JWT Signing**: Uses HMAC-SHA256 (`HS256`). Tokens include issued-at (`iat`) and expiration (`exp`) claims configured via `ACCESS_TOKEN_EXPIRE_MINUTES` (default: 30 minutes).
- **Subject Validation**: Subject claims strictly encode user identity (`sub: "<user_id>"`).

---

## 4. Role-Based Authorization Rules

Two distinct server-side roles are defined in `models.UserRole`:
1. **`employee`**:
   - Ticket listing (`GET /api/v1/tickets`) automatically filters results to `Ticket.user_id == current_user.id`.
   - Ticket retrieval, update, deletion, comment posting, and comment viewing are restricted strictly to tickets owned by the employee (`check_ticket_access`). Cross-tenant access attempts return HTTP 403 Forbidden.
2. **`support_staff`**:
   - Granted administrative privileges to view all employee tickets across tenants.
   - Can update ticket status (`open` -> `in_progress` -> `resolved` -> `closed`), adjust priority, post investigation comments, and delete resolved tickets.
3. **Invalid / Unexpected Roles**:
   - Fall back safely to deny-by-default access (HTTP 403 Forbidden).

---

## 5. Ticket Ownership and Comment Protection

- **Creation Spoofing Prevention**: `TicketCreate` and `CommentCreate` ignore any client-supplied `user_id`; ownership and authorship are assigned strictly on the server from `current_user.id`.
- **Immutability of Ownership**: `PATCH /api/v1/tickets/{id}` explicitly strips `user_id` from the update dictionary (`update_data.pop("user_id", None)`), ensuring ticket ownership cannot be changed after creation.
- **Comment Access Parity**: Comments inherit the access permissions of their parent ticket. Unauthorized employees cannot read or post comments to another employee's ticket.

---

## 6. HTTP Security Headers and CORS Restrictions

- **HTTP Security Headers Middleware**:
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - `Referrer-Policy: strict-origin-when-cross-origin`
  - `X-XSS-Protection: 0`
  - `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'`
- **CORS Hardening**:
  - `allow_origins`: Configurable via `ALLOWED_ORIGINS` (defaults locally to `http://localhost:5173,http://127.0.0.1:5173`). Wildcard `*` is strictly disallowed in production.
  - `allow_methods`: Explicitly restricted to `["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]`.
  - `allow_headers`: Explicitly restricted to `["Authorization", "Content-Type", "Accept"]`.
  - `max_age`: 600 seconds.

---

## 7. Production Secret Validation

- `config.py` distinguishes between `development`, `testing`, and `production` modes (`ENVIRONMENT`).
- In `production`:
  - Enforces minimum secret length of 32 characters for `JWT_SECRET_KEY`.
  - Rejects common default or placeholder secrets (`"secret"`, `"supersecret"`, `"changeme"`, etc.).
  - Rejects wildcard CORS configurations.
  - Halts server startup with a descriptive `RuntimeError` rather than starting insecurely.

---

## 8. Automated Security Test Coverage

Automated regression and security suites contain **89 passing tests**:
- `tests/test_ticket_authorization.py` (11 tests): Authentication checks, employee cross-tenant isolation (403), support staff full access, spoofing prevention, immutable ownership, 404 edge cases, and unexpected-role denial.
- `tests/test_security_hardening.py` (6 tests): HTTP security headers on 200/401/404, CORS preflight allowed/denied origins, production secret entropy enforcement, and CORS wildcard rejection.
- `tests/test_auth.py` (5 tests): Password hashing, registration duplicate rejection, public role tampering protection, token generation, wrong password 401.
- `tests/test_tickets.py` (26 tests): Ticket CRUD, filtering, pagination, and status defaults with Bearer token authentication.
- `tests/test_comments.py` (9 tests): Comment CRUD, validation, 401 unauthorized test, and cascade deletion.
- `tests/test_tasks.py`, `tests/test_task_authorization.py`, `tests/test_users.py`, `tests/test_api_regression.py` (32 tests): Preserved baseline task, user, and legacy endpoint regression tests.

---

## 9. Batch 5 versus Batch 7 Scan Comparison

### Static Application Security Testing (SAST)

| Scanner | Batch 5 Baseline | Batch 7 Final | Diff / Status |
|---|---|---|---|
| **Bandit** | 0 issues (13 files, 975 LOC) | 0 issues (13 files, 975 LOC) | **Unchanged (0 issues)** |
| **Semgrep** | 0 issues (200 rules, 12 files) | 0 issues (200 rules, 12 files) | **Unchanged (0 issues)** |

*Observation*: Remediation changes in `main.py` (security headers middleware, CORS restriction) and `config.py` (environment validation) introduced no new security warnings, regressions, or code defects.

---

## 10. Python and Frontend Dependency Audit Results

### Software Composition Analysis (SCA)

| Ecosystem / Tool | Batch 5 Baseline | Batch 7 Final | Diff / Status |
|---|---|---|---|
| **Python (`pip-audit`)** | 0 vulnerabilities (38 packages) | 0 vulnerabilities (38 packages) | **Unchanged (0 vulnerabilities)** |
| **Frontend (`npm audit`)** | 0 vulnerabilities (193 packages) | 0 vulnerabilities (193 packages) | **Unchanged (0 vulnerabilities)** |

*Observation*: All resolved packages in `uv.lock` and `package-lock.json` have zero known vulnerabilities reported in public CVE/GHSA advisory databases.

---

## 11. Five Threats and Mitigations Summary

1. **Unauthorized ticket access / IDOR**: Mitigated by JWT authentication, server-side ownership checks (`ticket.user_id == current_user.id`), and role-based access control.
2. **Password theft or credential compromise**: Mitigated by Argon2id password hashing and non-reversible storage.
3. **JWT secret compromise or weak signing key**: Mitigated by environment secret loading and production entropy validation (>= 32 characters).
4. **Cross-origin abuse & clickjacking**: Mitigated by restricted CORS configuration and HTTP security headers (`X-Frame-Options: DENY`, `Content-Security-Policy`).
5. **Injection or malicious input**: Mitigated by Pydantic v2 input schemas, SQLAlchemy 2.x parameterized queries, and SAST scanning.

*(Full threat table saved to `security-threat-list.md`)*

---

## 12. Remaining Warnings, Limitations, or Known Risks

1. **Starlette Deprecation Notice**:
   - `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.`
   - Pinned dependencies were preserved to maintain system stability and avoid unvetted package updates.
2. **Application Security Boundary**:
   - Static scanners and dependency tools confirm that **no known CVEs or static vulnerabilities were detected**.
   - This does not constitute mathematical proof of complete immunity from unknown zero-day vulnerabilities or deployment-level misconfigurations (e.g. TLS certificate issues or reverse proxy bugs). Production deployment requires HTTPS termination and rate limiting.

---

## 13. Final Conclusion

The Employee Support Ticket System has successfully completed all security audits, role-based authorization verifications, and hardening measures. The implementation adheres to OWASP guidelines: passwords are securely hashed with Argon2id, API endpoints enforce JWT authentication and tenant isolation, client-side identity spoofing is eliminated, defensive HTTP headers and restricted CORS policies are active, and 89 automated tests pass with 100% success.
