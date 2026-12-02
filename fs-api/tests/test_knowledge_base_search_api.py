"""Tests for POST /api/v1/knowledge-base/search semantic search endpoint."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import chromadb
import pytest

from models import Ticket, TicketPriority, TicketStatus, User, UserRole
from services import vector_store
from services.knowledge_base import index_resolved_tickets


def _semantic_mock_embedding(text: str) -> list[float]:
    """Produce deterministic 3072-d vectors grouping related support topics cleanly."""
    lowered = text.lower()
    if "wi-fi" in lowered or "wifi" in lowered or "wireless" in lowered:
        base = [1.0, 0.1, 0.0, 0.0]
    elif "vpn" in lowered or "tunnel" in lowered:
        base = [0.2, 1.0, 0.0, 0.0]
    elif "password" in lowered or "mfa" in lowered or "okta" in lowered:
        base = [0.0, 0.0, 1.0, 0.0]
    else:
        base = [0.0, 0.0, 0.1, 1.0]
    return base + [0.0] * 3068


@pytest.fixture
def isolated_vector_store(tmp_path, monkeypatch):
    """Isolate ChromaDB storage per test inside a temporary directory."""
    test_client = chromadb.PersistentClient(path=str(tmp_path / "chroma_db"))
    monkeypatch.setattr(vector_store, "_client", test_client)
    return test_client


def _register_and_login(
    client,
    *,
    email: str = "search_user@example.com",
    name: str = "Search User",
    password: str = "Password123!",
) -> tuple[int, dict[str, str]]:
    reg_res = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg_res.status_code == 201
    user_id = reg_res.json()["id"]

    token_res = client.post(
        "/token",
        data={"username": email, "password": password},
    )
    assert token_res.status_code == 200
    token = token_res.json()["access_token"]
    return user_id, {"Authorization": f"Bearer {token}"}


def _seed_resolved_tickets(db_session, user_id: int, specs: list[dict]) -> list[Ticket]:
    now = datetime.now(timezone.utc)
    created: list[Ticket] = []
    for spec in specs:
        ticket = Ticket(
            title=spec["title"],
            description=spec.get("description"),
            category=spec.get("category", "Network"),
            priority=spec.get("priority", TicketPriority.MEDIUM.value),
            status=spec.get("status", TicketStatus.RESOLVED.value),
            user_id=user_id,
            created_at=now,
            updated_at=now,
            sla_deadline=now + timedelta(hours=24),
        )
        db_session.add(ticket)
        created.append(ticket)
    db_session.commit()
    for ticket in created:
        db_session.refresh(ticket)
    return created


def test_successful_semantic_search_and_response_fields(
    client, db_session, isolated_vector_store
):
    """Authenticated user gets top relevant resolved tickets with expected fields."""
    user_id, headers = _register_and_login(client, email="kb_success@example.com")
    tickets = _seed_resolved_tickets(
        db_session,
        user_id,
        [
            {
                "title": "Laptop Wi-Fi certificate renewal resolved",
                "description": "Reissued 802.1X Wi-Fi profile on corporate laptop.",
                "category": "Network",
                "priority": TicketPriority.HIGH.value,
            },
            {
                "title": "VPN split tunnel failure",
                "description": "Updated WireGuard gateway DNS rules.",
                "category": "Network",
                "priority": TicketPriority.MEDIUM.value,
            },
            {
                "title": "Okta MFA token reset",
                "description": "Reset enrolled push device.",
                "category": "Account",
                "priority": TicketPriority.LOW.value,
            },
        ],
    )

    with patch("services.embeddings.generate_embedding", side_effect=_semantic_mock_embedding):
        index_resolved_tickets(db_session)
        response = client.post(
            "/api/v1/knowledge-base/search",
            headers=headers,
            json={"query": "Laptop cannot connect to office Wi-Fi", "top_k": 3},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["query"] == "Laptop cannot connect to office Wi-Fi"
    assert data["top_k"] == 3
    assert data["total_results"] == 3
    assert len(data["results"]) == 3

    first = data["results"][0]
    assert set(first.keys()) == {
        "ticket_id",
        "title",
        "category",
        "priority",
        "similarity_score",
    }
    assert first["ticket_id"] == tickets[0].id
    assert first["title"] == "Laptop Wi-Fi certificate renewal resolved"
    assert first["category"] == "Network"
    assert first["priority"] == "high"
    assert 0.0 <= first["similarity_score"] <= 1.0
    assert first["similarity_score"] >= data["results"][1]["similarity_score"]


@pytest.mark.parametrize(
    "bad_query",
    ["", "   ", "a" * 1001],
)
def test_empty_or_oversized_query_rejected_with_422(client, bad_query):
    """Empty, whitespace, and oversized search queries are rejected cleanly."""
    _, headers = _register_and_login(client, email="kb_query_val@example.com")
    with patch("services.embeddings.generate_embedding") as mock_embed:
        response = client.post(
            "/api/v1/knowledge-base/search",
            headers=headers,
            json={"query": bad_query, "top_k": 3},
        )

    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
    mock_embed.assert_not_called()


@pytest.mark.parametrize("bad_top_k", [0, -1, 11, 100, True, "abc"])
def test_invalid_top_k_rejected_with_422(client, bad_top_k):
    """top_k values outside [1, 10] or non-integer values return HTTP 422."""
    _, headers = _register_and_login(client, email="kb_topk_val@example.com")
    with patch("services.embeddings.generate_embedding") as mock_embed:
        response = client.post(
            "/api/v1/knowledge-base/search",
            headers=headers,
            json={"query": "Office Wi-Fi drops frequently", "top_k": bad_top_k},
        )

    assert response.status_code == 422
    mock_embed.assert_not_called()


def test_unauthenticated_access_returns_401(client):
    """Requests without a valid JWT Bearer token are denied with HTTP 401."""
    res_no_auth = client.post(
        "/api/v1/knowledge-base/search",
        json={"query": "Cannot connect to Wi-Fi"},
    )
    assert res_no_auth.status_code == 401

    res_bad_auth = client.post(
        "/api/v1/knowledge-base/search",
        headers={"Authorization": "Bearer invalid.jwt.token"},
        json={"query": "Cannot connect to Wi-Fi"},
    )
    assert res_bad_auth.status_code == 401


def test_empty_knowledge_base_returns_empty_results(client, isolated_vector_store):
    """Searching an empty knowledge base returns HTTP 200 with zero matches."""
    _, headers = _register_and_login(client, email="kb_empty@example.com")

    with patch("services.embeddings.generate_embedding", side_effect=_semantic_mock_embedding):
        response = client.post(
            "/api/v1/knowledge-base/search",
            headers=headers,
            json={"query": "Laptop cannot connect to office Wi-Fi"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["top_k"] == 3
    assert data["total_results"] == 0
    assert data["results"] == []


def test_top_three_limit_and_deduplication_enforced(
    client, db_session, isolated_vector_store
):
    """Default top_k=3 caps results even when more resolved tickets or duplicates exist."""
    user_id, headers = _register_and_login(client, email="kb_limit@example.com")
    _seed_resolved_tickets(
        db_session,
        user_id,
        [
            {"title": f"Wi-Fi troubleshooting case {idx}", "description": f"Step {idx}"}
            for idx in range(1, 6)
        ],
    )

    with patch("services.embeddings.generate_embedding", side_effect=_semantic_mock_embedding):
        index_resolved_tickets(db_session)
        response_default = client.post(
            "/api/v1/knowledge-base/search",
            headers=headers,
            json={"query": "office Wi-Fi issue"},
        )

    assert response_default.status_code == 200
    default_data = response_default.json()
    assert default_data["top_k"] == 3
    assert default_data["total_results"] == 3
    assert len(default_data["results"]) == 3

    # Verify defensive slicing, deduplication, and score clamping even with anomalous mock output
    anomalous_matches = [
        {
            "id": "ticket-10",
            "document": "SECRET_RAW_DOCUMENT",
            "metadata": {
                "ticket_id": 10,
                "title": "First match",
                "category": "Network",
                "priority": "high",
                "status": "resolved",
            },
            "similarity_score": 1.35,
        },
        {
            "id": "ticket-10",
            "document": "DUPLICATE_DOC",
            "metadata": {
                "ticket_id": 10,
                "title": "Duplicate match",
                "category": "Network",
                "priority": "high",
                "status": "resolved",
            },
            "similarity_score": 0.9,
        },
        {
            "id": "ticket-11",
            "document": "SECOND_DOC",
            "metadata": {
                "ticket_id": 11,
                "title": "Second match",
                "category": "Software",
                "priority": "low",
                "status": "resolved",
            },
            "similarity_score": -0.25,
        },
        {
            "id": "ticket-12",
            "document": "THIRD_DOC",
            "metadata": {
                "ticket_id": 12,
                "title": "Should be truncated",
                "category": "Hardware",
                "priority": "medium",
                "status": "resolved",
            },
            "similarity_score": 0.5,
        },
    ]

    with (
        patch("services.embeddings.generate_embedding", return_value=[0.1] * 3072),
        patch("services.vector_store.search_similar_tickets", return_value=anomalous_matches),
    ):
        bounded_res = client.post(
            "/api/v1/knowledge-base/search",
            headers=headers,
            json={"query": "Wi-Fi issue", "top_k": 2},
        )

    assert bounded_res.status_code == 200
    bounded_data = bounded_res.json()
    assert bounded_data["total_results"] == 2
    assert [item["ticket_id"] for item in bounded_data["results"]] == [10, 11]
    assert bounded_data["results"][0]["similarity_score"] == 1.0
    assert bounded_data["results"][1]["similarity_score"] == 0.0


def test_gemini_embedding_failure_returns_sanitized_503(client):
    """Gemini embedding errors return sanitized HTTP 503 without leaking secrets or traces."""
    _, headers = _register_and_login(client, email="kb_embed_fail@example.com")

    with patch(
        "services.embeddings.generate_embedding",
        side_effect=RuntimeError("AIzaSecretKey123 internal stack details"),
    ):
        response = client.post(
            "/api/v1/knowledge-base/search",
            headers=headers,
            json={"query": "Cannot reach VPN"},
        )

    assert response.status_code == 503
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["status"] == 503
    assert "AIzaSecretKey123" not in body["detail"]
    assert "stack details" not in body["detail"]


def test_chromadb_retrieval_failure_returns_sanitized_503(client):
    """ChromaDB retrieval failures return sanitized HTTP 503 without leaking file paths."""
    _, headers = _register_and_login(client, email="kb_chroma_fail@example.com")

    with (
        patch("services.embeddings.generate_embedding", return_value=[0.1] * 3072),
        patch(
            "services.vector_store.search_similar_tickets",
            side_effect=RuntimeError(r"Chroma error at F:\repo\fs-api\chroma_db\sqlite"),
        ),
    ):
        response = client.post(
            "/api/v1/knowledge-base/search",
            headers=headers,
            json={"query": "Cannot reach VPN"},
        )

    assert response.status_code == 503
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["status"] == 503
    assert "chroma_db" not in body["detail"]
    assert "F:\\" not in body["detail"]


def test_no_ticket_description_or_pii_leakage(
    client, db_session, isolated_vector_store
):
    """Descriptions and PII in stored tickets or queries are never leaked in responses."""
    user_id, headers = _register_and_login(client, email="kb_pii@example.com")
    _seed_resolved_tickets(
        db_session,
        user_id,
        [
            {
                "title": "Wi-Fi issue for jane.doe@corp.com at 555-222-3333",
                "description": "CONFIDENTIAL_DESCRIPTION call mobile +1-555-999-0000 secret note",
                "category": "Network",
                "priority": TicketPriority.HIGH.value,
            }
        ],
    )

    captured_query_inputs: list[str] = []

    def capture_embed(text: str) -> list[float]:
        captured_query_inputs.append(text)
        return _semantic_mock_embedding(text)

    with patch("services.embeddings.generate_embedding", side_effect=capture_embed):
        index_resolved_tickets(db_session)
        response = client.post(
            "/api/v1/knowledge-base/search",
            headers=headers,
            json={
                "query": "Wi-Fi broken for john.smith@corp.com call 555-777-8888",
                "top_k": 3,
            },
        )

    assert response.status_code == 200
    raw_json = response.text
    data = response.json()

    # Query sent to embedding was already PII-masked
    assert "john.smith@corp.com" not in captured_query_inputs[-1]
    assert "555-777-8888" not in captured_query_inputs[-1]

    # Response omits descriptions and raw PII everywhere
    assert "CONFIDENTIAL_DESCRIPTION" not in raw_json
    assert "jane.doe@corp.com" not in raw_json
    assert "555-222-3333" not in raw_json
    assert "+1-555-999-0000" not in raw_json
    assert "john.smith@corp.com" not in raw_json
    assert "555-777-8888" not in raw_json
    assert "[EMAIL_REDACTED]" in data["query"]
    assert "[PHONE_REDACTED]" in data["query"]

    item = data["results"][0]
    assert "description" not in item
    assert "document" not in item
    assert "[EMAIL_REDACTED]" in item["title"]
    assert "[PHONE_REDACTED]" in item["title"]


def test_endpoint_appears_in_openapi_schema(client):
    """POST /api/v1/knowledge-base/search is documented in FastAPI OpenAPI JSON."""
    res = client.get("/openapi.json")
    assert res.status_code == 200
    schema = res.json()
    assert "/api/v1/knowledge-base/search" in schema["paths"]
    assert "post" in schema["paths"]["/api/v1/knowledge-base/search"]
