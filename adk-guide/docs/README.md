# Documentation index

This index is the starting point for the maintained Google ADK Guide. The repository-level [README](../../README.md) provides the short project overview; the detailed [ADK project README](../README.md) combines the current examples with the historical blog chronology.

## Start and navigate

| Guide | Purpose |
|---|---|
| [Licensing and third-party materials](licensing.md) | MIT scope, upstream licenses, attribution and provenance guidance |
| [Getting started](getting-started.md) | Install the Python environment and run a local, credential-free example |
| [Example catalogue](../examples/README.md) | Browse every registered sample, its prerequisites, run command and validation status |
| [Compatibility matrix](compatibility-matrix.md) | Supported SDK/runtime baselines, optional extras and upstream release references |
| [Example compatibility inventory](example-compatibility.md) | Per-example migration/validation state and known gaps |
| [Migration guide](migration-guide.md) | ADK Python 1.x→2.x and language-specific migration notes |
| [Contribution guide](../../CONTRIBUTING.md) | Add examples, update docs and run checks |

## Concepts and integrations

| Guide | Purpose |
|---|---|
| [Core agent patterns](core-agent-patterns.md) | Agents, tools, structured output and deterministic local testing |
| [Workflow graphs](workflow-graphs.md) | Sequential/parallel composition, joins, routing and bounded loops |
| [Human approval](human-approval.md) | Tool-confirmation requests, independent review and invocation resume |
| [Sessions and memory](sessions-and-memory.md) | State scopes, persistence, retrieval and privacy limitations |
| [Protocol integrations](protocol-integrations.md) | MCP and A2A client/server patterns and trust boundaries |
| [Interactions API](interactions-api.md) | Current Google Gen AI Interactions API integration |
| [Grounded RAG](grounded-rag.md) | Local SQLite FTS5 retrieval, evidence handling and citations |
| [Security guardrails](security-guardrails.md) | Tool policy, tenant boundaries, approvals and red-team limitations |

## Operations and quality

| Guide | Purpose |
|---|---|
| [Evaluation harness](../evaluation/README.md) | Deterministic mock evaluations, metrics, baselines and opt-in live evaluation |
| [Observability](observability.md) | Tracing, metadata-only telemetry and cost estimates |
| [Resilience and long-running workflows](resilience-and-long-running-workflows.md) | Retry, idempotency, checkpoints, deadlines and cancellation |
| [Deployment](deployment.md) | Hardened local container workflow and optional cloud deployment boundaries |
| [Notebook examples](../notebook_examples/README.md) | Offline walkthroughs and optional notebook dependencies |
| [Reference project](../examples/reference_project/README.md) | End-to-end research/evidence assistant and architecture |

## Historical material

The six blog folders preserve the tutorial chronology and source attribution. They are not a promise that every historical API shown in an original article is still current. Use the [compatibility matrix](compatibility-matrix.md), [example inventory](example-compatibility.md) and each folder README to determine the supported code path.

## Validation

Run from `adk-guide/`:

```bash
uv sync --locked --group dev
uv run --no-sync python scripts/validate_examples.py
uv run --no-sync python scripts/validate_docs.py
uv run --no-sync python -m pytest -q
```

The validators check the example manifest and local Markdown links/anchors. They do not execute examples, call models, or verify external websites.
