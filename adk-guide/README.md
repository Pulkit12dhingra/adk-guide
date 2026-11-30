# Google ADK Guide — Current examples and historical blog archive

A reproducible collection of current Google Agent Development Kit (ADK) examples, language-specific SDK implementations, tests and production-oriented reference patterns. The original blog chronology and attribution are retained, but the current code and compatibility guidance are maintained separately.

Start with the [documentation index](docs/README.md), the [getting-started guide](docs/getting-started.md), or the [example catalogue](examples/README.md). For migration decisions, use the [compatibility matrix](docs/compatibility-matrix.md) and [migration guide](docs/migration-guide.md).

---

## Historical blog index

| # | Blog | Date | Language | Folder |
|---|------|------|----------|--------|
| 1 | [Making it Easy to Build Multi-Agent Applications](https://developers.googleblog.com/en/agent-development-kit-easy-to-build-multi-agent-applications/) | Apr 2025 | Python | `blog_01_initial_launch_multi_agent/` |
| 2 | [ADK Python v1.0, Java ADK & Agent Engine (Google I/O)](https://developers.googleblog.com/agents-adk-agent-engine-a2a-enhancements-google-io/) | May 2025 | Python + Java | `blog_02_python_v1_java_google_io/` |
| 3 | [Announcing ADK for Go](https://developers.googleblog.com/announcing-the-agent-development-kit-for-go-build-powerful-ai-agents-with-your-favorite-languages/) | Nov 2025 | Go | `blog_03_adk_for_go/` |
| 4 | [Building Agents with the ADK and the Interactions API](https://developers.googleblog.com/building-agents-with-the-adk-and-the-new-interactions-api/) | Dec 2025 | Python | `blog_04_interactions_api/` |
| 5 | [Introducing ADK for TypeScript](https://developers.googleblog.com/introducing-agent-development-kit-for-typescript-build-ai-agents-with-the-power-of-a-code-first-approach/) | Dec 2025 | TypeScript | `blog_05_adk_for_typescript/` |
| 6 | [ADK Python 2.0 Graph-Based Workflows](https://google.github.io/adk-docs/) | Mar 2026 (early preview) | Python | `blog_06_python_2_alpha_graph_workflows/` |

---

## Quick Setup

The Python project uses a committed `uv.lock` and a current ADK 2.x baseline. Install only the dependencies required for the example you want to run:

```bash
cd adk-guide
uv sync                         # Core Python ADK examples
uv sync --extra mcp             # Blog 01 MCP tool example
uv sync --extra a2a             # Optional A2A integration examples (ADK-06)
uv sync --extra agent-platform  # Optional Agent Platform deployment example

export GOOGLE_API_KEY="your-gemini-api-key"
```

The Blog 04 Interactions API examples now use the supported `google-genai` client (`client.aio.interactions`). The old `google-generativeai` client and private `interactions-api-transport` dependency have been removed. See [the Interactions API guide](docs/interactions-api.md) and [example-by-example status](docs/example-compatibility.md).

Go, TypeScript and Java examples now have independent, pinned SDK baselines and credential-free build/test workflows. See the compatibility matrix for language-specific requirements.

---

## Current ADK 2.x examples

The maintained Python examples live separately from the historical blog snapshots and use the current ADK 2.x baseline:

| Pattern | Example | Notes |
|---|---|---|
| Single agent and Runner | `examples/fundamentals/agent_basics.py` | Current `Agent` API and in-memory session |
| Function tools | `examples/tools/function_tools.py` | Validated deterministic tools; weather data is fixture-only |
| Structured output | `examples/structured_output/structured_output_agent.py` | Pydantic output schema for support triage |
| Core tests | `tests/test_core_examples.py` | Offline tests; no model calls |

See [Core Agent Patterns](docs/core-agent-patterns.md) for design details and run instructions. See [the example catalogue](examples/README.md) for compatibility status of all samples.

---

## Current ADK 2.x workflow examples

| Pattern | Example | Notes |
|---|---|---|
| Sequential graph | `examples/workflows/workflow_patterns.py` | Typed Python nodes with explicit output hand-off |
| Parallel fan-out/fan-in | `examples/workflows/workflow_patterns.py` | Three concurrent branches and `JoinNode` |
| Conditional routing | `examples/workflows/workflow_patterns.py` | `Context.route`, explicit routes and fallback |
| Bounded conditional loop | `examples/workflows/workflow_patterns.py` | A conditional cycle with a hard iteration limit |

Run all graph patterns without credentials:

```bash
uv run python examples/workflows/workflow_patterns.py
```

See [Workflow Graph Patterns](docs/workflow-graphs.md) for graph validation, joins, routing and migration notes.

---

## Agent evaluation and regression harness

The provider-neutral evaluation harness includes versioned datasets for tool choice, task completion, routing, retrieval and attribution; deterministic mock runs; metric definitions; machine-readable reports; and threshold-based baseline comparisons.

```bash
uv run python -m scripts.evaluate_agents mock
uv run python -m scripts.evaluate_agents compare \
  evaluation/baselines/adk_core_v1.json evaluation/results/latest_mock.json
```

Live evaluations are a separate explicit opt-in and require a model, budget, case limit, cost confirmation and a caller-supplied adapter. No provider adapter or live call is enabled by default. See [Evaluation Harness](evaluation/README.md) and the [evaluation notebook](notebook_examples/08_agent_evaluation.ipynb).

---

## Security guardrails and red-team examples

The security module demonstrates host-enforced tool allow-lists, role and tenant boundaries, strict argument validation, one-time human approvals for side effects, bounded inputs/tool calls/outputs, pseudonymous audit events and best-effort secret redaction. The ADK example exposes one read-only tool and derives tenant identity from trusted session mapping rather than model arguments.

- Example: `examples/security/secure_agent.py`
- Threat model and limitations: [Security Guardrails](docs/security-guardrails.md)
- Red-team fixtures: `examples/security/fixtures/red_team_cases.json`
- Notebook: `notebook_examples/09_security_guardrails.ipynb`

Run the deterministic offline security tests:

```bash
uv run --no-sync python -m pytest tests/test_security_guardrails.py -q
```

The model-backed runner requires credentials. These controls are defense in depth, not a guarantee of prompt-injection immunity or a process sandbox.

## Resilience, retries and long-running workflows

The resilience examples cover bounded exponential backoff with jitter, transient/permanent error classification, idempotency and deduplication, application-level checkpoint/resume, bounded concurrency/backpressure, ADK Runner deadlines, cooperative cancellation and graceful shutdown/flush.

- Offline example: `examples/resilience/long_running_job.py`
- Credential-gated ADK Runner deadline example: `examples/resilience/agent_deadline.py`
- Guide: [Resilience and Long-Running Workflows](docs/resilience-and-long-running-workflows.md)
- Notebook: `notebook_examples/11_resilience.ipynb`

Run the offline tests without credentials:

```bash
uv run --no-sync python -m pytest tests/test_resilience.py -q
```

Checkpointing and idempotency are explicitly application-level examples. The included ledger is in-memory and the checkpoint store is local JSON; neither is a distributed workflow engine.

---

## Containerized ADK API deployment

The deployment reference wraps the ADK FastAPI server with liveness/readiness probes, bearer-token API protection, request-size checks, persistent session/artifact configuration and a non-root read-only container. It includes a Docker build and smoke-test workflow; no paid VM is required.

- Container: `deployment/Dockerfile`
- App and synthetic agent: `deployment/app.py`, `deployment/agents/`
- Guide: [Deployment and Scaling](docs/deployment.md)

The optional Cloud Run path is documented but not deployed by CI. Cloud services can incur costs; use min-zero/max-one bounds, durable shared stores, Secret Manager and budget alerts.

---

## Grounded RAG reference pattern

The local RAG examples use SQLite FTS5 for deterministic lexical retrieval, with tenant-scoped search, idempotent ingestion, stable source IDs, evidence qualification, citation membership checks and prompt-injection-aware context boundaries. No vector database or hosted service is required.

- Example code: `examples/rag/`
- Documentation: [Grounded RAG](docs/grounded-rag.md)
- Notebook walkthrough: `notebook_examples/07_grounded_rag.ipynb`

Run the local demo and offline tests:

```bash
uv run python -m examples.rag.ingest_fixtures
uv run python -m examples.rag.local_rag
uv run python -m scripts.evaluate_rag
uv run --no-sync python -m pytest tests/test_local_rag.py -q
```

The optional model-backed ADK agent requires Google Gen AI credentials. The retrieval path uses lexical BM25, not vector/semantic search.

---

## MCP and A2A integrations

| Protocol | Example | Notes |
|---|---|---|
| MCP 2.x local stdio | `examples/integrations/mcp/client_agent.py` | Read-only filesystem server, workspace confinement and tool allow-list |
| MCP 2.x remote HTTP | `build_remote_mcp_toolset()` in the same module | Streamable HTTP, HTTPS-only and runtime bearer-token provider |
| A2A 1.x server | `examples/integrations/a2a/server_agent.py` | Exposes an ADK agent and Agent Card |
| A2A 1.x client | `examples/integrations/a2a/client_agent.py` | Uses `RemoteA2aAgent` with `use_legacy=False` |

Install and test the optional integrations:

```bash
uv sync --locked --group dev --extra mcp --extra a2a
uv run --no-sync python -m pytest tests/test_mcp_a2a_integrations.py -q
```

See [MCP and A2A Integrations](docs/protocol-integrations.md) for security boundaries and local run instructions.

---

## Current Interactions API integration

The Blog 04 samples use the public `google-genai` Interactions API for single-turn requests, stateful conversations, background execution, managed Deep Research and ADK `FunctionTool` integration. The helper layer is in `examples/integrations/interactions_api.py`.

See [Interactions API Integration](docs/interactions-api.md) for storage/privacy behaviour, timeout handling and the supported request contract.

---

## Current ADK 2.x sessions and memory examples

| Pattern | Example | Notes |
|---|---|---|
| State scopes | `examples/sessions/state_scopes.py` | Session, user, app and temporary state |
| Persistent sessions | `examples/sessions/persistent_sessions.py` | SQLite/SQLAlchemy; install `--extra db` |
| Persistent memory | `examples/memory/sqlite_memory.py` | Explicit ingestion and keyword/full-text recall |

Install `uv sync --locked --group dev --extra db` before running the persistent-session example. SQLite memory uses the core dependencies and is keyword/full-text based, not vector semantic search. See [Sessions and Memory](docs/sessions-and-memory.md) for state boundaries, persistence choices, retrieval limitations and privacy guidance.

---

## What Each Blog Covers

### Blog 1 — Initial Launch (April 2025)
- Single agent with Google Search
- Custom Python tool agents
- Multi-agent coordinator + sub-agents
- Real-time streaming
- MCP (Model Context Protocol) tool integration

### Blog 2 — Python v1.0 & Java ADK (Google I/O, May 2025)
- Sequential agent pipelines
- Parallel research agents
- Deploy to Vertex AI Agent Engine
- Session state for inter-agent communication
- Java ADK 1.15.0 basic agent with Maven Wrapper and offline tests

### Blog 3 — ADK for Go (November 2025)
- Basic Go agent (ADK Go v2)
- Schema-inferred custom Go function tools
- Remote A2A agent over JSON-RPC
- MCP Toolbox database agent with explicit tool allowlist and confirmation

### Blog 4 — Interactions API (December 2025)
- Basic Interactions API call
- Stateful multi-turn conversation (`previous_interaction_id`)
- Background execution for long-running tasks
- Deep Research Agent integration
- ADK FunctionTool adapter for the Interactions API

### Blog 5 — ADK for TypeScript (December 2025)
- Basic TypeScript agent
- Custom TypeScript tools with type safety
- Multi-agent coordinator system
- Streaming agent with dev UI

### Blog 6 — Python 2.0 Graph Workflows (March 2026 early preview)
- Conditional Workflow loop (iterative refinement)
- Conditional routing / triage
- Human-in-the-loop with tool confirmation
- Workflow graph with parallel fan-out and explicit fan-in
- Workflow-based conditional router

---

## Key Concepts Across All Blogs

| Concept | Description |
|---------|-------------|
| `LlmAgent` | Core agent powered by a Gemini (or other) LLM |
| `Workflow` | Graph-based orchestration with sequential, parallel and conditional edges |
| `START` | Entry sentinel for a workflow graph |
| `JoinNode` | Waits for parallel branches and aggregates their outputs |
| `Context.route` | Selects a conditional outgoing workflow edge |
| `BaseAgent` | Base class for custom agent lifecycle/execution primitives |
| `FunctionTool` | Wraps any function as an agent tool |
| `McpToolset` | Connects to MCP servers for external tools |
| `RemoteA2aAgent` | Calls a remote agent through the A2A protocol |
| `Runner` | Executes agents and manages the event loop |
| `InMemorySessionService` | Local session management (dev/testing) |
| Session state | Shared key-value store for inter-agent data |

---

**Dependency note:** LiteLLM is not a direct dependency of the core examples. Optional integrations may bring it in transitively; use the committed lockfile and current upstream dependency constraints rather than manually installing an old version. See [the compatibility matrix](docs/compatibility-matrix.md) for the dependency policy and migration notes.

## Development checks

Install the development tools and run the same checks used by GitHub Actions:

```bash
uv sync --locked --group dev
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync python -m pytest -q
uv run --no-sync python scripts/validate_examples.py

# From the repository root, install the pre-commit hooks:
uv run --project adk-guide --group dev pre-commit install --config .pre-commit-config.yaml
```

The default CI matrix covers Python 3.11–3.14 and does not use API keys or call live models. The example catalogue is in `examples/manifest.json`; its validator checks paths, metadata, declared environment variables and Python syntax without executing examples. Optional integration extras are validated separately from the core job.

For local credentials, copy `.env.example` to `.env` and fill only the values needed for the selected example. `.env` is ignored by Git.

## Observability, tracing and cost estimates

The observability example uses ADK callbacks and OpenTelemetry to capture run/model/tool latency, status, tool retry attempts, provider token usage and optional cost estimates. It uses ADK's local SQLite span exporter and a metadata-only JSONL sink; no hosted telemetry vendor is required.

- Example: `examples/observability/agent.py`
- Guide: [Observability, Tracing and Cost](docs/observability.md)
- Notebook: `notebook_examples/10_observability.ipynb`

Run the offline tests with no credentials:

```bash
uv run --no-sync python -m pytest tests/test_observability.py -q
```

The model-backed run requires credentials. Prompt and response content capture is explicitly disabled. Cost remains unknown unless you supply explicit per-model token rates; estimates are not invoices.

## End-to-end research and evidence assistant

The flagship reference project composes local SQLite FTS5 retrieval with host-enforced security boundaries, metadata-only observability, bounded execution and optional one-time-approved report export. Its offline path returns a provenance-preserving evidence ledger from synthetic fixtures; it does not claim that source membership proves a generated claim.

- Project guide: [Research and Evidence Assistant](examples/reference_project/README.md)
- Architecture and trust boundaries: [Reference project architecture](examples/reference_project/architecture.md)
- Offline CLI: [examples/reference_project/cli.py](examples/reference_project/cli.py)
- Optional model-backed ADK agent: [examples/reference_project/agent.py](examples/reference_project/agent.py)
- Notebook: [notebook_examples/12_reference_project.ipynb](notebook_examples/12_reference_project.ipynb)
- Deterministic evaluation: [scripts/evaluate_reference_project.py](scripts/evaluate_reference_project.py)

The offline demonstration requires no API key, hosted database, VM or paid service. The optional synthesis agent requires model credentials and must be evaluated separately.
