# Implementation Plan – AI Knowledge-Base Search

## 1. Architecture
The feature uses the existing FastAPI backend and React frontend.

Data flow:
1. Retrieve resolved tickets from SQLite.
2. Mask PII in ticket text.
3. Generate embeddings using Gemini gemini-embedding-001.
4. Store embeddings and metadata in ChromaDB.
5. Convert a user's search query into an embedding.
6. Search ChromaDB for the three most similar resolved tickets.
7. Return matching ticket details and similarity scores.
8. Display suggestions in React.

## 2. Backend Components
- Embedding service: Calls the Gemini embedding API.
- PII protection: Reuses existing masking utilities where appropriate.
- Vector store service: Manages ChromaDB collections and records.
- Indexing service: Indexes resolved tickets and supports updates.
- Search service: Performs semantic similarity retrieval.
- Search API: Exposes authenticated search functionality.

## 3. Vector Database Design
Collection name: resolved_ticket_knowledge_base

Record ID:
- ticket-{ticket_id}

Document:
- Masked ticket title, description, and category.

Metadata:
- ticket_id
- title
- category
- priority
- status

Embedding:
- Gemini vector with 3072 dimensions.

Only resolved tickets will be indexed.

## 4. API Design
Proposed endpoint:
GET /api/v1/tickets/{ticket_id}/similar

Behavior:
- Require existing authentication.
- Retrieve the source ticket.
- Generate an embedding from its masked text.
- Search for up to three similar resolved tickets.
- Exclude the source ticket from the results.
- Return ticket information and similarity scores.

The final route and response schema will be confirmed after inspecting existing router conventions.

## 5. Frontend Plan
- Add a similar-ticket suggestions section.
- Display up to three matching resolved tickets.
- Show ticket title, category, priority, and similarity score.
- Provide loading, empty, and error states.
- Follow existing application styling and authentication patterns.

## 6. Reliability and Security
- Never expose API keys to the frontend.
- Mask PII before sending text to Gemini.
- Avoid storing unmasked ticket descriptions in vector metadata.
- Handle API timeouts and service errors.
- Keep indexing repeatable and avoid duplicate records.
- Preserve existing SQLite records and ticket APIs.

## 7. Testing Strategy
- Unit-test embedding generation with mocked Gemini responses.
- Test PII masking.
- Test indexing of resolved tickets only.
- Test duplicate prevention and ticket updates.
- Test top-three retrieval and source-ticket exclusion.
- Test API authentication and error handling.
- Run targeted regression tests for existing ticket APIs.

## 8. Evaluation and Performance
- Prepare ten representative search queries.
- Manually judge whether returned tickets are relevant.
- Target at least seven relevant results out of ten.
- Measure endpoint response times over repeated local requests.
- Report p95 latency and target less than 1.5 seconds.

## 9. Implementation Sequence
1. Inspect existing ticket API and authentication conventions.
2. Design embedding and vector-store services.
3. Implement PII-safe embedding generation.
4. Implement resolved-ticket indexing.
5. Implement semantic search service.
6. Add authenticated search endpoint.
7. Add React suggestions UI.
8. Write automated tests.
9. Run relevance evaluation and latency measurements.
10. Document results and capture evidence.
