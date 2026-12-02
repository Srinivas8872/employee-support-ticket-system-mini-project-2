"""Persistent ChromaDB vector store for resolved support tickets."""

import os
from pathlib import Path

import chromadb

COLLECTION_NAME = "resolved_ticket_knowledge_base"
_DEFAULT_VECTOR_STORE_PATH = Path(__file__).resolve().parents[1] / "chroma_db"
VECTOR_STORE_PATH = Path(
    os.getenv("CHROMA_DB_PATH") or _DEFAULT_VECTOR_STORE_PATH
).resolve()

_client = chromadb.PersistentClient(path=str(VECTOR_STORE_PATH))


def get_collection():
    """Get or create the resolved-ticket knowledge-base collection."""
    return _client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def upsert_ticket(
    ticket_id: int,
    document: str,
    embedding: list[float],
    metadata: dict,
) -> None:
    """Insert or update one resolved ticket in the vector store."""
    if not document.strip():
        raise ValueError("Ticket document cannot be empty.")

    if not embedding:
        raise ValueError("Ticket embedding cannot be empty.")

    safe_metadata = {
        key: value
        for key, value in metadata.items()
        if value is not None and isinstance(value, (str, int, float, bool))
    }

    safe_metadata["ticket_id"] = ticket_id
    safe_metadata["status"] = "resolved"

    get_collection().upsert(
        ids=[f"ticket-{ticket_id}"],
        documents=[document],
        embeddings=[embedding],
        metadatas=[safe_metadata],
    )


def search_similar_tickets(
    embedding: list[float],
    top_k: int = 3,
) -> list[dict]:
    """Retrieve the most semantically similar resolved tickets."""
    if not embedding:
        raise ValueError("Query embedding cannot be empty.")

    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    results = get_collection().query(
        query_embeddings=[embedding],
        n_results=top_k,
        include=["metadatas", "documents", "distances"],
    )

    matches = []

    for index, ticket_id in enumerate(results["ids"][0]):
        distance = results["distances"][0][index]
        matches.append(
            {
                "id": ticket_id,
                "document": results["documents"][0][index],
                "metadata": results["metadatas"][0][index],
                "similarity_score": max(0.0, min(1.0, 1.0 - distance)),
            }
        )

    return matches


def delete_ticket(ticket_id: int) -> None:
    """Remove a ticket from the knowledge base."""
    get_collection().delete(ids=[f"ticket-{ticket_id}"])
