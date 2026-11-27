# Five Threats and Mitigations

**Application:** Employee Support Ticket Management System  
**Backend:** `F:\Seanergy.ai\AI Generalist Training\fs-api`  
**Frontend:** `F:\Seanergy.ai\AI Generalist Training\ticket-frontend`  
**Assessment Date:** 2026-11-27  

The table below outlines five realistic security threats relevant to this FastAPI-based support ticketing architecture, their potential impacts, and the concrete mitigations implemented and verified in the source code.

| No. | Threat | Potential Impact | Mitigation Implemented |
|---|---|---|---|
| 1 | **Unauthorized ticket access / IDOR** | Exposure or modification of another employee's ticket | JWT authentication, ownership checks (`ticket.user_id == current_user.id`), role-based authorization (`employee` vs `support_staff`), and immutable ticket ownership in `PATCH /api/v1/tickets/{id}`. |
| 2 | **Password theft or credential compromise** | Unauthorized account access and session takeover | Argon2id password hashing via `pwdlib[argon2]`, non-reversible password hashes stored in SQLite, and secure login verification without plaintext leaks. |
| 3 | **JWT secret compromise or weak signing key** | Forged access tokens and administrative impersonation | Environment-based secret loading (`JWT_SECRET_KEY`), strict production entropy validation (>= 32 characters), rejection of placeholder secrets, and HMAC-SHA256 signature verification with expiration (`exp`). |
| 4 | **Cross-origin abuse & clickjacking** | Unauthorized browser-based API access or UI redressing | Explicit CORS origin restriction (`ALLOWED_ORIGINS`), method/header whitelisting (disallowing wildcards in production), and defensive HTTP security headers (`X-Frame-Options: DENY`, `Content-Security-Policy`, `X-Content-Type-Options: nosniff`). |
| 5 | **Injection or malicious input** | Database tampering, XSS, or unexpected internal application errors | Pydantic v2 input validation with type constraints, SQLAlchemy 2.x parameterized ORM queries, and static application security testing (Bandit + Semgrep). |

---

### Verification Notes on Implemented Mitigations:

1. **Threat 1 (IDOR Mitigation)**:
   - Implemented in `routers/tickets.py` via `check_ticket_access(ticket, current_user)`.
   - Verified by `tests/test_ticket_authorization.py` (cross-tenant access produces HTTP 403 Forbidden; client-supplied `user_id` is ignored during creation and patch).
2. **Threat 2 (Credential Protection)**:
   - Implemented in `security/auth.py` via `PasswordHash.recommended()` (Argon2id).
   - Verified by `tests/test_auth.py` (hashes are never returned in responses and plaintext comparison is rejected).
3. **Threat 3 (Cryptographic Key Strength)**:
   - Implemented in `config.py` via production environment validator.
   - Verified by `tests/test_security_hardening.py` (`test_production_secret_validation_enforces_entropy`).
4. **Threat 4 (CORS & Browser Boundaries)**:
   - Implemented in `main.py` via ASGI middleware `add_security_headers` and `CORSMiddleware`.
   - Verified by `tests/test_security_hardening.py` (`test_http_security_headers_present_on_success_response`, `test_cors_preflight_trusted_origin_allowed`, and `test_cors_untrusted_origin_disallowed`).
5. **Threat 5 (Input Validation & Injection)**:
   - Implemented in `schemas.py` and `database.py`.
   - Verified by Bandit and Semgrep SAST scans (0 issues detected across all 12 source files).
