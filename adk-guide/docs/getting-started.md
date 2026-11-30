# Getting started

This guide takes you from a clean checkout to a local ADK example without requiring model credentials or cloud infrastructure.

## Requirements

- Python 3.11 or later
- [uv](https://docs.astral.sh/uv/)
- Git

The project is an example collection, not an installable Python package. Its committed `uv.lock` pins the resolved environment.

## Install the Python environment

From the repository root:

```bash
cd adk-guide
uv sync --locked --group dev
```

The first sync downloads the locked dependencies. It does not require an API key.

## Run a credential-free example

Run the end-to-end research/evidence CLI against synthetic fixtures:

```bash
uv run python -m examples.reference_project.cli \
  --question "What checks are required before a production deployment is released?"
```

The local path uses SQLite FTS5 and fixture documents. It does not call a model, require a hosted database, or write to a cloud service.

Other credential-free starting points:

```bash
# Core agent/tool contract tests (mocked; no live model)
uv run --no-sync python -m pytest tests/test_core_examples.py -q

# Local grounded retrieval demo
uv run python -m examples.rag.ingest_fixtures
uv run python -m examples.rag.local_rag

# Deterministic mock evaluation
uv run python -m scripts.evaluate_agents mock

# Entire offline regression suite
uv run --no-sync python -m pytest -q
```

## Run a model-backed example (optional)

Only when you want to make a real provider request, configure the credentials required by that example. For a Google Gen AI API key:

```bash
export GOOGLE_API_KEY="your-api-key"
uv run python -m examples.fundamentals.agent_basics
```

Alternatively, examples configured for Vertex AI may use Application Default Credentials and the documented Vertex AI environment variables. Check the specific example README and `.env.example`; do not set unrelated credentials globally.

Live model calls may incur cost and are not part of the default tests or CI.

## Optional integrations

Install only the extras required for the selected example:

```bash
uv sync --locked --group dev --extra mcp
uv sync --locked --group dev --extra a2a
uv sync --locked --group dev --extra db
uv sync --locked --group dev --extra gcs
uv sync --locked --group dev --extra agent-platform
uv sync --locked --group dev --extra notebooks
```

These commands are alternatives, not a requirement to install every integration. See [the compatibility matrix](compatibility-matrix.md) for what each extra enables.

## Other languages

- [Go examples](../blog_03_adk_for_go/README.md): Go 1.26.10+, `go test ./...`, `go vet ./...`.
- [TypeScript examples](../blog_05_adk_for_typescript/README.md): Node.js 24.13.0+, npm 11.8.0+, `npm ci`, `npm run typecheck`, `npm run build`.
- [Java example](../blog_02_python_v1_java_google_io/README.md): JDK 17+, `./mvnw -B clean verify`.

Each language uses its own SDK release line. See [the compatibility matrix](compatibility-matrix.md); do not assume the major versions are aligned.

## Next steps

- Browse the [example catalogue](../examples/README.md).
- Read the [core agent patterns](core-agent-patterns.md) and [workflow graph guide](workflow-graphs.md).
- Review the [migration guide](migration-guide.md) before adapting older tutorials.
- Run the [contributor checks](../../CONTRIBUTING.md) before opening a change.
