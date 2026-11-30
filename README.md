# Google ADK Guide

A reproducible, multi-language collection of Google Agent Development Kit (ADK) examples, migration notes, tests and production-oriented reference patterns.

This repository keeps the original blog/tutorial chronology while separating it from the maintained examples and current SDK guidance. The main project lives in [adk-guide/](adk-guide/); the separate `query_automation/` project is outside this guide's scope.

## Start here

- **[Getting started](adk-guide/docs/getting-started.md)** — install the Python environment and run a credential-free example.
- **[Documentation index](adk-guide/docs/README.md)** — setup, architecture, testing, security, operations and migration guides.
- **[Current project overview](adk-guide/README.md)** — maintained examples and historical blog index.
- **[Example catalogue](adk-guide/examples/README.md)** — all 58 registered examples, prerequisites, run commands and validation status.
- **[SDK compatibility matrix](adk-guide/docs/compatibility-matrix.md)** — pinned SDK baselines and runtime requirements.
- **[Migration guide](adk-guide/docs/migration-guide.md)** — important API and runtime changes across language SDKs.
- **[Development history](adk-guide/docs/development-history.md)** — repository milestones with dates grounded in the Git history.
- **[Contributing](CONTRIBUTING.md)** — how to add or update examples safely.

## Quick start: Python

Requirements: Python 3.11 or later and [uv](https://docs.astral.sh/uv/).

```bash
cd adk-guide
uv sync --locked --group dev
uv run python -m examples.reference_project.cli --question "What checks are required before a production deployment is released?"
```

The reference-project CLI uses synthetic local fixtures and SQLite FTS5. It needs no API key, hosted database, VM or paid service. The first dependency sync requires network access; running the local demo does not call a model or external service.

Run the deterministic test suite and validators:

```bash
uv run --no-sync python -m pytest -q
uv run --no-sync python scripts/validate_examples.py
uv run --no-sync python scripts/validate_docs.py
```

## Other language examples

Each language has its own SDK version and toolchain. Install and validate from the relevant directory:

| Language | Requirements | Credential-free validation |
|---|---|---|
| Python | Python 3.11+, uv | `uv sync --locked --group dev && uv run --no-sync python -m pytest -q` |
| Go | Go 1.26.10+ | `cd adk-guide/blog_03_adk_for_go && go test ./... && go vet ./...` |
| TypeScript | Node.js 24.13.0+, npm 11.8.0+ | `cd adk-guide/blog_05_adk_for_typescript && npm ci && npm run typecheck && npm run build` |
| Java | JDK 17+ | `cd adk-guide/blog_02_python_v1_java_google_io && ./mvnw -B clean verify` |

Model-backed runs may require Google Gen AI credentials. Build, type-check and offline tests do not. See the [compatibility matrix](adk-guide/docs/compatibility-matrix.md) for the exact SDK baselines and upstream references.

## Project principles

- Default checks are deterministic, offline at runtime and credential-free.
- Examples state their prerequisites, optional dependencies and known limitations.
- SDK versions are verified against upstream sources and are not assumed to share version numbers across languages.
- Cloud deployments and live model evaluations are opt-in and cost-bounded.
- Historical source attribution is retained; old tutorials are not silently presented as current best practice.
- No paid VM or always-on cloud infrastructure is required for development or default CI.

## Scope

This README and the documentation under `adk-guide/` describe the Google ADK guide only. `query_automation/` is a separate project with its own dependencies and lifecycle.

## License and attribution

Original code and documentation authored for this repository are offered under the [MIT License](LICENSE). The repository also contains or refers to third-party SDKs, toolchain files and adaptations inspired by official Google ADK blog posts. Those materials are **not relicensed** by the root MIT license; their original licenses, copyright notices and attribution requirements continue to apply. See the [licensing and third-party materials guide](adk-guide/docs/licensing.md) and the [historical blog index](adk-guide/README.md#historical-blog-index) before reusing individual files.
