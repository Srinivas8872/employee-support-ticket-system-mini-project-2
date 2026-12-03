"""Knowledge-base indexing service for resolved support tickets."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy.orm import Session

from models import Ticket, TicketStatus
from security.pii import mask_pii, mask_ticket_pii
from services import embeddings, vector_store

logger = logging.getLogger(__name__)

TICKET_ID_PREFIX = "ticket-"


@dataclass(frozen=True)
class IndexingSummary:
    """Counts summarizing a resolved-ticket knowledge-base indexing run."""

    processed: int = 0
    indexed: int = 0
    skipped: int = 0
    failed: int = 0
    removed: int = 0


def _enum_value(value: Any) -> str:
    """Extract the plain string value from an enum or raw scalar."""
    if value is None:
        return ""
    return str(value.value if hasattr(value, "value") else value).strip()


def _ticket_vector_id(ticket_id: int) -> str:
    """Return the stable ChromaDB document ID for a ticket."""
    return f"{TICKET_ID_PREFIX}{ticket_id}"


def _extract_ticket_id(vector_id: str) -> int | None:
    """Parse a numeric ticket ID from a ChromaDB record ID."""
    if not vector_id.startswith(TICKET_ID_PREFIX):
        return None
    suffix = vector_id[len(TICKET_ID_PREFIX) :]
    try:
        return int(suffix)
    except ValueError:
        return None


def is_ticket_eligible(ticket: Ticket) -> bool:
    """Return True when a ticket has resolved status and is eligible for indexing."""
    return _enum_value(ticket.status).lower() == TicketStatus.RESOLVED.value


def build_ticket_document_and_metadata(
    ticket: Ticket,
) -> tuple[str, dict[str, str | int]]:
    """Build a PII-masked ChromaDB document and safe metadata for a ticket."""
    masked_title, masked_description = mask_ticket_pii(
        ticket.title or "",
        ticket.description,
    )
    clean_title = masked_title.strip()
    clean_description = masked_description.strip()
    clean_category = mask_pii(_enum_value(ticket.category)).strip()
    clean_priority = _enum_value(ticket.priority).lower()
    clean_status = _enum_value(ticket.status).lower()

    if not clean_title and not clean_description:
        return "", {}

    sections: list[str] = []
    if clean_title:
        sections.append(f"Title: {clean_title}")
    if clean_category:
        sections.append(f"Category: {clean_category}")
    if clean_description:
        sections.append(f"Description: {clean_description}")

    document = "\n".join(sections)
    metadata: dict[str, str | int] = {
        "ticket_id": ticket.id,
        "title": clean_title,
        "category": clean_category,
        "priority": clean_priority,
        "status": clean_status,
    }
    return document, metadata


def _is_ticket_unchanged(
    ticket_id: int,
    document: str,
    metadata: dict[str, str | int],
) -> bool:
    """Check whether ChromaDB already stores the exact same document and metadata."""
    try:
        existing = vector_store.get_collection().get(
            ids=[_ticket_vector_id(ticket_id)],
            include=["documents", "metadatas"],
        )
    except Exception:
        return False

    ids = existing.get("ids") or []
    documents = existing.get("documents") or []
    metadatas = existing.get("metadatas") or []
    if not ids or not documents or not metadatas:
        return False

    if documents[0] != document:
        return False

    stored_metadata = metadatas[0] or {}
    return all(stored_metadata.get(key) == value for key, value in metadata.items())


def remove_ticket_from_knowledge_base(ticket_id: int) -> bool:
    """Remove a single ticket from ChromaDB if present; return True when deleted."""
    existing = vector_store.get_collection().get(
        ids=[_ticket_vector_id(ticket_id)],
        include=[],
    )
    if not (existing.get("ids") or []):
        return False

    vector_store.delete_ticket(ticket_id)
    return True


def prune_ineligible_tickets(db: Session) -> int:
    """Remove any ChromaDB tickets that are missing or no longer resolved in SQLite."""
    eligible_ids = {
        row[0]
        for row in db.query(Ticket.id)
        .filter(Ticket.status == TicketStatus.RESOLVED.value)
        .all()
    }
    stored = vector_store.get_collection().get(include=[])
    stored_ids = stored.get("ids") or []

    removed_count = 0
    for vector_id in stored_ids:
        ticket_id = _extract_ticket_id(vector_id)
        if ticket_id is None or ticket_id not in eligible_ids:
            if ticket_id is not None:
                vector_store.delete_ticket(ticket_id)
            else:
                vector_store.get_collection().delete(ids=[vector_id])
            removed_count += 1

    return removed_count


def index_ticket(
    ticket: Ticket,
    *,
    skip_unchanged: bool = True,
    remove_if_ineligible: bool = True,
) -> Literal["indexed", "skipped", "removed", "failed"]:
    """Index one ticket if resolved and changed; skip or prune if ineligible."""
    if not is_ticket_eligible(ticket):
        if remove_if_ineligible and remove_ticket_from_knowledge_base(ticket.id):
            return "removed"
        return "skipped"

    document, metadata = build_ticket_document_and_metadata(ticket)
    if not document:
        return "skipped"

    if skip_unchanged and _is_ticket_unchanged(ticket.id, document, metadata):
        return "skipped"

    try:
        embedding = embeddings.generate_embedding(document)
        vector_store.upsert_ticket(
            ticket_id=ticket.id,
            document=document,
            embedding=embedding,
            metadata=metadata,
        )
        return "indexed"
    except Exception as exc:
        logger.warning(
            "Failed to index ticket %s into knowledge base: %s",
            ticket.id,
            type(exc).__name__,
        )
        return "failed"


def index_resolved_tickets(
    db: Session,
    *,
    skip_unchanged: bool = True,
    prune_ineligible: bool = True,
) -> IndexingSummary:
    """Index all resolved tickets from SQLite into ChromaDB without mutating SQLite."""
    resolved_tickets = (
        db.query(Ticket)
        .filter(Ticket.status == TicketStatus.RESOLVED.value)
        .order_by(Ticket.id.asc())
        .all()
    )

    processed = 0
    indexed = 0
    skipped = 0
    failed = 0

    for ticket in resolved_tickets:
        processed += 1
        outcome = index_ticket(
            ticket,
            skip_unchanged=skip_unchanged,
            remove_if_ineligible=False,
        )
        if outcome == "indexed":
            indexed += 1
        elif outcome == "skipped":
            skipped += 1
        elif outcome == "failed":
            failed += 1

    removed = prune_ineligible_tickets(db) if prune_ineligible else 0

    return IndexingSummary(
        processed=processed,
        indexed=indexed,
        skipped=skipped,
        failed=failed,
        removed=removed,
    )
