# Grounded RAG examples

These examples provide a deterministic local retrieval baseline using SQLite FTS5. They use synthetic documents, require no API credentials and do not require a hosted vector database.

## Quick start

```bash
uv sync --locked --group dev
uv run python -m examples.rag.ingest_fixtures
uv run python -m examples.rag.local_rag
uv run python -m scripts.evaluate_rag
```

The default database is `data/rag.sqlite`; it is ignored by Git. Use `--db /path/to/file.sqlite` to choose another database.

## Modules

- `local_rag.py` — `Retriever` protocol, `SQLiteFTSRetriever`, deterministic chunking, idempotent upsert, tenant/metadata/freshness filters, BM25 ranking, deletion, evidence qualification, bounded untrusted context and citation membership validation.
- `ingest_fixtures.py` — idempotently ingests the version-controlled synthetic corpus.
- `rag_agent.py` — optional model-backed ADK agent with one fixed, read-only, tenant-scoped retrieval tool.
- `fixtures/documents.json` — synthetic source documents, including a prompt-injection test fixture and a separate tenant marker.
- `fixtures/retrieval_cases.json` — deterministic recall/MRR regression queries with expected source documents.

## Evaluation

`scripts/evaluate_rag.py` reports Recall@K and Mean Reciprocal Rank against the retrieval fixture set. These metrics measure retrieval against this small synthetic benchmark only; they are not a measure of answer correctness, groundedness or production retrieval quality.

## Important limitations

- SQLite FTS5 is lexical search, not semantic embedding search.
- BM25 is a ranking signal, not a calibrated confidence probability.
- Citation checks validate source membership, not entailment or factuality.
- Untrusted-context boundaries and a fixed tool list reduce risk but do not guarantee resistance to all prompt injection.
- The model-backed agent requires credentials; all retrieval tests are offline.

See [the full grounded RAG guide](../../docs/grounded-rag.md) and [the notebook walkthrough](../../notebook_examples/07_grounded_rag.ipynb).
