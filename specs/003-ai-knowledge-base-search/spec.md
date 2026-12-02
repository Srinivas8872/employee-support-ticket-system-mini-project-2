# AI Knowledge-Base Search Feature

## 1. Overview
Build an AI-powered semantic search feature inside the existing Employee Support Ticket System. The feature recommends previously resolved tickets that are semantically similar to a user's current issue.

## 2. Objectives
- Find relevant resolved tickets using natural-language queries.
- Generate semantic embeddings using Google's Gemini embedding model.
- Store and retrieve embeddings using ChromaDB.
- Display the top three matching tickets in the React frontend.
- Evaluate search relevance and response performance.

## 3. Technology Stack
- Frontend: React
- Backend: FastAPI
- Embedding Model: gemini-embedding-001
- Vector Database: ChromaDB
- Existing Database: SQLite
- Language: Python

## 4. Functional Requirements
1. Index tickets whose status is resolved.
2. Prepare embedding text using ticket title, description, and category.
3. Mask personally identifiable information before external embedding requests.
4. Generate embeddings using Gemini.
5. Store embeddings with ticket IDs and relevant metadata in ChromaDB.
6. Accept natural-language search queries.
7. Retrieve the top three semantically similar resolved tickets.
8. Return ticket details and similarity scores through an authenticated API.
9. Display suggestions in the React interface.
10. Handle empty queries, unavailable embedding services, and empty search results safely.

## 5. Non-Functional Requirements
- Preserve existing ticket management functionality.
- Avoid exposing sensitive ticket information unnecessarily.
- Keep vector indexing separate from the existing SQLite ticket database.
- Support repeatable and idempotent indexing.
- Provide automated tests for embedding, indexing, and search.
- Measure search endpoint latency locally.

## 6. Evaluation Criteria
- Evaluate using 10 representative natural-language queries.
- Target at least 7 relevant results out of 10.
- Target p95 search response latency below 1.5 seconds locally.
- Verify that only resolved tickets are indexed.
- Verify that the top three results contain no duplicate ticket IDs.

## 7. Acceptance Criteria
- Resolved tickets can be embedded and indexed successfully.
- Similarity search returns up to three relevant resolved tickets.
- Similarity scores are displayed in the frontend.
- PII masking is applied before external embedding requests.
- Automated tests pass.
- Existing ticket functionality remains operational.
- Evaluation results and performance measurements are documented.

## 8. Scope Boundaries
- Existing SQLite ticket records remain the source of truth.
- ChromaDB stores vector representations and searchable metadata.
- The feature recommends similar tickets; it does not automatically modify or resolve tickets.
- Human support staff remain responsible for deciding which suggestions are useful.
