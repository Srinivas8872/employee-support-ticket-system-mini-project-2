# FS09 Mini-Project 2 – Final Project Report: AI-Powered Knowledge-Base Search

**Project:** Employee Support Ticket System
**Feature:** AI-Powered Knowledge-Base Semantic Search (`POST /api/v1/knowledge-base/search`)
**Branch / Target Repository:** `mini-project-2` (`employee-support-ticket-system-mini-project-2.git`)
**Date:** December 2, 2026

---

## 1. Project Overview

The Employee Support Ticket Management System is an enterprise full-stack support portal combining a **FastAPI + SQLAlchemy + SQLite** backend (`fs-api`) with a **React 19 + TypeScript + Vite** frontend (`ticket-frontend`). FS09 Mini-Project 2 extends this portal with an **AI-Powered Knowledge-Base Search** capability that indexes resolved support tickets into a persistent **ChromaDB** vector store using Google's **`gemini-embedding-001`** (`3072`-dimensional embeddings) and enables authenticated users to retrieve the top matching past resolutions using natural-language queries.

---

## 2. Problem Statement

As internal support queues grow, employees and support staff often encounter recurring technical issues (such as VPN handshake failures, 802.1X Wi-Fi certificate renewals, docking-station display issues, or MFA re-enrollment). Standard keyword or status filtering only matches literal strings on active views and fails when an employee describes a symptom differently from how a resolved ticket was titled. At the same time, introducing semantic AI search must protect employee Personally Identifiable Information (PII), respect existing authentication boundaries, keep SQLite as the system of record, and avoid exposing ticket bodies or secrets.

---

## 3. Project Objectives

1. **PII-Safe Knowledge-Base Indexing:** Extract resolved tickets (`status = "resolved"`) from SQLite read-only, redact email addresses and phone numbers before embedding or storing metadata, and upsert repeatable `ticket-{id}` records into persistent ChromaDB (`resolved_ticket_knowledge_base`).
2. **Authenticated Semantic Search API:** Expose `POST /api/v1/knowledge-base/search` behind existing JWT Bearer authentication, validating queries (`1–1000` chars) and `top_k` (`1–10`, default `3`), bounding similarity scores to `[0.0, 1.0]`, omitting descriptions/PII, and returning sanitized RFC 7807 errors on failures.
3. **Accessible React Search Interface:** Integrate a responsive **Knowledge Base Search** page into the portal header navigation with distinct initial, loading, results, empty, and error states.
4. **Empirical Evaluation & Verification:** Benchmark retrieval relevance (`>= 7/10` target) across 10 representative queries and measure local endpoint p95 latency (`< 1.5 s` target) in an isolated environment without mutating production data.

---

## 4. Technology Stack

| Layer | Technology | Role in Mini-Project 2 |
| :--- | :--- | :--- |
| **Backend API** | Python 3.14, FastAPI `0.165.0`, Pydantic v2 | Authenticated search router (`POST /api/v1/knowledge-base/search`), validation, RFC 7807 error handling |
| **Relational DB** | SQLite 3, SQLAlchemy `2.1.9`, Alembic | Source of truth for `Ticket`, `User`, and `Comment` records (`status = "resolved"` filter) |
| **Embeddings** | Google GenAI (`google-genai`), `gemini-embedding-001` | Generates `3072`-dimensional semantic vectors from PII-masked text |
| **Vector Store** | ChromaDB (`chromadb >= 1.5.9`) | Persistent local vector store (`fs-api/chroma_db/`, collection `resolved_ticket_knowledge_base`, cosine distance) |
| **Privacy & Auth** | `security/pii.py`, Argon2 (`pwdlib`), PyJWT | Email/phone redaction (`[EMAIL_REDACTED]`, `[PHONE_REDACTED]`), Bearer JWT authentication |
| **Frontend SPA** | React `19.3.1`, TypeScript `6.0.3`, Vite `8.3.8` | Knowledge Base Search UI, navigation, centralized `apiRequest` client |
| **Testing** | `pytest`, `httpx`, `@playwright/test`, ESLint | Backend mocked unit/API tests, isolated live Gemini evaluation, Playwright UI E2E |

---

## 5. System Architecture

```mermaid
flowchart LR
    subgraph Client ["React Frontend (ticket-frontend)"]
        UI["KnowledgeBaseSearchPage + SimilarTicketCard"]
        Svc["knowledgeBaseService -> api.ts (JWT Bearer)"]
        UI --> Svc
    end

    subgraph Backend ["FastAPI Backend (fs-api)"]
        Auth["get_current_user (JWT)"]
        SearchRoute["POST /api/v1/knowledge-base/search"]
        KB["services/knowledge_base.py"]
        PII["security/pii.py (mask_pii / mask_ticket_pii)"]
        Embed["services/embeddings.py (gemini-embedding-001)"]
        VS["services/vector_store.py (CHROMA_DB_PATH)"]

        SearchRoute --> Auth
        SearchRoute --> PII
        SearchRoute --> Embed
        SearchRoute --> VS
        KB --> PII
        KB --> Embed
        KB --> VS
    end

    subgraph Storage ["Persistence & External AI"]
        SQLite[("SQLite Source of Truth (tasks.db)")]
        Chroma[("ChromaDB Persistent Store (resolved_ticket_knowledge_base)")]
        Gemini["Google Gemini Embedding API (3072-dim)"]
    end

    Svc -->|"JSON Request + Bearer Token"| SearchRoute
    KB -->|"Read-only status='resolved' query"| SQLite
    Embed -->|"Sanitized text only"| Gemini
    VS <-->|"Upsert / Cosine Query"| Chroma
```

---

## 6. Implementation Details

### Resolved Ticket Indexing ([fs-api/services/knowledge_base.py](fs-api/services/knowledge_base.py) & [fs-api/scripts/index_resolved_tickets.py](fs-api/scripts/index_resolved_tickets.py))
- `index_resolved_tickets(db)` queries SQLite strictly read-only for `Ticket.status == TicketStatus.RESOLVED.value` (`"resolved"`).
- `build_ticket_document_and_metadata(ticket)` constructs a document from the masked `title`, masked `category`, and masked `description` (safely omitting `Description:` when `description` is `None`/blank and skipping completely empty tickets).
- Metadata stored in ChromaDB is strictly `{ticket_id, title, category, priority, status}` (`description` is excluded from metadata).
- `_is_ticket_unchanged()` checks stored ChromaDB documents and metadata before calling `generate_embedding()`, preventing redundant API calls on incremental runs.
- Upserts use stable deterministic IDs (`ticket-{ticket_id}`) so re-indexing updates changed records without creating duplicates.
- `remove_ticket_from_knowledge_base()` and `prune_ineligible_tickets()` remove records from ChromaDB when tickets are deleted or transition away from `resolved`.
- The CLI runner (`scripts/index_resolved_tickets.py`) supports `--force` and `--no-prune` and reports `Processed`, `Indexed`, `Skipped`, `Failed`, `Removed`, and `KB Count` without exposing secrets.

### PII Masking and Privacy ([fs-api/security/pii.py](fs-api/security/pii.py))
- Reuses `mask_pii()` and `mask_ticket_pii()` on fresh string copies so email addresses and phone numbers become `[EMAIL_REDACTED]` and `[PHONE_REDACTED]` before embedding requests and inside stored ChromaDB documents/title metadata.
- `generate_embedding()` ([fs-api/services/embeddings.py](fs-api/services/embeddings.py)) also enforces `mask_pii(text).strip()` defensively.

### Gemini Embedding Generation ([fs-api/services/embeddings.py](fs-api/services/embeddings.py))
- Uses `google.genai.Client` with `EMBEDDING_MODEL = "gemini-embedding-001"`, returning `3072`-element `list[float]` vectors.
- Fails safely with `ValueError` on empty input or `RuntimeError` when the API key is missing or Gemini returns empty embeddings.

### ChromaDB Vector Storage ([fs-api/services/vector_store.py](fs-api/services/vector_store.py))
- Manages collection `resolved_ticket_knowledge_base` with `{"hnsw:space": "cosine"}` and default path `fs-api/chroma_db/`.
- Supports an optional `CHROMA_DB_PATH` environment variable override (defaulting to `fs-api/chroma_db/`) for isolated testing and clean environment separation.
- Converts cosine distance to bounded similarity scores: `max(0.0, min(1.0, 1.0 - distance))`.

### Semantic Search API ([fs-api/routers/knowledge_base.py](fs-api/routers/knowledge_base.py), [fs-api/schemas.py](fs-api/schemas.py), [fs-api/main.py](fs-api/main.py))
- Route: `POST /api/v1/knowledge-base/search`, protected by `Depends(get_current_user)`.
- `KnowledgeBaseSearchRequest` validates `1 <= len(query.strip()) <= 1000` and `1 <= top_k <= 10` (default `3`, rejecting booleans).
- `KnowledgeBaseSearchResponse` returns sanitized `query`, `top_k`, `total_results`, and deduplicated `results` of `SimilarTicketMatch` (`ticket_id`, `title`, `category`, `priority`, `similarity_score`), excluding `document` and `description`.
- Handles Gemini or ChromaDB outages with `HTTP 503` RFC 7807 Problem Details without exposing keys, file paths, or tracebacks.

### React Search Interface ([KnowledgeBaseSearchPage.tsx](ticket-frontend/src/pages/KnowledgeBaseSearchPage.tsx), [SimilarTicketCard.tsx](ticket-frontend/src/components/knowledge-base/SimilarTicketCard.tsx), [knowledgeBaseService.ts](ticket-frontend/src/services/knowledgeBaseService.ts))
- Accessible via **Knowledge Base Search** in [Header.tsx](ticket-frontend/src/components/layout/Header.tsx) (`?view=knowledge-base` synced in [App.tsx](ticket-frontend/src/App.tsx)).
- Reuses `api.post()` from [api.ts](ticket-frontend/src/services/api.ts), automatically attaching `Authorization: Bearer <token>` and dispatching `auth:unauthorized` on `401`.
- Implements `<search>` + `<form>` with Enter-to-submit, empty-query validation alert, loading spinner, `"0 results found"` empty state, retryable error alert, and responsive result cards formatting similarity scores as percentages (e.g., `90.8% match`).

---

## 7. Search Workflow

1. Authenticated user navigates to **Knowledge Base Search** (`?view=knowledge-base`), enters a natural-language query, and presses **Enter** or clicks **Search**.
2. Frontend validates non-empty trimmed input; `knowledgeBaseService.searchKnowledgeBase()` sends `POST /api/v1/knowledge-base/search` with `{ query, top_k: 3 }` and the Bearer JWT via `api.ts`.
3. Backend verifies JWT (`get_current_user`), validates schema constraints (`422` if invalid), applies `mask_pii()`, and requests a `3072`-dim query vector from `gemini-embedding-001`.
4. `vector_store.search_similar_tickets()` queries ChromaDB's `resolved_ticket_knowledge_base` collection for the top `3` nearest neighbors.
5. Backend deduplicates by `ticket_id`, clamps similarity scores to `[0.0, 1.0]`, masks metadata fields, and returns `KnowledgeBaseSearchResponse` (`HTTP 200`).
6. React displays `Showing N results` and renders `SimilarTicketCard` items showing `#ticket_id`, `title`, `category`, `priority`, and `similarity_score` percentage.

---

## 8. Evaluation Methodology

Because the production database (`fs-api/tasks.db`) contained **0 resolved tickets**, retrieval evaluation was conducted strictly in an isolated temporary environment via [fs-api/scripts/eval_knowledge_base_search.py](fs-api/scripts/eval_knowledge_base_search.py) using the synthetic fixture [specs/003-ai-knowledge-base-search/evaluation_dataset.json](specs/003-ai-knowledge-base-search/evaluation_dataset.json):
- **Dataset:** `12` synthetic resolved tickets (`Network`, `Hardware`, `Software`, `Account`, `General`) indexed with real Gemini `gemini-embedding-001` vectors into an ephemeral `PersistentClient`.
- **Queries:** `10` natural-language queries (`Q01–Q10`) written in everyday symptom language (no verbatim title copying).
- **Execution:** `2` warm-up requests (excluded from statistics), followed by `2` measured rounds across all `10` queries (`20` measured `POST /api/v1/knowledge-base/search` calls via authenticated `TestClient`).

---

## 9. Evaluation Results

- **Evaluation Mode:** Isolated Live Gemini (`2026-12-02 11:19:31 UTC`)
- **Synthetic Tickets Indexed:** `12 / 12`
- **Queries Evaluated:** `10`
- **Relevance Accuracy (Expected ticket within `top_k = 3`):** **`10 / 10` (`100.0%`)** — Target `>= 7 / 10` (**Met**)
- **Top-1 Exact Hits (Expected ticket ranked #1):** **`10 / 10` (`100.0%`)**

| Query ID | Category | Expected Ticket | Retrieved Top-3 IDs | Top-1 Score | Top-1 Hit | Round-1 Latency |
| :--- | :--- | :---: | :--- | :---: | :---: | :---: |
| `Q01` | Network | `#1` | `[1, 2, 5]` | `0.6974` | Yes | `604.93 ms` |
| `Q02` | Network | `#2` | `[2, 1, 8]` | `0.8400` | Yes | `599.31 ms` |
| `Q03` | Hardware | `#3` | `[3, 10, 11]` | `0.6835` | Yes | `577.79 ms` |
| `Q04` | Hardware | `#4` | `[4, 10, 3]` | `0.7727` | Yes | `655.47 ms` |
| `Q05` | Software | `#5` | `[5, 8, 6]` | `0.7266` | Yes | `567.61 ms` |
| `Q06` | Software | `#6` | `[6, 5, 1]` | `0.7574` | Yes | `517.06 ms` |
| `Q07` | Account | `#7` | `[7, 8, 2]` | `0.7338` | Yes | `551.29 ms` |
| `Q08` | Account | `#8` | `[8, 2, 5]` | `0.7277` | Yes | `527.36 ms` |
| `Q09` | Account | `#9` | `[9, 12, 11]` | `0.8418` | Yes | `587.43 ms` |
| `Q10` | General | `#12` | `[12, 2, 7]` | `0.7704` | Yes | `554.70 ms` |

*(Full query text and per-result details are recorded in [FS09_MINI_PROJECT_2_EVALUATION_REPORT.md](FS09_MINI_PROJECT_2_EVALUATION_REPORT.md).)*

---

## 10. Performance Analysis

- **Warm-Up Runs (Excluded):** `810.08 ms`, `646.70 ms`
- **Measured Requests (`n = 20`):**
  - **Minimum Latency:** `513.58 ms`
  - **Average Latency:** `570.31 ms`
  - **p95 Latency (nearest-rank):** `655.47 ms` (Target `< 1,500 ms` — **Met**)
  - **Maximum Latency:** `670.03 ms`
- **Analysis:** Every measured request **includes live external Gemini `gemini-embedding-001` API embedding generation over HTTPS** plus local ChromaDB cosine retrieval and FastAPI/JWT overhead. External API network round-trip latency dominates total request duration, while local vector retrieval adds minimal overhead.

---

## 11. Security and Data Privacy

- **Authentication & Access Control:** `POST /api/v1/knowledge-base/search` requires a valid JWT Bearer token (`get_current_user`), returning `HTTP 401` when missing or invalid without modifying existing ticket RBAC (`check_ticket_access`).
- **PII Protection:** Both indexed documents/titles and incoming search queries pass through `mask_pii()` / `mask_ticket_pii()`, removing emails and phone numbers before external Gemini requests and inside ChromaDB records.
- **Data Minimization:** Full SQLite ticket rows, descriptions, and vector `document` bodies are never returned by the search endpoint.
- **Sanitized Failures & Secret Hygiene:** Outages return `HTTP 503` Problem Details without stack traces, API keys, or filesystem paths; `.gitignore` excludes `.env`, `*.db`, and `fs-api/chroma_db/`.

---

## 12. Testing and Verification

Results below distinguish mocked automated tests, isolated live Gemini evaluation, and live isolated API/UI verification:

| Verification Type | Scope & Isolation | Observed Result |
| :--- | :--- | :--- |
| **Mocked Backend Suite (`pytest`)** | [test_knowledge_base.py](fs-api/tests/test_knowledge_base.py), [test_knowledge_base_search_api.py](fs-api/tests/test_knowledge_base_search_api.py), [test_knowledge_base_eval.py](fs-api/tests/test_knowledge_base_eval.py), `test_auth.py`, `test_tickets.py`, `test_ticket_authorization.py` (mocked Gemini embeddings + temp DB/ChromaDB) | **77 passed, 0 failed** (`29.30s`, `BypassSandbox: true`) |
| **Mocked Frontend KB E2E (`Playwright`)** | [knowledge-base-search.spec.ts](ticket-frontend/tests/e2e/knowledge-base-search.spec.ts) against isolated test server (`e2e_test.db`) with mocked search route | **1 passed** (`5.2s` standalone) |
| **Combined Auth + KB E2E (`Playwright`)** | `auth.spec.ts` + `knowledge-base-search.spec.ts` | **6 passed, 0 failed** (`32.6s`) |
| **Frontend Static Checks** | `npm run build` (`tsc -b && vite build`) & targeted ESLint on all 10 created/modified files | **Build succeeded** (`175` modules); **Targeted ESLint: 0 errors, 0 warnings** |
| **Isolated Live Gemini Evaluation** | `eval_knowledge_base_search.py` (`12` synthetic tickets, `10` queries, `2` warm-ups, `20` measured calls, real Gemini API) | **12/12 indexed**, **10/10 (100%) relevance**, **p95: 655.47 ms** |
| **Live Authenticated API & UI Demonstration** | Single Uvicorn (`http://127.0.0.1:8000`) + Vite (`http://localhost:5173`) bound to Phase 3 isolated copy (`1` resolved ticket `ticket-1`, real Gemini query `"VPN connection failing on macOS Sequoia"`) | **HTTP 200**, `total_results: 1`, `#1` *VPN Connection Fails on macOS Sequoia*, **`similarity_score: 0.9075`** (`90.8% match` rendered in React) |

---

## 13. Challenges Faced and Solutions

1. **Zero Resolved Tickets in Production SQLite (`fs-api/tasks.db`):** Production `tasks.db` contains `11` tickets (`9` `open`, `2` `in_progress`, `0` `resolved`), leaving production `fs-api/chroma_db/` at `0` records. **Solution:** Created an isolated SQLite backup (`sqlite3.Connection.backup`) outside the repository (`phase3_isolated/isolated_tasks.db`), marked ticket `#1` `resolved` strictly inside the copy, and verified real `gemini-embedding-001` indexing and live search without altering production `tasks.db`.
2. **Hardcoded ChromaDB Path & Duplicate Port `8000` Listeners:** `vector_store.py` originally hardcoded `fs-api/chroma_db/`, and during browser testing two separate Uvicorn instances listened on `127.0.0.1:8000` (with the older instance reading empty production storage). **Solution:** Added optional `CHROMA_DB_PATH` environment override in `vector_store.py`, terminated the stale Uvicorn process trees cleanly, and started a single Uvicorn instance on port `8000` pointed at the isolated DB and ChromaDB.
3. **Email Validation & Windows Test Isolation:** `email-validator` rejected `.local` synthetic domains (`422`), and Windows network-sandbox isolation blocked `TestClient` loopback `socketpair` initialization. **Solution:** Standardized synthetic evaluation accounts on `@example.com`, added `ignore_cleanup_errors=True` for Windows ChromaDB temp directory cleanup, and verified network/browser test runs with `BypassSandbox: true`.

---

## 14. Limitations

- **Production Database State:** `fs-api/tasks.db` has `11` tickets and **`0` resolved tickets**; production `fs-api/chroma_db/` therefore remains unpopulated (`0` records), and the live end-to-end demonstration uses the verified isolated environment copy.
- **Synthetic Evaluation Scale:** The 10-query benchmark evaluates `12` synthetic resolved tickets; larger production ticket volumes with near-duplicate issues may yield lower top-1 separation.
- **External Network Dependency:** Search latency and availability depend on `generativelanguage.googleapis.com` responsiveness and quota.
- **Pre-Existing Tooling Notes:** Upstream `chromadb` emits one `asyncio.iscoroutinefunction` `DeprecationWarning` on Python 3.14; repo-wide `npm run lint` (`eslint .`) still reports 2 pre-existing `preserve-caught-error` errors in untouched `ticket-frontend/src/services/aiService.ts` (lines `93` and `201`).

---

## 15. Future Enhancements

1. **Automatic Lifecycle Hooks:** Trigger background ChromaDB upserts/deletions directly from `PATCH /api/v1/tickets/{id}` and `DELETE /api/v1/tickets/{id}` when ticket status enters or leaves `resolved`.
2. **Inline Ticket Creation Suggestions:** Embed similar-ticket lookups inside `CreateTicketForm` / `TicketDetailPage` (`specs/003-ai-knowledge-base-search/plan.md` follow-up) and optionally index anonymized resolution comments.
3. **Configurable Result Count & Query Telemetry:** Expose optional `top_k` selector (`1–10`) in UI and add local latency/cache metrics for repeated identical queries.

---

## 16. Conclusion

FS09 Mini-Project 2 cleanly integrates PII-masked resolved-ticket indexing, persistent ChromaDB storage, authenticated semantic search, and an accessible React Knowledge Base Search interface while keeping SQLite and existing ticket/SLA/RBAC workflows intact. All functional, security, relevance (`10/10`), and latency (`p95 = 655.47 ms < 1,500 ms`) acceptance criteria have been verified across mocked test suites (`77` backend tests, `6` E2E tests), isolated live Gemini evaluation, and live isolated API/UI demonstration.
