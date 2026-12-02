# FS09 Mini-Project 2 – Phase 5: Search Evaluation & Performance Report

**Feature:** AI Knowledge-Base Semantic Search (`POST /api/v1/knowledge-base/search`)
**Evaluation Timestamp:** `2026-12-02 11:19:31 UTC`
**Evaluation Mode:** Live Gemini (`gemini-embedding-001`, 3072 dimensions) against isolated temporary SQLite + isolated temporary ChromaDB

---

## 1. Evaluation Methodology

To evaluate semantic retrieval relevance and end-to-end API latency without modifying production data (`fs-api/tasks.db` or `fs-api/chroma_db/`), [eval_knowledge_base_search.py](file:///f:/Seanergy.ai/AI%20Generalist%20Training/Employee-Support-Ticket-System/fs-api/scripts/eval_knowledge_base_search.py) executed the production application code in an ephemeral `tempfile.TemporaryDirectory`:

1. **Isolated Storage Setup:** Created a fresh temporary SQLite database (`eval_tickets.db`) and a fresh temporary ChromaDB `PersistentClient` (`eval_chroma_db`), wiring FastAPI's `get_db` dependency override and `vector_store._client` strictly to the temporary instances.
2. **Indexing:** Indexed all 12 synthetic resolved tickets using Phase 1's `index_resolved_tickets()`, generating real 3072-dimensional `gemini-embedding-001` vectors with PII masking preserved.
3. **Authentication:** Registered and authenticated an ephemeral evaluation user (`eval.client@example.com`) inside the isolated SQLite database and issued a real JWT Bearer token.
4. **Warm-Up vs. Measured Passes:**
   - Executed **2 warm-up** `POST /api/v1/knowledge-base/search` (`top_k=3`) requests first to warm FastAPI, ChromaDB's HNSW index, and TLS connections. Warm-up timings were recorded separately and excluded from performance statistics.
   - Executed **2 full measured rounds** across all 10 queries (`20` measured HTTP requests total) using `time.perf_counter()` around `client.post("/api/v1/knowledge-base/search", ...)`.
5. **Metrics:**
   - **Relevance Accuracy:** `relevant_queries / total_queries`, where a query is counted as relevant only if an expected `ticket_id` appears in the returned `top_k=3` results.
   - **p95 Latency:** Nearest-rank 95th percentile (`ordered[ceil(0.95 * n) - 1]`, index `18` out of `20` sorted measured durations).

---

## 2. Description of the Test Dataset

- **Real Production Data vs. Evaluation Fixture:** At evaluation time, the production SQLite database (`fs-api/tasks.db`) contained **0 resolved tickets** (`9` `open`, `2` `in_progress`), and production `fs-api/chroma_db/` contained **0 records**. Accordingly, this evaluation used a clearly separated **synthetic evaluation fixture** stored in [evaluation_dataset.json](file:///f:/Seanergy.ai/AI%20Generalist%20Training/Employee-Support-Ticket-System/specs/003-ai-knowledge-base-search/evaluation_dataset.json) (`dataset_type: "synthetic_evaluation_fixture"`) and never inserted into production storage.
- **Synthetic Corpus:** 12 resolved support tickets (`id=1..12`) covering `Network` (2), `Hardware` (3), `Software` (2), `Account` (3), and `General` (2).
- **Queries (`Q01–Q10`):** 10 natural-language queries phrased in everyday employee terms (rather than copying ticket titles verbatim) spanning all 5 categories, each paired up front with its expected relevant ticket ID and topic.

---

## 3. Ten-Query Evaluation Results Table (`top_k = 3`)

| Query ID | Category | Query | Expected Ticket | Top-3 Retrieved IDs (Top-1 Title & Score) | Top-1 Hit | Relevant Match | Round-1 Latency |
| :--- | :--- | :--- | :--- | :--- | :---: | :---: | :---: |
| **Q01** | Network | *My MacBook cannot establish a remote VPN session from home* | `#1` (macOS VPN TLS failure) | `[1, 2, 5]` — `#1` *Corporate VPN fails with TLS handshake timeout on macOS* (`0.6974`) | Yes | Yes | 604.93 ms |
| **Q02** | Network | *Laptop cannot connect to office Wi-Fi after certificate update* | `#2` (802.1X Wi-Fi cert) | `[2, 1, 8]` — `#2` *Laptop unable to join office 802.1X Wi-Fi network* (`0.8400`) | Yes | Yes | 599.31 ms |
| **Q03** | Hardware | *Two office screens keep blinking black when plugged into my hub* | `#3` (Dual monitor USB-C dock) | `[3, 10, 11]` — `#3` *External dual monitors flickering through USB-C docking station* (`0.6835`) | Yes | Yes | 577.79 ms |
| **Q04** | Hardware | *Bluetooth mouse stops responding whenever my computer wakes up* | `#4` (Wireless mouse/keyboard) | `[4, 10, 3]` — `#4` *Wireless keyboard and mouse unresponsive after sleep mode* (`0.7727`) | Yes | Yes | 655.47 ms |
| **Q05** | Software | *Chrome password autofill addon spins forever and never opens* | `#5` (Password manager extension) | `[5, 8, 6]` — `#5` *Enterprise password manager browser extension stuck loading* (`0.7266`) | Yes | Yes | 567.61 ms |
| **Q06** | Software | *Excel keeps crashing every time I open a spreadsheet with macros* | `#6` (Spreadsheet macro crash) | `[6, 5, 1]` — `#6` *Spreadsheet desktop application crashes opening large macro workbook* (`0.7574`) | Yes | Yes | 517.06 ms |
| **Q07** | Account | *I upgraded my phone and am no longer getting two-factor login prompts* | `#7` (Okta MFA on new phone) | `[7, 8, 2]` — `#7` *Okta MFA push notifications not arriving on new smartphone* (`0.7338`) | Yes | Yes | 551.29 ms |
| **Q08** | Account | *Locked out of Windows right after resetting my corporate password* | `#8` (AD lockout after reset) | `[8, 2, 5]` — `#8` *Account locked out after expired Active Directory password change* (`0.7277`) | Yes | Yes | 527.36 ms |
| **Q09** | Account | *Need read permissions to the Finance shared drive for a new analyst* | `#9` (Finance Drive permissions) | `[9, 12, 11]` — `#9` *Request access to shared Finance Drive folder and permission group* (`0.8418`) | Yes | Yes | 587.43 ms |
| **Q10** | General | *Where do incoming employees pick up laptops and set up SSO on day one?* | `#12` (IT onboarding checklist) | `[12, 2, 7]` — `#12` *New hire IT onboarding checklist and laptop pickup location* (`0.7704`) | Yes | Yes | 554.70 ms |

---

## 4. Relevance Accuracy Calculation

- **Relevant Queries Returned (within `top_k = 3`):** `10 / 10` = **100.0%**
- **Top-1 Exact Hits (expected ticket ranked #1):** `10 / 10` = **100.0%**
- **Target (`>= 7 / 10`, or `70.0%`):** **Exceeded** (`10 / 10`).

---

## 5. Average and p95 Latency

| Metric | Value | Notes |
| :--- | :--- | :--- |
| **Warm-up Requests (excluded)** | `810.08 ms`, `646.70 ms` | 2 initial requests prior to timing rounds |
| **Measured Request Count** | `20` requests (`2 rounds × 10 queries`) | Full `POST /api/v1/knowledge-base/search` HTTP lifecycle |
| **Minimum Latency** | `513.58 ms` | Fastest measured request |
| **Average Latency** | `570.31 ms` | Mean across all 20 measured requests |
| **p95 Latency (nearest-rank)** | `655.47 ms` | Target `< 1,500 ms` (**Achieved**) |
| **Maximum Latency** | `670.03 ms` | Slowest measured request |

**External API / Network Influence:**
Every measured latency above **includes live external Gemini `gemini-embedding-001` API embedding generation** over HTTPS alongside ChromaDB local cosine vector lookup and FastAPI/JWT serialization. Local ChromaDB querying adds only a small fraction of total time; end-to-end latency is governed primarily by external Google Gemini API network round-trip and model inference time, meaning network congestion or regional routing changes could raise p95 latency outside local control.

---

## 6. Test Execution Results

1. **Isolated Live Evaluation Script (`fs-api/scripts/eval_knowledge_base_search.py --warmup 2 --rounds 2`, `BypassSandbox: true`):**
   - **Exit `0`:** `12/12` indexed, `10/10 (100.0%)` relevance accuracy, `10/10` top-1 hits, `avg: 570.31 ms`, `p95: 655.47 ms`.
2. **Backend Automated Test Suite (`tests/test_knowledge_base.py`, `tests/test_knowledge_base_search_api.py`, `tests/test_knowledge_base_eval.py`, `tests/test_auth.py`, `tests/test_tickets.py`, `tests/test_ticket_authorization.py`, `BypassSandbox: true`):**
   - **77 passed, 0 failed, 1 warning in `29.30s`** (all unit/API tests mock `services.embeddings.generate_embedding` and use temporary SQLite/ChromaDB).
   - *(The single warning is ChromaDB's upstream `asyncio.iscoroutinefunction` `DeprecationWarning` on Python 3.14.)*
3. **Frontend Build & Regression Checks (`ticket-frontend`):**
   - `npm run build` (`tsc -b && vite build`): **Exit `0`**, `175` modules built cleanly in `3.01s`.
   - Previously verified at completion of Phase 4 (unchanged frontend files since): `auth.spec.ts` + `knowledge-base-search.spec.ts` → **6 passed in `32.6s`**, targeted ESLint on changed files → **0 errors**.

---

## 7. Limitations and Observations

- **Corpus Size:** Evaluation used 12 clean, well-separated synthetic resolved tickets; larger enterprise corpora with thousands of overlapping tickets may exhibit lower top-1 separation and slightly higher ChromaDB scan cost.
- **Latency Sensitivity:** Although local p95 was `655.47 ms` (well below `1.5 s`), p95 depends directly on external `generativelanguage.googleapis.com` responsiveness.
- **Sandbox Execution Context:** Running FastAPI `TestClient` (AnyIO loopback socketpair) and live Gemini HTTPS requests required `BypassSandbox: true` on Windows due to network isolation in the standard sandbox.
- **Upstream Warning:** `.venv\Lib\site-packages\chromadb\telemetry\opentelemetry\__init__.py:128` emits an upstream Python 3.14 deprecation warning for `asyncio.iscoroutinefunction`.

---

## 8. Confirmation That Production SQLite and ChromaDB Were Not Modified

- **Production ChromaDB (`fs-api/chroma_db`):** `PROD_KB_COUNT: 0` both before and after all Phase 5 evaluation and test runs.
- **Production SQLite (`fs-api/tasks.db`):**
  - Ticket, task, project, and comment counts remained identical before and after: `projects: 1`, `tasks: 7`, `tickets: 11` (`open: 9`, `in_progress: 2`, `resolved: 0`), `comments: 2`.
  - Verified `eval_users: 0` (`WHERE email LIKE 'eval.%'`), confirming the evaluation script inserted zero records into `fs-api/tasks.db`.
  - `guard_production_database` in `tests/conftest.py` passed across all pytest runs (`test_knowledge_base_eval.py` and the 77-test regression run).
  - *(Observation noted for full transparency: two non-evaluation employee rows, `id=20` and `id=21`, appeared in `tasks.db` between preflight checks via an external pre-existing `uvicorn` dev server running on port `8000`, unrelated to any Phase 5 script or test execution.)*

---

## 9. Final Acceptance Status Against Targets

| Criterion | Target | Measured Result | Status |
| :--- | :--- | :--- | :---: |
| Representative Query Set | `>= 10` queries across core categories | `10` queries spanning Network, Hardware, Software, Account, General | **PASS** |
| Retrieval Relevance Accuracy | `>= 7 / 10` (`70%`) | `10 / 10` (`100.0%`, `10/10` top-1) | **PASS** |
| Local Search Endpoint p95 Latency | `< 1.5 s` (`1,500 ms`) | `655.47 ms` (`avg: 570.31 ms` over 20 measured calls incl. Gemini API) | **PASS** |
| Production Data Isolation | Zero changes to prod SQLite/ChromaDB | `0` eval users, `0` prod KB records, `11` tickets untouched | **PASS** |
| Automated Test & Build Verification | Mocked eval/KB tests + regression pass | `77 passed` backend (`pytest`), `build` exited `0`, `6 passed` E2E | **PASS** |
