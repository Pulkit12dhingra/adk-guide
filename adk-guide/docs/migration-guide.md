# SDK migration guide

This guide records the migration decisions used by the examples as of **November 30, 2026**. SDKs evolve independently; always re-check the [compatibility matrix](compatibility-matrix.md) and official upstream release notes before upgrading.

## Supported language baselines

| Language | SDK baseline | Toolchain | Project guidance |
|---|---|---|---|
| Python | `google-adk 2.15.1`; `google-genai 2.34.0` lock resolution | Python 3.11+; uv | Current Python examples use ADK 2.x APIs. |
| Go | `google.golang.org/adk/v2 2.8.0` | Go 1.26.10+ | Use the v2 module path and package layout. |
| TypeScript | `@google/adk 2.5.0`; `@google/adk-devtools 2.5.0` | Node.js 24.13.0+; npm 11.8.0+ | Use ESM/NodeNext and the committed npm lockfile. |
| Java | `com.google.adk:google-adk:1.15.0` | Java 17+; Maven 3.9+ (Wrapper 3.9.11) | Java has an independent release line; do not infer a Java 2.x version from other SDKs. |

These are dated project baselines, not claims that each version will remain the latest. Exact upstream links and validation notes are in the [compatibility matrix](compatibility-matrix.md).

## Python ADK 1.x to 2.x

The migration from Python ADK 1.x to 2.x is more than a dependency bump. The following changes affect this repository's examples and application code.

### Workflow composition

- The old `SequentialAgent`, `ParallelAgent` and `LoopAgent` template patterns are deprecated in favour of graph-based `Workflow` composition.
- Current examples use typed nodes, `START`, explicit edges/routes and `JoinNode` for fan-in.
- A sequential pipeline is not automatically a general DAG. Document the graph that the code actually builds.

### Custom agents and event emission

- `BaseAgent` participates as a workflow node. Do not carry forward 1.x custom execution overrides such as `_run_async_impl()` as if they were the supported workflow contract.
- Custom nodes should emit events through supported workflow APIs. Direct mutation of session event lists or internal enqueue methods bypasses runtime control.
- Review custom session stores and strict event JSON schemas for the newer event fields, including `node_info` and `output`.

### Exceptions, retries and human approval

- Avoid broad exception handling that hides retryable failures from the runtime.
- Do not catch `BaseException` around workflow execution; interruption signals may be used for human-in-the-loop control.
- A confirmation request is not the same as a completed approval/resume flow. The host application must receive the request, authenticate the approver, resolve it, and resume or reject the operation.

### State and persistence

- Re-test session state hand-off, user/app/session scopes and persistence behaviour. Import compatibility alone does not establish behavioural compatibility.
- Update custom persistence schemas before accepting newer event shapes.
- Keep persistence optional for local examples; document database, migrations, retention and multi-process boundaries.

### Interactions API

- Use the unified `google-genai` SDK and its public Interactions API surface for the Blog 04 examples.
- Do not reintroduce the legacy `google-generativeai` SDK or private `interactions-api-transport` package.
- Treat server-stored interactions, background execution and managed Deep Research availability as provider/project capabilities; keep live calls out of deterministic CI.

## Go ADK v1 to v2

- The module path is `google.golang.org/adk/v2`; update imports and `go.mod` together.
- Use the Go toolchain version required by the current upstream release (the repository baseline is Go 1.26.10).
- Keep `go.sum` committed and run `go test ./...`, `go test -race ./...` and `go vet ./...`.
- A2A and MCP integrations are separate optional patterns. The database example uses Streamable HTTP, an explicit tool allow-list and per-call confirmation; none of these replaces database-side authorization.
- Do not infer that all Python ADK capabilities exist in Go. Record gaps rather than building speculative compatibility shims.

## TypeScript ADK 2.x

- Use the committed `package-lock.json` and `npm ci` for reproducible installs.
- The examples use NodeNext ESM configuration, current `isFinalResponse(event)` response detection, Zod-backed object schemas for `FunctionTool`, and the current `BasePlugin` lifecycle.
- Run `npm run typecheck` and `npm run build` without credentials. Model-backed execution is a separate opt-in.
- Do not execute code or shell commands supplied by a model. The code-inspection example intentionally limits itself to metadata.

## Java ADK

- Java's release version is independent of Python, Go and TypeScript. The maintained sample pins `com.google.adk:google-adk:1.15.0`.
- Compile for Java 17 and use the committed Maven Wrapper; no global Maven install is needed.
- Run `./mvnw -B -ntp clean verify`. Deterministic timezone/tool tests require no API key.
- The model-backed agent uses an in-memory runner/session and is not a persistent multi-user service.

## Dependency and compatibility policy

- Keep the default Python environment focused on local examples. MCP, A2A, database, GCS, Agent Platform and notebook dependencies are optional extras.
- Commit lockfiles for reproducible installs: `uv.lock`, Go `go.sum`, TypeScript `package-lock.json`, and the Java Maven Wrapper/project descriptor.
- Do not manually add a transitive dependency just to silence an import error. Check upstream constraints and resolve the lockfile deliberately.
- Prefer public, supported APIs. If a feature is not supported in one language, document the limitation rather than inventing parity.
- Keep tests offline, deterministic and credential-free by default. Live model calls and cloud deployment are opt-in.

## Upgrade checklist

1. Read the official release notes and migration guide for the target SDK.
2. Confirm the minimum language runtime and package manager version.
3. Update the dependency constraint and lockfile together.
4. Migrate code using public APIs; remove deprecated/private interfaces.
5. Add deterministic tests for success, invalid inputs, errors, cancellation and state boundaries.
6. Run the language-specific build/test/vet/type-check commands.
7. Update the compatibility matrix, example inventory, manifest and relevant READMEs in the same PR.
8. Record untested live-provider/cloud behaviour as a limitation; do not imply it was validated.

## Historical examples

The `blog_*` folders preserve source chronology and attribution. Some code is modernized, some is optional, and some is intentionally incomplete or historical. Check each folder README and the [example-by-example inventory](example-compatibility.md) before copying a sample into a production application.
