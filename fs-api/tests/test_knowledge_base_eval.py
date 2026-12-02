"""Focused tests for knowledge-base search evaluation logic, relevance, and latency metrics."""

from scripts.eval_knowledge_base_search import (
    compute_latency_stats,
    evaluate_query_relevance,
    load_evaluation_dataset,
    run_evaluation,
)


def test_evaluation_dataset_has_10_diverse_queries():
    """Evaluation fixture provides at least 10 queries across core support categories."""
    dataset = load_evaluation_dataset()
    tickets = dataset["tickets"]
    queries = dataset["queries"]

    assert dataset["dataset_type"] == "synthetic_evaluation_fixture"
    assert len(tickets) >= 10
    assert len(queries) == 10

    categories = {q["category"] for q in queries}
    assert {"Network", "Hardware", "Software", "Account", "General"}.issubset(categories)

    ticket_ids = {t["id"] for t in tickets}
    for q in queries:
        assert q["expected_ticket_ids"]
        assert all(tid in ticket_ids for tid in q["expected_ticket_ids"])


def test_evaluate_query_relevance_top1_and_topk_hits():
    """Relevance evaluator distinguishes top-1, top-k hit, and miss without inflating scores."""
    retrieved = [
        {"ticket_id": 5, "similarity_score": 0.91},
        {"ticket_id": 2, "similarity_score": 0.84},
        {"ticket_id": 9, "similarity_score": 0.72},
    ]

    exact = evaluate_query_relevance(retrieved, [5])
    assert exact == {"retrieved_ids": [5, 2, 9], "top1_hit": True, "relevant_returned": True}

    topk = evaluate_query_relevance(retrieved, [2])
    assert topk == {"retrieved_ids": [5, 2, 9], "top1_hit": False, "relevant_returned": True}

    miss = evaluate_query_relevance(retrieved, [99])
    assert miss == {"retrieved_ids": [5, 2, 9], "top1_hit": False, "relevant_returned": False}


def test_compute_latency_stats_average_and_p95():
    """Latency calculator reports exact average and nearest-rank p95 values."""
    empty_stats = compute_latency_stats([])
    assert empty_stats == {"count": 0, "min_ms": 0.0, "avg_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0}

    samples = [float(x * 10) for x in range(1, 21)]  # 10, 20, ..., 200 (n=20)
    stats = compute_latency_stats(samples)
    assert stats["count"] == 20
    assert stats["min_ms"] == 10.0
    assert stats["avg_ms"] == 105.0
    assert stats["p95_ms"] == 190.0  # ceil(0.95 * 20) - 1 = index 18 -> 190.0
    assert stats["max_ms"] == 200.0


def test_mocked_isolated_evaluation_pipeline_runs_cleanly():
    """Isolated mocked evaluation passes relevance threshold and separates warm-up from measured runs."""
    result = run_evaluation(warmup_runs=2, latency_rounds=2, mock_mode=True)

    assert result["mode"] == "mock"
    assert result["collection_count"] == result["tickets_count"]
    assert result["total_queries"] == 10
    assert result["relevant_queries"] >= 7
    assert result["warmup_runs"] == 2
    assert len(result["warmup_latencies_ms"]) == 2
    assert result["latency_stats_ms"]["count"] == 20
    assert result["latency_stats_ms"]["avg_ms"] >= 0.0
    assert result["latency_stats_ms"]["p95_ms"] >= result["latency_stats_ms"]["avg_ms"]
