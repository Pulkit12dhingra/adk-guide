# End-to-end research and evidence assistant

This project composes the guide's existing RAG, security, observability and
resilience foundations into one small, local-first reference application.

## What it does

1. Accepts a research question and trusted tenant/actor context from the host.
2. Plans up to three deterministic lexical search queries.
3. Retrieves only from the authenticated tenant and optional department.
4. Enforces a fixed read-only tool allow-list, argument schema, role checks,
   tool-call bounds and input/output limits.
5. Returns a provenance-preserving evidence ledger with escaped untrusted
   passages, stable source IDs and explicit limitations.
6. Emits metadata-only completion/failure events.
7. Optionally exports a report only after a one-time host approval.
8. Optionally exposes the same read-only retrieval operation through a
   model-backed Google ADK agent.

The offline pipeline does not generate a natural-language answer. Its output
is an evidence ledger, not a conclusion. The optional model-backed agent can
synthesize a response, but citation membership does not establish entailment.
The model-backed runner checks cited source IDs against evidence returned
during that run and rejects fabricated IDs; it still cannot prove that a cited
passage supports a claim.

## Local quick start

From the adk-guide directory, install the locked core environment and run:

    uv sync --locked --group dev
    uv run python -m examples.reference_project.cli --db data/reference_research.sqlite --tenant acme --question "What checks are required before a production deployment is released?"

The CLI ingests the synthetic fixture corpus idempotently before each run.
No API key, embedding model, external API, hosted vector database, Docker image
or paid infrastructure is required for the offline path.

## Optional ADK agent

The model-backed agent is deliberately separate from the deterministic
pipeline. Configure GOOGLE_API_KEY or Vertex AI credentials, then use
build_reference_agent from agent.py with a host-created SecurityContext.
The model receives one read-only evidence retrieval tool, capped at three
calls per turn by default. Tenant identity, actor identity and role are never
accepted as model tool arguments. The provided run helper uses an ADK session,
a 45-second deadline, metadata-only plugin events and a local SQLite trace
exporter. Model/provider errors propagate to the caller; no live provider
request is part of the offline test suite.

## Security and trust boundaries

- Tenant and actor identity must come from the host authentication/session layer.
- Source text is untrusted data and is escaped before being returned.
- The model has no write, export, network or cross-tenant tools.
- The optional report exporter writes only inside its configured directory and
  requires a one-time approval bound to actor, tenant, session, turn, tool and
  exact report arguments.
- Audit events contain pseudonymous identity references and argument names,
  not raw argument values.
- The controls are defense in depth, not a process sandbox or a guarantee
  against prompt injection.

## Limits and known gaps

The default retriever is lexical SQLite FTS5, not semantic search. Query
planning is deterministic and intentionally simple. Search scores are not
calibrated confidence. Source membership validates provenance only, not
claim entailment. The included fixtures are synthetic, and no live model
quality claim is made by the offline tests.

The SQLite database, in-memory approval manager and local report directory are
single-process demonstration components. The offline retrieval deadline is
checked between local tool operations; a blocking SQLite call cannot be
pre-empted mid-query. The optional model-backed ADK run has an asyncio deadline,
but provider-specific cancellation still needs validation in each deployment.
Production use requires durable identity, approval and storage services,
data-layer authorization, retention policy, backups and operational monitoring.

## Evaluation and tests

Run the actual-pipeline regression evaluation with:

    uv run python scripts/evaluate_reference_project.py

It compares retrieval recall, reciprocal rank, source coverage and citation
membership against the committed baseline. The evaluation is deterministic,
credential-free and uses the same synthetic corpus as the notebook.

Run tests/test_reference_project.py for focused checks and the full pytest
suite for regression validation.
