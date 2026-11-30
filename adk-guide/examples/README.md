# Example catalogue

**manifest.json** is the machine-readable index of every registered code sample in this repository. It records the language, path, status, prerequisites, environment variables, intended run command and validation mode.

## Status values

- **ready-for-behavioural-tests**: the example has a known setup and run path, but its behaviour is not fully certified by automated tests. Check the evidence in the compatibility inventory.
- **optional**: requires an optional dependency extra, local service, notebook environment or cloud account.
- **partial**: a supported API/pattern is demonstrated, but an explicitly documented lifecycle or integration step is not complete.
- **needs-migration**: the sample still requires an API/runtime migration before it can be recommended as current.
- **blocked**: no supported run command is claimed until a dependency or build path is resolved.

## Validation modes

- **python_compile**: parse the Python source to catch syntax errors. This does not import or execute the sample.
- **deferred**: build/run validation belongs to the relevant language workflow or optional integration job.

Run the validator from the adk-guide directory:

```bash
uv run --no-sync python scripts/validate_examples.py
```

The validator checks duplicate IDs, allowed language/status/validation values, path containment and existence, environment-variable declarations against .env.example, runnable/blocked command consistency and Python syntax. It deliberately does not execute samples, start subprocesses, connect to external services or call models.

## Cross-language examples

### Go

The Go Blog 03 examples target ADK Go v2.8.0 and Go 1.26.10+. They cover Google Search, schema-inferred custom function tools, a real remote A2A agent, and MCP Toolbox over Streamable HTTP.

```bash
cd blog_03_adk_for_go
go test ./...
go test -race ./...
go vet ./...
```

The database sample requires an explicit read-only tool allowlist and user confirmation. See the [Go examples guide](../blog_03_adk_for_go/README.md).

### TypeScript

The TypeScript Blog 05 examples target ADK/devtools 2.5.0. Their migration is complete; the manifest status remains ready-for-behavioural-tests because type-check/build validation is not a substitute for comprehensive behavioural tests.

```bash
cd blog_05_adk_for_typescript
npm ci
npm run typecheck
npm run build
```

Model-backed execution remains optional. See the [TypeScript examples guide](../blog_05_adk_for_typescript/README.md).

### Java

The Java Blog 02 sample is a standalone Maven project using ADK Java 1.15.0 and a Java 17 compiler target. No global Maven installation is needed.

```bash
cd blog_02_python_v1_java_google_io
./mvnw -B -ntp clean verify
```

Its deterministic tests do not need a model key; set GOOGLE_API_KEY only when running the agent. See the [Java example guide](../blog_02_python_v1_java_google_io/README.md).

## Current Python examples

The fundamentals/, tools/ and structured_output/ folders contain current Python examples using Agent, FunctionTool and Pydantic-backed output_schema. Tool implementations are deterministic and independently testable. The weather function uses fixtures only; it is not a live weather API.

The sessions/ and memory/ folders demonstrate scoped state, persistent sessions and SQLite-backed memory. Persistent SQLAlchemy sessions require the db extra; SQLite memory uses the core dependency. The SQLite memory implementation currently does not support individual memory deletion.

The rag/ folder demonstrates local SQLite FTS5 retrieval with deterministic chunking, tenant filters, stable source IDs, deletion and retrieval evaluation. It requires no embedding model or hosted vector database. See the [RAG guide](rag/README.md) and [RAG documentation](../docs/grounded-rag.md).

The security/ folder demonstrates application-enforced tool allow-lists, trusted session/tenant/role context, strict argument validation, one-time approvals, bounded resource usage, pseudonymous audit events and best-effort secret redaction. Run the security guardrail test module; see the [security guide](../docs/security-guardrails.md).

The deployment/ folder contains a containerized ADK FastAPI server with health/readiness probes, bearer auth, request-size limits, secret injection and a non-root read-only Dockerfile. The container smoke test runs in GitHub Actions; no cloud deployment is performed. See the [deployment guide](../docs/deployment.md).

The resilience/ folder demonstrates bounded retries, idempotency, local application-level checkpoint/resume, fixed worker pools, deadlines, cancellation and graceful shutdown. See the [resilience guide](../docs/resilience-and-long-running-workflows.md).

The repository-level evaluation/ package and scripts/evaluate_agents.py provide deterministic tool-choice, task, routing, retrieval and attribution regression checks. See the [evaluation guide](../evaluation/README.md).

The observability/ folder demonstrates ADK plugin callbacks, metadata-only structured events, explicit token-cost estimation and local OpenTelemetry spans. Prompt/tool content capture is disabled. See the [observability guide](../docs/observability.md).

The reference_project/ folder composes local RAG, host-enforced security, metadata-only observability and approval-gated report export into a single research/evidence assistant. The offline path is deterministic and credential-free; the optional ADK agent is model-backed. See the [project guide](reference_project/README.md), [architecture](reference_project/architecture.md) and [notebook](../notebook_examples/12_reference_project.ipynb).

## Adding an example

When adding an example, update this manifest in the same PR and add a test/validation path appropriate to the language. Do not mark a sample ready solely because it compiles or imports. Update the relevant README and compatibility inventory, and run both repository validators.

The `workflows/` folder includes a host-side ADK tool-confirmation adapter. It demonstrates explicit reviewer decisions, correct synthetic `adk_request_confirmation` responses and resuming the same invocation; its deterministic tests use a fake model. The local terminal reviewer ID is not authentication. See the [human approval guide](../docs/human-approval.md).
