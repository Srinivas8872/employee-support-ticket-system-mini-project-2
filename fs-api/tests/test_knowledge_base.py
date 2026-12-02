"""Tests for the resolved-ticket knowledge-base indexing service and CLI script."""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import chromadb
import pytest

from models import Ticket, TicketPriority, TicketStatus, User, UserRole
from scripts import index_resolved_tickets as index_cli
from services import vector_store
from services.knowledge_base import (
    IndexingSummary,
    build_ticket_document_and_metadata,
    index_resolved_tickets,
    index_ticket,
    prune_ineligible_tickets,
    remove_ticket_from_knowledge_base,
)


def _fake_embedding(text: str) -> list[float]:
    """Return a deterministic 3072-dimensional mock embedding vector."""
    seed = float((sum(ord(ch) for ch in text) % 97) + 1)
    return [seed / 100.0] + [0.001] * 3071


@pytest.fixture
def isolated_vector_store(tmp_path, monkeypatch):
    """Isolate ChromaDB storage per test inside a temporary directory."""
    test_client = chromadb.PersistentClient(path=str(tmp_path / "chroma_db"))
    monkeypatch.setattr(vector_store, "_client", test_client)
    return test_client


@pytest.fixture
def sample_user(db_session):
    """Create a test user in the isolated SQLite session."""
    user = User(
        name="Alice Support",
        email="alice.support@example.com",
        role=UserRole.SUPPORT_STAFF.value,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _create_ticket(
    db_session,
    *,
    user_id: int,
    title: str,
    description: str | None,
    category: str = "Network",
    priority: str = TicketPriority.HIGH.value,
    status: str = TicketStatus.RESOLVED.value,
) -> Ticket:
    now = datetime.now(timezone.utc)
    ticket = Ticket(
        title=title,
        description=description,
        category=category,
        priority=priority,
        status=status,
        user_id=user_id,
        created_at=now,
        updated_at=now,
        sla_deadline=now + timedelta(hours=4),
    )
    db_session.add(ticket)
    db_session.commit()
    db_session.refresh(ticket)
    return ticket


def test_only_resolved_tickets_are_indexed_and_sqlite_unchanged(
    db_session, sample_user, isolated_vector_store
):
    """Only tickets with status='resolved' are indexed, and SQLite stays unmutated."""
    open_ticket = _create_ticket(
        db_session,
        user_id=sample_user.id,
        title="Open printer issue",
        description="Printer offline on 3rd floor.",
        status=TicketStatus.OPEN.value,
    )
    in_progress_ticket = _create_ticket(
        db_session,
        user_id=sample_user.id,
        title="In progress SSO outage",
        description="Investigating SAML assertion errors.",
        status=TicketStatus.IN_PROGRESS.value,
    )
    closed_ticket = _create_ticket(
        db_session,
        user_id=sample_user.id,
        title="Closed duplicate request",
        description="Closed without resolution steps.",
        status=TicketStatus.CLOSED.value,
    )
    resolved_one = _create_ticket(
        db_session,
        user_id=sample_user.id,
        title="VPN gateway connection reset",
        description="Cleared stale WireGuard session cache and renewed certificate.",
        category="Network",
        priority=TicketPriority.HIGH.value,
        status=TicketStatus.RESOLVED.value,
    )
    resolved_two = _create_ticket(
        db_session,
        user_id=sample_user.id,
        title="Slack desktop cache corruption",
        description="Reset local Electron cache directory and restarted client.",
        category="Software",
        priority=TicketPriority.LOW.value,
        status=TicketStatus.RESOLVED.value,
    )

    before_snapshot = [
        (t.id, t.title, t.description, t.category, t.priority, t.status)
        for t in db_session.query(Ticket).order_by(Ticket.id.asc()).all()
    ]

    with patch("services.embeddings.generate_embedding", side_effect=_fake_embedding) as mock_embed:
        summary = index_resolved_tickets(db_session)

    assert summary == IndexingSummary(
        processed=2,
        indexed=2,
        skipped=0,
        failed=0,
        removed=0,
    )
    assert mock_embed.call_count == 2

    collection = vector_store.get_collection()
    assert collection.count() == 2

    stored = collection.get(include=["metadatas", "documents"])
    assert set(stored["ids"]) == {
        f"ticket-{resolved_one.id}",
        f"ticket-{resolved_two.id}",
    }
    assert f"ticket-{open_ticket.id}" not in stored["ids"]
    assert f"ticket-{in_progress_ticket.id}" not in stored["ids"]
    assert f"ticket-{closed_ticket.id}" not in stored["ids"]

    after_snapshot = [
        (t.id, t.title, t.description, t.category, t.priority, t.status)
        for t in db_session.query(Ticket).order_by(Ticket.id.asc()).all()
    ]
    assert after_snapshot == before_snapshot


def test_pii_is_masked_before_embedding_and_in_chromadb(
    db_session, sample_user, isolated_vector_store
):
    """Emails and phone numbers are redacted before embedding and never stored unmasked."""
    resolved_ticket = _create_ticket(
        db_session,
        user_id=sample_user.id,
        title="Email bob.jones@corp.com locked out",
        description="Call Bob at +1-555-888-9999 or 555-123-4567 after MFA reset.",
        category="Account",
        priority=TicketPriority.MEDIUM.value,
        status=TicketStatus.RESOLVED.value,
    )

    captured_inputs: list[str] = []

    def capture_embed(text: str) -> list[float]:
        captured_inputs.append(text)
        return _fake_embedding(text)

    with patch("services.embeddings.generate_embedding", side_effect=capture_embed):
        summary = index_resolved_tickets(db_session)

    assert summary.indexed == 1
    assert len(captured_inputs) == 1
    embedded_doc = captured_inputs[0]
    assert "[EMAIL_REDACTED]" in embedded_doc
    assert "[PHONE_REDACTED]" in embedded_doc
    assert "bob.jones@corp.com" not in embedded_doc
    assert "+1-555-888-9999" not in embedded_doc
    assert "555-123-4567" not in embedded_doc

    stored = vector_store.get_collection().get(
        ids=[f"ticket-{resolved_ticket.id}"],
        include=["documents", "metadatas"],
    )
    stored_doc = stored["documents"][0]
    stored_meta = stored["metadatas"][0]

    assert "bob.jones@corp.com" not in stored_doc
    assert "+1-555-888-9999" not in stored_doc
    assert "555-123-4567" not in stored_doc
    assert "[EMAIL_REDACTED]" in stored_doc
    assert "[PHONE_REDACTED]" in stored_doc
    assert stored_meta == {
        "ticket_id": resolved_ticket.id,
        "title": "Email [EMAIL_REDACTED] locked out",
        "category": "Account",
        "priority": "medium",
        "status": "resolved",
    }
    assert "description" not in stored_meta


def test_duplicate_indexing_is_idempotent_and_updates_when_changed(
    db_session, sample_user, isolated_vector_store
):
    """Re-running indexing skips unchanged tickets, forces clean upsert without duplicates, and re-embeds on change."""
    ticket = _create_ticket(
        db_session,
        user_id=sample_user.id,
        title="Docking station display flicker",
        description="Updated DisplayLink firmware to resolve dual-monitor flicker.",
        category="Hardware",
        priority=TicketPriority.MEDIUM.value,
        status=TicketStatus.RESOLVED.value,
    )

    with patch("services.embeddings.generate_embedding", side_effect=_fake_embedding) as mock_embed:
        first_run = index_resolved_tickets(db_session)
        second_run = index_resolved_tickets(db_session)
        forced_run = index_resolved_tickets(db_session, skip_unchanged=False)

    assert first_run == IndexingSummary(processed=1, indexed=1, skipped=0, failed=0, removed=0)
    assert second_run == IndexingSummary(processed=1, indexed=0, skipped=1, failed=0, removed=0)
    assert forced_run == IndexingSummary(processed=1, indexed=1, skipped=0, failed=0, removed=0)
    # Only 2 embedding calls across 3 runs: first run + forced run (second run skipped unchanged)
    assert mock_embed.call_count == 2
    assert vector_store.get_collection().count() == 1

    # Updating description triggers re-embedding and updates stored record without duplicating
    ticket.description = "Replaced faulty USB-C cable and updated DisplayLink firmware."
    db_session.commit()

    with patch("services.embeddings.generate_embedding", side_effect=_fake_embedding) as mock_embed_update:
        updated_run = index_resolved_tickets(db_session)

    assert updated_run == IndexingSummary(processed=1, indexed=1, skipped=0, failed=0, removed=0)
    assert mock_embed_update.call_count == 1
    assert vector_store.get_collection().count() == 1

    stored_doc = vector_store.get_collection().get(
        ids=[f"ticket-{ticket.id}"],
        include=["documents"],
    )["documents"][0]
    assert "Replaced faulty USB-C cable" in stored_doc


def test_missing_descriptions_and_empty_content_handled_safely(
    db_session, sample_user, isolated_vector_store
):
    """Tickets with None/blank description index cleanly; completely empty tickets are skipped."""
    no_desc_ticket = _create_ticket(
        db_session,
        user_id=sample_user.id,
        title="Reset Okta MFA token",
        description=None,
        category="Account",
        priority=TicketPriority.HIGH.value,
        status=TicketStatus.RESOLVED.value,
    )
    blank_desc_ticket = _create_ticket(
        db_session,
        user_id=sample_user.id,
        title="Monitor power adapter replaced",
        description="   ",
        category="Hardware",
        priority=TicketPriority.LOW.value,
        status=TicketStatus.RESOLVED.value,
    )
    empty_ticket = _create_ticket(
        db_session,
        user_id=sample_user.id,
        title="   ",
        description=None,
        category="General",
        priority=TicketPriority.LOW.value,
        status=TicketStatus.RESOLVED.value,
    )

    empty_doc, _ = build_ticket_document_and_metadata(empty_ticket)
    assert empty_doc == ""

    with patch("services.embeddings.generate_embedding", side_effect=_fake_embedding) as mock_embed:
        summary = index_resolved_tickets(db_session)

    assert summary == IndexingSummary(processed=3, indexed=2, skipped=1, failed=0, removed=0)
    assert mock_embed.call_count == 2
    assert vector_store.get_collection().count() == 2

    docs_by_id = vector_store.get_collection().get(
        ids=[f"ticket-{no_desc_ticket.id}", f"ticket-{blank_desc_ticket.id}"],
        include=["documents"],
    )
    for doc in docs_by_id["documents"]:
        assert "None" not in doc
        assert "Description:" not in doc


def test_failed_embedding_does_not_corrupt_index(
    db_session, sample_user, isolated_vector_store
):
    """Embedding failure records failed count cleanly and leaves existing ChromaDB data intact."""
    stable_ticket = _create_ticket(
        db_session,
        user_id=sample_user.id,
        title="VPN split tunnel configured",
        description="Enabled corporate subnet routing.",
        status=TicketStatus.RESOLVED.value,
    )
    with patch("services.embeddings.generate_embedding", side_effect=_fake_embedding):
        initial = index_resolved_tickets(db_session)
    assert initial.indexed == 1

    failing_ticket = _create_ticket(
        db_session,
        user_id=sample_user.id,
        title="New resolved ticket experiencing embedding outage",
        description="Should fail safely without breaking existing index.",
        status=TicketStatus.RESOLVED.value,
    )
    # Also modify stable_ticket to verify failed re-embedding does not overwrite/delete prior entry
    stable_ticket.description = "Modified description during transient outage."
    db_session.commit()

    def flaky_embedding(text: str) -> list[float]:
        if "transient outage" in text or "embedding outage" in text:
            raise RuntimeError("Gemini embedding outage")
        return _fake_embedding(text)

    with patch("services.embeddings.generate_embedding", side_effect=flaky_embedding):
        failed_summary = index_resolved_tickets(db_session)

    assert failed_summary == IndexingSummary(processed=2, indexed=0, skipped=0, failed=2, removed=0)
    # Original stable_ticket vector remains preserved and failing_ticket was not inserted
    collection = vector_store.get_collection()
    assert collection.count() == 1
    stored = collection.get(ids=[f"ticket-{stable_ticket.id}"], include=["documents"])
    assert stored["ids"] == [f"ticket-{stable_ticket.id}"]
    assert "Enabled corporate subnet routing." in stored["documents"][0]
    assert collection.get(ids=[f"ticket-{failing_ticket.id}"])["ids"] == []


def test_ineligible_tickets_can_be_removed_and_pruned(
    db_session, sample_user, isolated_vector_store
):
    """Reopened or deleted tickets are removed cleanly from ChromaDB."""
    ticket_reopened = _create_ticket(
        db_session,
        user_id=sample_user.id,
        title="Wi-Fi drops on 5th floor",
        description="Reassigned AP channel.",
        status=TicketStatus.RESOLVED.value,
    )
    ticket_deleted = _create_ticket(
        db_session,
        user_id=sample_user.id,
        title="Temporary badge issue",
        description="Issued replacement badge.",
        status=TicketStatus.RESOLVED.value,
    )

    with patch("services.embeddings.generate_embedding", side_effect=_fake_embedding):
        index_resolved_tickets(db_session)
    assert vector_store.get_collection().count() == 2

    # Direct single-ticket removal when status becomes ineligible
    ticket_reopened.status = TicketStatus.OPEN.value
    db_session.commit()
    assert index_ticket(ticket_reopened) == "removed"
    assert vector_store.get_collection().count() == 1
    assert remove_ticket_from_knowledge_base(ticket_reopened.id) is False

    # Pruning orphaned entry after ticket deletion from SQLite
    deleted_id = ticket_deleted.id
    db_session.delete(ticket_deleted)
    db_session.commit()

    pruned_count = prune_ineligible_tickets(db_session)
    assert pruned_count == 1
    assert vector_store.get_collection().count() == 0
    assert vector_store.get_collection().get(ids=[f"ticket-{deleted_id}"])["ids"] == []


def test_cli_script_runs_safely_and_reports_counts(
    db_session, sample_user, isolated_vector_store, monkeypatch, capsys
):
    """CLI script reports processed, indexed, skipped, and failed counts cleanly."""
    _create_ticket(
        db_session,
        user_id=sample_user.id,
        title="Outlook profile rebuilt",
        description="Created fresh OST profile to stop sync errors.",
        category="Software",
        status=TicketStatus.RESOLVED.value,
    )

    class NonClosingSessionProxy:
        def __init__(self, session):
            self._session = session

        def __getattr__(self, name):
            return getattr(self._session, name)

        def close(self):
            pass

    monkeypatch.setattr(index_cli, "SessionLocal", lambda: NonClosingSessionProxy(db_session))

    with patch("services.embeddings.generate_embedding", side_effect=_fake_embedding):
        exit_code_first = index_cli.main([])
        exit_code_second = index_cli.main([])

    assert exit_code_first == 0
    assert exit_code_second == 0

    output = capsys.readouterr().out
    assert "Processed : 1" in output
    assert "Indexed   : 1" in output
    assert "Indexed   : 0" in output
    assert "Skipped   : 1" in output
    assert "Failed    : 0" in output
    assert "KB Count  : 1" in output
