"""Authenticated semantic search endpoint for the resolved-ticket knowledge base."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status

from models import TicketStatus, User
from routers.auth import get_current_user
from schemas import (
    KnowledgeBaseSearchRequest,
    KnowledgeBaseSearchResponse,
    SimilarTicketMatch,
)
from security.pii import mask_pii
from services import embeddings, vector_store

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/knowledge-base",
    tags=["Knowledge Base"],
)


def _to_similar_match(match: dict) -> SimilarTicketMatch | None:
    """Validate and sanitize one vector-store match into a safe response item."""
    metadata = match.get("metadata") or {}
    if not isinstance(metadata, dict):
        return None

    raw_ticket_id = metadata.get("ticket_id")
    if raw_ticket_id is None:
        raw_id = str(match.get("id", ""))
        if raw_id.startswith("ticket-"):
            raw_ticket_id = raw_id[len("ticket-") :]

    try:
        ticket_id = int(raw_ticket_id)
    except (TypeError, ValueError):
        return None

    raw_status = str(metadata.get("status", TicketStatus.RESOLVED.value)).strip().lower()
    if raw_status and raw_status != TicketStatus.RESOLVED.value:
        return None

    raw_score = match.get("similarity_score", 0.0)
    try:
        bounded_score = max(0.0, min(1.0, round(float(raw_score), 4)))
    except (TypeError, ValueError):
        bounded_score = 0.0

    return SimilarTicketMatch(
        ticket_id=ticket_id,
        title=mask_pii(str(metadata.get("title") or "")).strip(),
        category=mask_pii(str(metadata.get("category") or "")).strip(),
        priority=str(metadata.get("priority") or "").strip().lower(),
        similarity_score=bounded_score,
    )


@router.post(
    "/search",
    response_model=KnowledgeBaseSearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Search similar resolved tickets",
    description=(
        "Converts a natural-language support query into a PII-masked Gemini embedding "
        "and retrieves up to top_k similar resolved tickets from ChromaDB."
    ),
)
def search_knowledge_base(
    payload: KnowledgeBaseSearchRequest,
    current_user: User = Depends(get_current_user),
) -> KnowledgeBaseSearchResponse:
    """Perform authenticated semantic search over indexed resolved tickets."""
    sanitized_query = mask_pii(payload.query).strip()
    if not sanitized_query:
        raise HTTPException(
            status_code=422,
            detail="Query cannot be empty.",
        )

    try:
        query_embedding = embeddings.generate_embedding(sanitized_query)
    except ValueError as exc:
        logger.warning("Invalid knowledge-base search query: %s", type(exc).__name__)
        raise HTTPException(
            status_code=422,
            detail="Invalid search query.",
        ) from exc
    except Exception as exc:
        logger.warning("Knowledge-base embedding failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI search embedding service is temporarily unavailable.",
        ) from exc

    try:
        raw_matches = vector_store.search_similar_tickets(
            embedding=query_embedding,
            top_k=payload.top_k,
        )
    except Exception as exc:
        logger.warning("Knowledge-base retrieval failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Knowledge-base search is temporarily unavailable.",
        ) from exc

    results: list[SimilarTicketMatch] = []
    seen_ticket_ids: set[int] = set()

    for raw_match in raw_matches:
        if len(results) >= payload.top_k:
            break
        item = _to_similar_match(raw_match)
        if item is None or item.ticket_id in seen_ticket_ids:
            continue
        seen_ticket_ids.add(item.ticket_id)
        results.append(item)

    return KnowledgeBaseSearchResponse(
        query=sanitized_query,
        top_k=payload.top_k,
        total_results=len(results),
        results=results,
    )
