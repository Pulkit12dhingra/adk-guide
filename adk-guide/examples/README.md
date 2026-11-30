# Example catalogue

`manifest.json` is the machine-readable index of every code sample in this repository. It records the language, path, status, prerequisites, environment variables, intended run command and validation mode.

## Status values

- `ready-for-behavioural-tests`: setup is known, but the example still needs automated behaviour tests before being considered fully verified.
- `optional`: requires an optional dependency extra, local server or cloud account.
- `needs-migration`: the sample needs an API/runtime migration before it can be treated as current.
- `blocked`: no supported run command is claimed until a dependency or build path is resolved.

## Validation modes

- `python_compile`: parse the Python source to catch syntax errors. This does not import or execute the sample.
- `deferred`: build/run validation belongs to the relevant language migration task.

Run the validator from the `adk-guide/` directory:

```bash
uv run --no-sync python scripts/validate_examples.py
```

The validator checks duplicate IDs, allowed language/status/validation values, path containment and existence, environment-variable declarations against `.env.example`, runnable/blocked command consistency and Python syntax. It deliberately does not execute samples, start subprocesses, connect to external services or call models.

## Cross-language examples

The Go Blog 03 examples now target ADK Go v2.8.0 and Go 1.26.10+. They cover Google Search, schema-inferred custom function tools, a real remote A2A agent, and MCP Toolbox over Streamable HTTP. Run cd blog_03_adk_for_go && go test ./... && go vet ./... for credential-free compile and unit checks. The database sample requires an explicit read-only tool allowlist and user confirmation; see [the Go examples guide](../blog_03_adk_for_go/README.md).

The TypeScript Blog 05 examples target ADK/devtools 2.5.0. Run cd blog_05_adk_for_typescript && npm ci && npm run typecheck && npm run build for credential-free validation. Model-backed execution remains optional.

## Java example

The Java Blog 02 sample is a standalone Maven project using ADK Java 1.15.0 and a Java 17 compiler target. No global Maven installation is needed: run cd blog_02_python_v1_java_google_io && ./mvnw -B clean verify. Its deterministic tests do not need a model key; set GOOGLE_API_KEY only when running the agent. See the Java example guide (../blog_02_python_v1_java_google_io/README.md).

## New ADK 2.x examples

The `fundamentals/`, `tools/` and `structured_output/` folders contain current Python examples using `Agent`, `FunctionTool` and Pydantic-backed `output_schema`. Tool implementations are deterministic and independently testable. The weather function uses fixtures only; it is not a live weather API.

The `sessions/` and `memory/` folders demonstrate scoped state, persistent sessions and SQLite-backed memory. Persistent SQLAlchemy sessions require `uv sync --locked --group dev --extra db`; SQLite memory uses the core dependency. The SQLite memory implementation currently does not support individual memory deletion.

The `rag/` folder demonstrates a local SQLite FTS5 retrieval pipeline with deterministic chunking, mandatory tenant filters, metadata/freshness filters, BM25 ranking, stable source IDs, deletion and a retrieval-only ADK agent. It requires no embedding model or hosted vector database. See [the RAG examples guide](rag/README.md) and [the step-by-step notebook](../notebook_examples/07_grounded_rag.ipynb). Run `uv run python -m examples.rag.ingest_fixtures` for offline ingestion and `uv run python -m scripts.evaluate_rag` for the deterministic Recall@k/MRR fixture benchmark; the model-backed agent requires provider credentials.

The `security/` folder demonstrates application-enforced tool allow-lists, trusted session/tenant/role context, strict tool argument validation, one-time approvals, bounded resource usage, pseudonymous audit events and best-effort secret redaction. Run `uv run --no-sync python -m pytest tests/test_security_guardrails.py -q`; the model-backed agent requires credentials. See [the security guide](../docs/security-guardrails.md) and [security notebook](../notebook_examples/09_security_guardrails.ipynb).

The `deployment/` folder contains a containerized ADK FastAPI server with health/readiness probes, bearer auth, request-size limits, secret injection and a non-root read-only Dockerfile. The container smoke test runs in GitHub Actions; no cloud deployment is performed. See [the deployment guide](../docs/deployment.md).
The `resilience/` folder demonstrates bounded retries, idempotency, local application-level checkpoint/resume, fixed worker pools, deadlines, cancellation and graceful shutdown. The long-running job example is credential-free; the ADK Runner deadline example requires credentials. See [the resilience guide](../docs/resilience-and-long-running-workflows.md) and [notebook](../notebook_examples/11_resilience.ipynb).

The repository-level `evaluation/` package and `scripts/evaluate_agents.py` provide deterministic tool-choice, task, routing, retrieval and attribution regression checks. See [the evaluation guide](../evaluation/README.md) and [the notebook walkthrough](../notebook_examples/08_agent_evaluation.ipynb).

When adding an example, update this manifest in the same PR and add a test/validation path appropriate to the language. Never mark a sample ready solely because it compiles or imports.

The `observability/` folder demonstrates ADK plugin callbacks, metadata-only structured events, explicit token-cost estimation and ADK OpenTelemetry spans stored locally in SQLite. Prompt/tool content capture is disabled. The model-backed agent requires credentials; the tests and notebook are offline. See [the observability guide](../docs/observability.md) and [notebook](../notebook_examples/10_observability.ipynb).

The reference_project folder composes local RAG, host-enforced security, metadata-only observability and approval-gated report export into a single research/evidence assistant. The offline path is deterministic and credential free; the optional ADK agent is model-backed. See the project guide, architecture and notebook.
