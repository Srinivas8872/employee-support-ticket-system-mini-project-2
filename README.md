# Employee Support Ticket Management System

An enterprise full-stack support ticket portal with **Real-Time SLA Tracking**, **Role-Based Access Control (RBAC)**, **AI Ticket Triage**, and **AI-Powered Knowledge-Base Semantic Search**.

---

## 1. Project Description

The system enables internal employees and support staff to create, manage, comment on, triage, and semantically search support tickets across a decoupled **FastAPI** backend (`fs-api`) and **React 19 + TypeScript** frontend (`ticket-frontend`).

SQLite remains the relational system of record for users, tickets, SLA deadlines, and comments, while **ChromaDB** stores `3072`-dimensional **Gemini (`gemini-embedding-001`)** embeddings of PII-masked resolved tickets for fast semantic similarity search.

---

## 2. Main Features

- **Ticket Lifecycle & RBAC:** Authenticated ticket creation, partial updates (`PATCH`), deletion with cascade comments, pagination, status/priority filtering, and `employee` vs `support_staff` ownership isolation.
- **SLA Tracking Engine:** Continuous UTC calendar SLA deadlines (`High: 4h`, `Medium: 24h`, `Low: 72h`), dynamic `is_overdue` evaluation on read, and `SLA MET` status on `resolved` / `closed` tickets.
- **Authentication & Hardening:** Argon2 password hashing (`pwdlib[argon2]`), stateless JWT Bearer authentication, RFC 7807 `application/problem+json` error responses, and defensive HTTP security headers.
- **AI Triage Assistance:** Structured Gemini ticket classification (`POST /api/v1/triage`) with PII masking, retries, timeout handling, and deterministic fallback.
- **AI Knowledge-Base Semantic Search (FS09 Mini-Project 2):**
  - Incremental, idempotent indexing of `resolved` tickets into persistent ChromaDB (`resolved_ticket_knowledge_base`) with automatic email/phone PII redaction (`[EMAIL_REDACTED]`, `[PHONE_REDACTED]`).
  - Authenticated semantic search API (`POST /api/v1/knowledge-base/search`) returning top matching resolved ticket IDs, masked titles, categories, priorities, and bounded `[0.0, 1.0]` similarity scores without exposing raw descriptions or PII.
  - Responsive **Knowledge Base Search** React page integrated into the application header with empty-query prevention, Enter-to-search, loading indicator, result cards with similarity percentages, empty state, and error handling.

---

## 3. Architecture Overview

```mermaid
flowchart TD
    Browser["React 19 + TypeScript Frontend (http://localhost:5173)"]
    API["FastAPI Backend (http://127.0.0.1:8000)"]
    SQLite[("SQLite DB (fs-api/tasks.db)")]
    Chroma[("ChromaDB Persistent Store (fs-api/chroma_db/)")]
    Gemini["Google Gemini API (gemini-embedding-001 / gemini-2.5-flash)"]

    Browser -->|"REST JSON + JWT Bearer Token"| API
    API -->|"SQLAlchemy 2.x + Alembic"| SQLite
    API -->|"PII-Masked Cosine Vector Search"| Chroma
    API -->|"PII-Masked Embedding & Triage Calls"| Gemini
```

### Key Project Directories
- `fs-api/` — FastAPI application, SQLAlchemy models, Alembic migrations, `routers/`, `services/`, `security/`, `scripts/`, and `tests/`.
- `ticket-frontend/` — React 19 SPA, centralized `src/services/api.ts`, pages, components, and Playwright E2E suite.
- `specs/` — Spec-Kit feature specifications, plans, tasks, and evaluation datasets (`001-sla-tracking`, `002-ai-triage`, `003-ai-knowledge-base-search`).
- `docs/` — System architecture documentation (`docs/architecture.md`).

---

## 4. Technology Stack

- **Backend:** Python `>= 3.14`, FastAPI `0.165.0`, SQLAlchemy `2.1.9`, Alembic `1.20.1`, Pydantic v2, Uvicorn `0.54.0`, `uv`
- **Vector Store & AI:** ChromaDB `>= 1.5.9`, Google GenAI SDK (`gemini-embedding-001` 3072-dim embeddings, `gemini-2.5-flash` triage/chat)
- **Frontend:** React `19.3.1`, TypeScript `6.0.3`, Vite `8.3.8`, ESLint `10.14.0`
- **Testing:** `pytest`, `pytest-cov`, `httpx`, `@playwright/test`

---

## 5. Environment Variable Configuration

> [!IMPORTANT]
> Never commit `.env` files, API keys, JWT secrets, SQLite `.db` files, or `fs-api/chroma_db/` to version control. All are excluded in `.gitignore`.

### Backend (`fs-api/.env`)
| Variable | Required | Default | Purpose |
| :--- | :---: | :--- | :--- |
| `JWT_SECRET_KEY` | Yes | — | Cryptographic secret for signing JWT access tokens (min 32 chars in production) |
| `GOOGLE_GENERATIVE_AI_API_KEY` | For live AI | `""` | Google Gemini API key for `gemini-embedding-001` & triage |
| `GEMINI_MODEL` | No | `gemini-2.5-flash` | Gemini model used for chat/triage |
| `DATABASE_URL` | No | `sqlite:///./tasks.db` | SQLAlchemy database URL override (useful for isolated demos/testing) |
| `CHROMA_DB_PATH` | No | `fs-api/chroma_db` | Persistent ChromaDB directory override |
| `ALLOWED_ORIGINS` | No | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend CORS origins |
| `ENVIRONMENT` | No | `development` | `development`, `testing`, or `production` |

### Frontend (`ticket-frontend/.env`)
See [ticket-frontend/.env.example](ticket-frontend/.env.example):
```env
VITE_API_BASE_URL=http://127.0.0.1:8000
```

---

## 6. Setup & Execution

### Backend Setup (`fs-api/`)
```powershell
cd fs-api
uv sync
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```
*(API docs available at `http://127.0.0.1:8000/docs` and `http://127.0.0.1:8000/openapi.json`.)*

### Frontend Setup (`ticket-frontend/`)
```powershell
cd ticket-frontend
npm install
npm run dev
```
*(Frontend runs at `http://localhost:5173`.)*

---

## 7. Knowledge-Base Indexing Instructions

Resolved tickets (`status = "resolved"`) in SQLite can be indexed incrementally into persistent ChromaDB (`resolved_ticket_knowledge_base`) without modifying SQLite records:

```powershell
cd fs-api

# Incremental indexing (skips unchanged tickets, prunes reopened/deleted entries)
.\.venv\Scripts\python.exe scripts/index_resolved_tickets.py

# Optional flags:
#   --force     Re-generate embeddings and upsert all resolved tickets
#   --no-prune  Keep existing ChromaDB entries without pruning ineligible IDs
```

The script outputs `Processed`, `Indexed`, `Skipped`, `Failed`, `Removed`, and `KB Count` while masking PII (`mask_ticket_pii`) before generating embeddings.

> [!NOTE]
> Local `fs-api/tasks.db` currently contains `11` tickets with `0` marked `resolved` (`9` `open`, `2` `in_progress`). Live Phase 3 & demonstration verification used an isolated SQLite backup with ticket `#1` marked `resolved` and an isolated ChromaDB path via `DATABASE_URL` and `CHROMA_DB_PATH` overrides so production storage stayed untouched.

---

## 8. Semantic Search API & UI Usage

### API (`POST /api/v1/knowledge-base/search`)
1. Authenticate via `POST /token` (OAuth2 form `username` + `password`) to obtain a Bearer JWT.
2. Send an authenticated `POST` request:
   ```json
   {
     "query": "VPN connection failing on macOS Sequoia",
     "top_k": 3
   }
   ```
3. Response (`200 OK`) returns up to `top_k` (`1–10`, default `3`) resolved matches with `ticket_id`, masked `title`, masked `category`, `priority`, and bounded `similarity_score` (`0.0–1.0`)—never raw ticket descriptions or PII.

### UI (`http://localhost:5173`)
1. Sign in or register an employee account.
2. Select **Knowledge Base Search** in the top navigation bar (`?view=knowledge-base`).
3. Enter a natural-language issue description and press **Enter** or click **Search** to view matching resolved ticket cards with similarity percentages.

---

## 9. Testing, Evaluation & Documentation

### Backend Automated Tests (`fs-api/`)
```powershell
cd fs-api
.\.venv\Scripts\python.exe -m pytest tests/test_knowledge_base.py tests/test_knowledge_base_search_api.py tests/test_knowledge_base_eval.py tests/test_auth.py tests/test_tickets.py tests/test_ticket_authorization.py -v
```

### Search Relevance & Latency Evaluation (`fs-api/`)
```powershell
cd fs-api
# Isolated live Gemini 10-query evaluation (temporary SQLite + temporary ChromaDB)
.\.venv\Scripts\python.exe scripts/eval_knowledge_base_search.py --warmup 2 --rounds 2

# Deterministic offline mocked evaluation
.\.venv\Scripts\python.exe scripts/eval_knowledge_base_search.py --mock
```

### Frontend Quality & E2E (`ticket-frontend/`)
```powershell
cd ticket-frontend
npm run build
npx playwright test tests/e2e/knowledge-base-search.spec.ts
```

### Documentation & Reports
- Final Mini-Project 2 Report: [FS09_MINI_PROJECT_2_FINAL_REPORT.md](FS09_MINI_PROJECT_2_FINAL_REPORT.md)
- Evaluation & Performance Report: [FS09_MINI_PROJECT_2_EVALUATION_REPORT.md](FS09_MINI_PROJECT_2_EVALUATION_REPORT.md)
- Architecture Reference: [docs/architecture.md](docs/architecture.md)
- SLA Submission Report: [SUBMISSION.md](SUBMISSION.md)
