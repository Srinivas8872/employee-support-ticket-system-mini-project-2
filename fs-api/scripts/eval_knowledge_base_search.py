#!/usr/bin/env python3
"""Isolated 10-query relevance and latency evaluation for AI Knowledge-Base Search."""

from __future__ import annotations

import argparse
import json
import math
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

SCRIPT_DIR = Path(__file__).resolve().parent
FS_API_DIR = SCRIPT_DIR.parent
if str(FS_API_DIR) not in sys.path:
    sys.path.insert(0, str(FS_API_DIR))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(FS_API_DIR / ".env")

import chromadb  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from database import Base, get_db  # noqa: E402
from main import app  # noqa: E402
from models import Ticket, User, UserRole  # noqa: E402
from services import vector_store  # noqa: E402
from services.knowledge_base import index_resolved_tickets  # noqa: E402

DEFAULT_DATASET_PATH = (
    FS_API_DIR.parent / "specs" / "003-ai-knowledge-base-search" / "evaluation_dataset.json"
)


def evaluate_query_relevance(
    retrieved_results: list[dict[str, Any]],
    expected_ticket_ids: list[int],
) -> dict[str, Any]:
    """Check whether any expected ticket ID appears in top-k retrieved results."""
    retrieved_ids = [int(item["ticket_id"]) for item in retrieved_results]
    expected_set = {int(tid) for tid in expected_ticket_ids}
    top1_hit = bool(retrieved_ids) and retrieved_ids[0] in expected_set
    topk_hit = any(tid in expected_set for tid in retrieved_ids)
    return {
        "retrieved_ids": retrieved_ids,
        "top1_hit": top1_hit,
        "relevant_returned": topk_hit,
    }


def compute_latency_stats(latencies_ms: list[float]) -> dict[str, float | int]:
    """Compute count, min, average, nearest-rank p95, and max latency in ms."""
    if not latencies_ms:
        return {"count": 0, "min_ms": 0.0, "avg_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0}
    ordered = sorted(latencies_ms)
    n = len(ordered)
    p95_index = max(0, min(n - 1, math.ceil(0.95 * n) - 1))
    return {
        "count": n,
        "min_ms": round(ordered[0], 2),
        "avg_ms": round(sum(ordered) / n, 2),
        "p95_ms": round(ordered[p95_index], 2),
        "max_ms": round(ordered[-1], 2),
    }


def _mock_semantic_embedding(text: str) -> list[float]:
    """Deterministic keyword-bucketed 3072-d vector for offline unit testing."""
    lowered = text.lower()
    topics = [
        ("vpn", "wireguard", "tls", "macbook", "macos"),
        ("wi-fi", "wifi", "802.1x", "wireless", "certificate"),
        ("monitor", "monitors", "dock", "hub", "screens", "blinking"),
        ("bluetooth", "mouse", "keyboard", "hid", "wakes", "sleep"),
        ("password manager", "chrome", "autofill", "addon", "extension"),
        ("spreadsheet", "excel", "macro", "macros", "workbook", "crashes"),
        ("okta", "mfa", "two-factor", "smartphone", "phone", "prompts"),
        ("locked out", "active directory", "windows", "credential", "resetting"),
        ("finance", "shared drive", "permission", "folder", "read permissions"),
        ("hdmi", "projector", "audio"),
        ("standing desk", "ergonomic", "chair"),
        ("onboarding", "new hire", "day one", "day-1", "laptops", "pickup", "incoming"),
    ]
    vec = [0.05] * len(topics)
    for idx, keywords in enumerate(topics):
        hits = sum(1 for kw in keywords if kw in lowered)
        if hits:
            vec[idx] += float(hits) * 2.0
    return vec + [0.0] * (3072 - len(topics))


def load_evaluation_dataset(dataset_path: Path = DEFAULT_DATASET_PATH) -> dict[str, Any]:
    """Load the synthetic ticket corpus and 10 evaluation queries."""
    return json.loads(dataset_path.read_text(encoding="utf-8"))


def run_evaluation(
    *,
    dataset_path: Path = DEFAULT_DATASET_PATH,
    warmup_runs: int = 2,
    latency_rounds: int = 2,
    top_k: int = 3,
    mock_mode: bool = False,
    output_json_path: Path | None = None,
) -> dict[str, Any]:
    """Run isolated indexing, 10-query relevance evaluation, and repeated latency measurement."""
    dataset = load_evaluation_dataset(dataset_path)
    tickets_data = dataset["tickets"]
    queries_data = dataset["queries"]

    with tempfile.TemporaryDirectory(
        prefix="fs09_eval_",
        ignore_cleanup_errors=True,
    ) as tmp_dir:
        tmp_root = Path(tmp_dir)
        eval_db_path = tmp_root / "eval_tickets.db"
        eval_chroma_path = tmp_root / "eval_chroma_db"
        eval_chroma_path.mkdir(parents=True, exist_ok=True)

        engine = create_engine(
            f"sqlite:///{eval_db_path.as_posix()}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        Base.metadata.create_all(bind=engine)
        EvalSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        db = EvalSessionLocal()

        original_chroma_client = vector_store._client
        original_overrides = dict(app.dependency_overrides)

        def override_get_db():
            session = EvalSessionLocal()
            try:
                yield session
            finally:
                session.close()

        try:
            # Seed synthetic users & resolved tickets strictly inside temp SQLite DB
            eval_user = User(
                name="Eval Runner",
                email="eval.runner@example.com",
                role=UserRole.EMPLOYEE.value,
            )
            db.add(eval_user)
            db.commit()
            db.refresh(eval_user)

            now = datetime.now(UTC)
            for item in tickets_data:
                ticket = Ticket(
                    id=item["id"],
                    title=item["title"],
                    description=item.get("description"),
                    category=item["category"],
                    priority=item["priority"],
                    status=item["status"],
                    user_id=eval_user.id,
                    created_at=now,
                    updated_at=now,
                    sla_deadline=now + timedelta(hours=24),
                )
                db.add(ticket)
            db.commit()

            # Point vector store to isolated temp ChromaDB and FastAPI get_db to temp SQLite
            vector_store._client = chromadb.PersistentClient(path=str(eval_chroma_path))
            app.dependency_overrides[get_db] = override_get_db

            embed_patch = (
                patch("services.embeddings.generate_embedding", side_effect=_mock_semantic_embedding)
                if mock_mode
                else None
            )
            if embed_patch is not None:
                embed_patch.start()

            try:
                indexing_summary = index_resolved_tickets(db)
                collection_count = vector_store.get_collection().count()

                with TestClient(app) as client:
                    # Register and log in ephemeral user inside isolated eval DB
                    reg_res = client.post(
                        "/auth/register",
                        json={
                            "name": "Eval Client",
                            "email": "eval.client@example.com",
                            "password": "EvalPassword123!",
                        },
                    )
                    if reg_res.status_code != 201:
                        raise RuntimeError(f"Failed to register isolated eval user: {reg_res.status_code}")

                    token_res = client.post(
                        "/token",
                        data={
                            "username": "eval.client@example.com",
                            "password": "EvalPassword123!",
                        },
                    )
                    if token_res.status_code != 200:
                        raise RuntimeError(f"Failed to obtain isolated eval JWT: {token_res.status_code}")

                    token = token_res.json()["access_token"]
                    headers = {"Authorization": f"Bearer {token}"}

                    # Warm-up requests (excluded from measured latency stats)
                    warmup_latencies_ms: list[float] = []
                    for idx in range(warmup_runs):
                        q = queries_data[idx % len(queries_data)]["query"]
                        t0 = time.perf_counter()
                        w_res = client.post(
                            "/api/v1/knowledge-base/search",
                            headers=headers,
                            json={"query": q, "top_k": top_k},
                        )
                        warmup_latencies_ms.append(round((time.perf_counter() - t0) * 1000, 2))
                        if w_res.status_code != 200:
                            raise RuntimeError(f"Warmup search failed with HTTP {w_res.status_code}")

                    # Relevance evaluation across all queries (measured round 1)
                    query_evaluations: list[dict[str, Any]] = []
                    measured_latencies_ms: list[float] = []

                    for q_item in queries_data:
                        t0 = time.perf_counter()
                        res = client.post(
                            "/api/v1/knowledge-base/search",
                            headers=headers,
                            json={"query": q_item["query"], "top_k": top_k},
                        )
                        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
                        if res.status_code != 200:
                            raise RuntimeError(
                                f"Search failed for {q_item['id']} with HTTP {res.status_code}"
                            )
                        measured_latencies_ms.append(elapsed_ms)

                        payload = res.json()
                        rel = evaluate_query_relevance(
                            payload["results"],
                            q_item["expected_ticket_ids"],
                        )
                        query_evaluations.append(
                            {
                                "id": q_item["id"],
                                "category": q_item["category"],
                                "query": q_item["query"],
                                "expected_ticket_ids": q_item["expected_ticket_ids"],
                                "expected_topic": q_item["expected_topic"],
                                "results": payload["results"],
                                "retrieved_ids": rel["retrieved_ids"],
                                "top1_hit": rel["top1_hit"],
                                "relevant_returned": rel["relevant_returned"],
                                "first_round_latency_ms": elapsed_ms,
                            }
                        )

                    # Additional repeated latency rounds across the 10 queries
                    for _ in range(max(0, latency_rounds - 1)):
                        for q_item in queries_data:
                            t0 = time.perf_counter()
                            res = client.post(
                                "/api/v1/knowledge-base/search",
                                headers=headers,
                                json={"query": q_item["query"], "top_k": top_k},
                            )
                            elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
                            if res.status_code != 200:
                                raise RuntimeError(
                                    f"Latency pass failed for {q_item['id']} with HTTP {res.status_code}"
                                )
                            measured_latencies_ms.append(elapsed_ms)
            finally:
                if embed_patch is not None:
                    embed_patch.stop()
        finally:
            vector_store._client = original_chroma_client
            app.dependency_overrides.clear()
            app.dependency_overrides.update(original_overrides)
            db.close()
            engine.dispose()

    total_queries = len(query_evaluations)
    relevant_count = sum(1 for q in query_evaluations if q["relevant_returned"])
    top1_count = sum(1 for q in query_evaluations if q["top1_hit"])
    relevance_pct = round((relevant_count / total_queries) * 100, 2) if total_queries else 0.0
    latency_stats = compute_latency_stats(measured_latencies_ms)

    report_data = {
        "mode": "mock" if mock_mode else "live-gemini",
        "timestamp_utc": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
        "dataset_type": dataset["dataset_type"],
        "tickets_count": len(tickets_data),
        "indexed_count": indexing_summary.indexed,
        "collection_count": collection_count,
        "total_queries": total_queries,
        "relevant_queries": relevant_count,
        "top1_hits": top1_count,
        "relevance_accuracy_pct": relevance_pct,
        "warmup_runs": warmup_runs,
        "warmup_latencies_ms": warmup_latencies_ms,
        "measured_latencies_ms": measured_latencies_ms,
        "latency_stats_ms": latency_stats,
        "query_evaluations": query_evaluations,
    }

    if output_json_path is not None:
        output_json_path.parent.mkdir(parents=True, exist_ok=True)
        output_json_path.write_text(json.dumps(report_data, indent=2), encoding="utf-8")

    return report_data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate KB semantic search relevance and latency.")
    parser.add_argument("--mock", action="store_true", help="Use deterministic mocked embeddings.")
    parser.add_argument("--warmup", type=int, default=2, help="Number of warm-up requests.")
    parser.add_argument("--rounds", type=int, default=2, help="Number of 10-query latency rounds.")
    parser.add_argument("--output-json", type=Path, default=None, help="Optional JSON output path.")
    args = parser.parse_args(argv)

    result = run_evaluation(
        warmup_runs=args.warmup,
        latency_rounds=args.rounds,
        mock_mode=args.mock,
        output_json_path=args.output_json,
    )

    print(f"Evaluation Mode      : {result['mode']}")
    print(f"Indexed KB Tickets   : {result['collection_count']}/{result['tickets_count']}")
    print(
        f"Relevance Accuracy   : {result['relevant_queries']}/{result['total_queries']} "
        f"({result['relevance_accuracy_pct']}%)"
    )
    print(f"Top-1 Exact Hits     : {result['top1_hits']}/{result['total_queries']}")
    print(f"Warm-up Runs (ms)    : {result['warmup_latencies_ms']}")
    print(f"Latency Stats (ms)   : {result['latency_stats_ms']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
