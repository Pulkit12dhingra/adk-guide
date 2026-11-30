# Grounded RAG reference pattern

The RAG examples implement a local, reproducible retrieval pipeline using Python's SQLite FTS5 extension. They are designed to make ingestion, provenance, tenant isolation, retrieval qualification and citation checks inspectable before adding a hosted model or vector database.

## Run the examples

```bash
uv sync --locked --group dev
uv run python -m examples.rag.ingest_fixtures
uv run python -m examples.rag.local_rag
uv run python -m scripts.evaluate_rag
```

The first command creates `data/rag.sqlite` and ingests synthetic documents. The second runs a deterministic retrieval demonstration. Both use local files only and require no API key or paid service.

For a model-backed ADK agent, configure Google Gen AI credentials and run:

```bash
uv run python -m examples.rag.rag_agent
```

The agent exposes one fixed, read-only retrieval tool. Its tenant ID is bound by application code, not supplied by the model. The model-backed example is not called in CI.

A step-by-step notebook is available at `notebook_examples/07_grounded_rag.ipynb`:

```bash
uv sync --locked --group dev --extra notebooks
uv run jupyter lab notebook_examples/
```

## Data model and ingestion

Each source document includes a tenant ID, stable document ID, title, source URI, text and metadata. The store:

- validates tenant/document identifiers and metadata keys;
- splits text deterministically into bounded overlapping chunks;
- derives stable chunk IDs from tenant, document, index and content;
- computes a content hash so re-ingesting an unchanged document is a no-op;
- replaces stale chunks atomically when document content changes;
- removes document rows and FTS entries together on deletion.

The SQLite FTS5 table indexes title and text. BM25 scores are inverted to a positive ranking value for easier comparison; they are not normalized probabilities. A small labelled fixture set in `examples/rag/fixtures/retrieval_cases.json` drives `scripts/evaluate_rag.py`, which reports document-level Recall@k and mean reciprocal rank (MRR). Run `uv run python -m scripts.evaluate_rag`; the current synthetic fixtures score 1.0 on both metrics, which is a smoke-test result, not a claim about real-world retrieval quality.

## Retrieval and evidence qualification

Search requires an explicit tenant ID, tokenizes user queries into quoted FTS terms, applies metadata filters and returns source IDs, chunk IDs, source URI, title, text and ranking score. `source_id` is stable within a tenant and uses the form `tenant_id/document_id`.

`assess_retrieval()` distinguishes:

- `no_evidence`: no chunks matched;
- `low_confidence`: results exist but the top BM25 score is below a caller-supplied threshold;
- `candidate_evidence`: lexical matches exist, but relevance and entailment still require review.

Do not use a universal threshold. Calibrate `min_score` against a representative evaluation set for the target corpus and query distribution. A BM25 score is not a confidence probability.

## Retrieval regression evaluation

`examples/rag/fixtures/retrieval_cases.json` contains a small, version-controlled set of tenant-scoped queries and expected document IDs. Run `scripts/evaluate_rag.py` to calculate Recall@K and Mean Reciprocal Rank (MRR). The fixture benchmark currently has four queries and is expected to reach Recall@5 = 1.0 and MRR = 1.0. This is a regression check for the synthetic corpus only; it does not establish production recall or answer faithfulness.

## Grounding and citation integrity

`assemble_context()` emits bounded source blocks with `source_id` and `chunk_id`. It escapes source-controlled source IDs, chunk IDs, titles, source URIs and passage text so a document cannot trivially inject a forged closing delimiter or another source block. The ADK agent receives only the fixed `retrieve_evidence` tool; retrieved passages are explicitly labelled as untrusted data.

`validate_citation_ids()` rejects IDs that were not present in the retrieved set. This verifies citation membership/provenance only. It does not establish that a cited source supports the claim or that the answer is factually correct. Semantic entailment requires a separate evaluation or review step.

The prompt-injection controls are defence in depth, not a complete guarantee. Retrieved documents can still contain malicious instructions, misleading claims or encoded content. Do not expose write, shell, database-admin or external side-effect tools to an agent merely because it has RAG access.

## Isolation and lifecycle

- Every search and deletion requires both tenant ID and document ID.
- Metadata filters are parameterized; unsupported filter keys are rejected.
- Tests prove that a tenant cannot retrieve another tenant's fixture marker.
- Deleting a document removes its chunks from both the relational tables and FTS index.
- Generated SQLite files are ignored by Git.

For production, use a storage system and authorization layer that match the application's threat model. Define document-level ACLs, tenant provisioning, ingestion validation, retention, deletion, backups, encryption, concurrency and migration procedures. Do not rely on a tenant string supplied by an LLM as an authorization decision.

## Limitations and next improvements

This is a lexical baseline, not semantic vector retrieval. It will miss paraphrases and conceptually related passages that share few terms. It also does not provide reranking, hybrid search, query rewriting, document-level ACLs beyond tenant/metadata filters, or calibrated answer faithfulness. Those should be introduced behind the same retriever interface and evaluated against a fixed retrieval benchmark rather than silently replacing the local baseline.
