# Contributing

Thanks for improving the Google ADK Guide. Keep changes focused, reproducible and independently reviewable.

## Before changing an example

1. Read the [documentation index](adk-guide/docs/README.md) and the relevant example's README.
2. Check the [SDK compatibility matrix](adk-guide/docs/compatibility-matrix.md) and the official upstream release notes/documentation.
3. Confirm the example's actual runtime, API and optional dependencies. Do not infer feature parity or version parity across Python, Go, TypeScript and Java.
4. Keep the default path deterministic and credential-free. Put live model calls, hosted services and deployment steps behind explicit opt-in instructions.
5. Keep cloud costs bounded. A paid VM or always-on service must never be required for the default workflow.

## Required documentation updates

When adding or changing an example, update these in the same pull request:

- The relevant folder README with prerequisites, install/build/test/run commands and limitations.
- `adk-guide/examples/manifest.json` with a unique ID, exact path, language, status, prerequisites, environment variables, run command and validation mode.
- `adk-guide/examples/README.md` if the catalogue's structure or status guidance changes.
- The compatibility matrix when SDK versions or runtime requirements change.
- The relevant topic guide and `adk-guide/docs/README.md` when a new guide is added.
- The root README only when the user entry point or supported project workflow changes.

Do not mark an example as current merely because it parses, imports or compiles. Use the manifest status that accurately describes its validation state. A partial example must say what is missing.

## Local checks

From the repository root:

```bash
cd adk-guide
uv sync --locked --group dev
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync python -m pytest -q
uv run --no-sync python scripts/validate_examples.py
uv run --no-sync python scripts/validate_docs.py
```

For language-specific changes, also run the corresponding checks from the repository root.

### Go

```bash
cd adk-guide/blog_03_adk_for_go
go test ./...
go test -race ./...
go vet ./...
```

### TypeScript

```bash
cd adk-guide/blog_05_adk_for_typescript
npm ci
npm run typecheck
npm run build
```

### Java

```bash
cd adk-guide/blog_02_python_v1_java_google_io
./mvnw -B -ntp clean verify
```

Run the relevant optional integration tests when changing MCP, A2A, database sessions, notebooks or deployment. The CI workflows are the source of truth for exact automated commands.

## Dependency update automation

Dependabot checks the maintained dependency ecosystems on a staggered schedule:

- Python (`uv.lock`), Go modules, npm, Maven, Docker base images and GitHub Actions: weekly.
- pre-commit hook revisions: monthly.

Dependency update pull requests are not auto-merged. Review the proposed version changes, inspect upstream release notes, and run the matching language checks before merging. For Python updates, preserve `uv.lock` and verify `uv lock --check` plus the core and relevant optional-extra test suites. SDK version changes must also update `adk-guide/docs/compatibility-matrix.md` and the example compatibility inventory when behaviour or runtime support changes.

The Dependabot configuration schedules version updates; security alerts and security-update pull requests are separately controlled by the repository's Dependabot security settings. Do not assume this file enables those settings.

## Credentials and data

- Never commit API keys, access tokens, private keys, customer data or private documents.
- Use synthetic fixtures in tests and notebooks.
- Do not make a default test call a live model or paid external service.
- Keep `.env` local; update `.env.example` when a new environment variable is introduced.
- Clearly distinguish authentication, authorization, tool allow-lists and human approval. One does not replace another.

## Pull request expectations

- Keep one independently reviewable task per PR.
- Include scope, rationale, implementation details, exact validation commands/results and known limitations.
- Cite official upstream sources for version/API claims.
- Do not claim remote CI passed unless GitHub reports a successful run.
- Preserve historical attribution and avoid unrelated blog-site changes.
- Do not merge without explicit review and approval.
