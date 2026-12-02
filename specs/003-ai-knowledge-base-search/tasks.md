# Development Tasks – AI Knowledge-Base Search

## Phase 1: Project Inspection
- [ ] Inspect existing ticket routes and authentication.
- [ ] Inspect existing PII masking utilities.
- [ ] Confirm ChromaDB persistent storage configuration.
- [ ] Confirm resolved-ticket retrieval logic.

## Phase 2: Embedding and Vector Storage
- [ ] Implement Gemini embedding service.
- [ ] Apply PII masking before embedding requests.
- [ ] Implement ChromaDB collection management.
- [ ] Implement resolved-ticket indexing.
- [ ] Prevent duplicate indexing and support updates.

## Phase 3: Semantic Search API
- [ ] Implement query embedding generation.
- [ ] Retrieve the top three similar tickets.
- [ ] Exclude the current ticket from suggestions.
- [ ] Add authenticated FastAPI endpoint.
- [ ] Return similarity scores and ticket metadata.

## Phase 4: Frontend
- [ ] Implement similar-ticket suggestions component.
- [ ] Display ticket details and similarity scores.
- [ ] Add loading, empty, and error states.
- [ ] Integrate with the existing ticket interface.

## Phase 5: Testing and Evaluation
- [ ] Test embedding generation.
- [ ] Test PII masking.
- [ ] Test resolved-ticket indexing.
- [ ] Test similarity search and result limits.
- [ ] Test API authentication and error handling.
- [ ] Run targeted regression tests.
- [ ] Evaluate 10 representative queries.
- [ ] Measure p95 endpoint latency.

## Phase 6: Documentation and Evidence
- [ ] Document architecture and implementation.
- [ ] Record evaluation results.
- [ ] Record measured p95 latency.
- [ ] Capture four meaningful project screenshots.
- [ ] Prepare final project report.
