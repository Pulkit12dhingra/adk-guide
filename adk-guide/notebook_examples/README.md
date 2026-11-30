# Notebook examples

The notebooks are hands-on, credential-free companions to the maintained Python examples. They use local fixtures and temporary SQLite databases unless a notebook explicitly documents otherwise.

Install the optional notebook environment:

```bash
uv sync --locked --group dev --extra notebooks
uv run jupyter lab notebook_examples/
```

Do not put API keys, customer data or private documents in committed notebooks. Clear outputs before committing and keep all fixture content synthetic.

## Current notebooks

- `07_grounded_rag.ipynb` — deterministic ingestion, SQLite FTS5 retrieval, tenant isolation, evidence qualification, source IDs, citation validation, untrusted-context boundaries and document deletion.
- `08_agent_evaluation.ipynb` — versioned evaluation datasets, metrics, threshold comparisons, fabricated-citation failure and explicit live-evaluation opt-in.
- `09_security_guardrails.ipynb` — host-side tool allow-lists, trusted tenant context, one-time approvals, redaction and prompt-injection limitations.

- `11_resilience.ipynb` — bounded retry/backoff, payload-bound idempotency, checkpoint/resume, bounded concurrency, cancellation and graceful shutdown.

The notebook intentionally uses lexical FTS5 retrieval rather than an embedding/vector database. It is a low-cost, reproducible baseline for understanding the RAG data path before adding a semantic retriever.

- `10_observability.ipynb` — metadata-only ADK plugin events, explicit model pricing, local SQLite parent/child spans and exporter-failure handling.
- 12_reference_project.ipynb — end-to-end local research flow, tenant isolation, evidence provenance and approval-gated export.
