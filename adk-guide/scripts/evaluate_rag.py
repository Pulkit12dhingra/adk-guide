#!/usr/bin/env python3
"""Run a deterministic retrieval recall/MRR evaluation over local fixtures."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from examples.rag.ingest_fixtures import ingest_fixtures
from examples.rag.local_rag import SQLiteFTSRetriever

DEFAULT_CASES = (
    Path(__file__).resolve().parents[1] / "examples" / "rag" / "fixtures" / "retrieval_cases.json"
)


def evaluate_retrieval(
    store: SQLiteFTSRetriever,
    cases: list[dict[str, Any]],
    *,
    k: int = 5,
) -> dict[str, Any]:
    """Calculate Recall@k and MRR from explicit expected document IDs."""
    if not 1 <= k <= 20:
        raise ValueError("k must be between 1 and 20")
    if not cases:
        raise ValueError("at least one retrieval case is required")

    total_recall = 0.0
    total_reciprocal_rank = 0.0
    evaluated: list[dict[str, Any]] = []
    for index, case in enumerate(cases):
        tenant_id = case.get("tenant_id")
        query = case.get("query")
        expected = case.get("expected_document_ids")
        filters = case.get("metadata_filters") or {}
        if not isinstance(tenant_id, str) or not tenant_id:
            raise ValueError(f"case {index}: tenant_id is required")
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f"case {index}: query is required")
        if (
            not isinstance(expected, list)
            or not expected
            or not all(isinstance(item, str) and item for item in expected)
        ):
            raise ValueError(f"case {index}: expected_document_ids must be a non-empty string list")
        if not isinstance(filters, dict):
            raise ValueError(f"case {index}: metadata_filters must be an object")

        results = store.search(
            query,
            tenant_id=tenant_id,
            limit=k,
            metadata_filters=filters,
        )
        found: list[str] = []
        source_ids: list[str] = []
        for result in results:
            if result.document_id not in found:
                found.append(result.document_id)
                source_ids.append(result.source_id)
        expected_set = set(expected)
        recall = len(expected_set.intersection(found)) / len(expected_set)
        first_rank = next(
            (
                rank
                for rank, document_id in enumerate(found, start=1)
                if document_id in expected_set
            ),
            None,
        )
        reciprocal_rank = 1.0 / first_rank if first_rank else 0.0
        total_recall += recall
        total_reciprocal_rank += reciprocal_rank
        evaluated.append(
            {
                "tenant_id": tenant_id,
                "query": query,
                "expected_document_ids": expected,
                "found_document_ids": found,
                "source_ids": source_ids,
                "recall_at_k": recall,
                "reciprocal_rank": reciprocal_rank,
            }
        )

    count = len(cases)
    return {
        "k": k,
        "query_count": count,
        "recall_at_k": total_recall / count,
        "mean_reciprocal_rank": total_reciprocal_rank / count,
        "cases": evaluated,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("data/rag.sqlite"))
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()

    ingest_fixtures(args.db)
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    with SQLiteFTSRetriever(args.db) as store:
        report = evaluate_retrieval(store, cases, k=args.k)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
