# ADK SDK compatibility and migration baseline

**Last verified:** 2026-11-30  
**Purpose:** Record the upstream SDK state used to plan this repository's modernization. This is a snapshot, not a promise that the listed versions remain the newest after this date.

## Supported project baseline

| Area | Project policy | Reason |
|---|---|---|
| Python | Python `>=3.11` | The current official ADK Python package requires Python 3.11 or later. |
| Python ADK | `google-adk>=2.15.1,<3.0` | 2.15.1 is the latest stable release verified on 2026-11-30 (released 2026-11-24). Keep the lockfile committed and update deliberately. |
| Google Gen AI SDK | `google-genai>=2.34,<3.0` | Directly used by examples; ADK 2.15.1 requires the 2.34 line. The upper bound avoids the documented Gen AI SDK 3.x breaking changes. |
| A2A | `uv sync --extra a2a` | Uses the official ADK A2A extra plus `a2a-sdk>=1,<2` to select the current protocol SDK line. |
| MCP | `uv sync --extra mcp` | Uses the official ADK MCP extra plus `mcp>=2,<3`; new server examples use the MCP 2.x `MCPServer` API. |
| Database sessions | `uv sync --extra db` | SQLAlchemy-backed `DatabaseSessionService` is optional; local in-memory and SQLite memory examples do not need this extra. |
| GCS artifacts | `uv sync --extra gcs` | Google Cloud Storage artifact backend is optional; local file/in-memory artifacts do not need this extra. |
| Agent Platform | `uv sync --extra agent-platform` | Cloud/deployment dependencies remain optional and are not installed for local examples. |

The repository is an example collection, not a distributable Python package. `tool.uv.package = false` prevents `uv sync` from trying to build a wheel for a project that has no Python package directory.

## Upstream language SDK snapshot

| Language | Upstream state checked on 2026-11-30 | Current repository state | Required follow-up |
|---|---|---|---|
| Python | ADK 2.15.1; Python 3.11+ | Updated project baseline: locked ADK 2.15.1 and Google Gen AI SDK 2.34.0; current Python examples and regression suite are maintained against this line. | Keep the lockfile committed; validate workflow, event, state and persistence behaviour when upgrading. |
| TypeScript | @google/adk 2.5.0 and @google/adk-devtools 2.5.0; official quickstart requires Node.js 24.13.0+ and npm 11.8.0+ | Updated in ADK-15 TypeScript PR: exact ADK/devtools 2.5.0, lockfile committed, NodeNext ESM config | All four Blog 05 samples type-check and build without model credentials; event helper, Zod-based FunctionTool and plugin APIs migrated. |
| Go | ADK Go v2.8.0 released 2026-11-16; Go 1.26.10+ required | Updated in ADK-15 Go PR: module google.golang.org/adk/v2 v2.8.0, Go 1.26.10 directive and committed go.sum | All four examples compile; deterministic tool tests, vet and race tests run without model credentials. |
| Java | ADK Java 1.15.0 release on 2026-11-18; Java 17+ and Maven 3.9+ | Updated in ADK-15 Java PR: com.google.adk:google-adk:1.15.0, Java 17 compiler target, standalone Maven project and Maven Wrapper 3.9.11 | Maven clean verify compiles the agent and runs offline timezone/tool tests; model-backed execution remains opt-in. Java has its own release line; do not infer Java 2.0 from Python/Go/TypeScript 2.0. |

### Upstream references

- [ADK Python releases](https://github.com/google/adk-python/releases)
- [ADK Python package metadata and supported Python versions](https://github.com/google/adk-python/blob/main/pyproject.toml)
- [ADK 2.0 release and migration guide](https://github.com/google/adk-docs/blob/main/docs/2.0/index.md)
- [ADK Go releases](https://github.com/google/adk-go/releases)
- [ADK Go quickstart and toolchain requirements](https://adk.dev/get-started/go/)
- [ADK Go installation and toolchain requirements](https://github.com/google/adk-go)
- [ADK TypeScript quickstart and runtime requirements](https://adk.dev/get-started/typescript/)
- [ADK TypeScript releases](https://github.com/google/adk-js/releases)
- [MCP Toolbox for Databases](https://googleapis.github.io/mcp-toolbox/)
- [ADK Java quickstart and Java/Maven requirements](https://adk.dev/get-started/java/)
- [ADK Java 1.15.0 release](https://github.com/google/adk-java/releases/tag/v1.15.0)
- [ADK Java releases](https://github.com/google/adk-java/releases)

## Protocol SDK snapshot

| Protocol SDK | Locked version verified on 2026-11-30 | Project constraint | Integration |
|---|---|---|---|
| MCP Python SDK | 2.3.0 | `mcp>=2.0,<3.0` | ADK `McpToolset`, local stdio and remote Streamable HTTP |
| A2A SDK | 1.3.1 | `a2a-sdk>=1.0,<2.0` | ADK `to_a2a` server and `RemoteA2aAgent(use_legacy=False)` client |

These SDKs are optional. Their versions are deliberately selected by explicit extras so the default Python install remains lightweight.

## Python 1.x to 2.x migration risks found in this repository

The official migration guide identifies several changes that are directly relevant to the existing examples:

1. **Event schema and persistence:** ADK 2.0 adds `node_info` and `output` to events. Custom session stores with rigid columns and downstream strict JSON validators need a schema update.
2. **Custom execution:** `BaseAgent` is now a workflow node. Custom overrides of 1.x execution methods such as `_run_async_impl()` are no longer the correct workflow execution mechanism and may be bypassed. The custom orchestrator sample must be redesigned using supported workflow nodes/callbacks.
3. **Event emission:** Directly appending to session event lists or manually calling internal enqueue methods bypasses workflow-runtime control. Custom nodes should yield events through supported APIs.
4. **Retries and HITL:** Broad `except Exception` blocks can hide failures from framework retry handling. Catching `BaseException` can swallow workflow interruption signals used for human input.
5. **Workflow semantics:** Python `SequentialAgent`, `ParallelAgent` and `LoopAgent` template agents are deprecated in favour of `Workflow` graphs. New Python examples use `Workflow`, `START`, `JoinNode` and conditional routes. Do not describe a sequential/parallel composition as an arbitrary DAG unless the code actually builds a graph with dependencies and routes.

The example inventory distinguishes syntax-only validation, construction tests and behavioural execution tests. Import or compile success alone does not prove semantic compatibility; consult the per-example evidence before reusing a historical sample.

## Interactions API dependency decision

The current Interactions API documentation supports the unified Google Gen AI SDK (`google-genai` Python 2.3.0 or later) and explicitly says the legacy `google-generativeai` SDK does not support the Interactions API. The project therefore declares `google-genai` directly and does not install `google-generativeai` in the default environment. The Blog 04 Interactions examples have been migrated to `from google import genai` and the current `client.aio.interactions` interface. The private `interactions-api-transport` package has been removed; the ADK integration uses ordinary `FunctionTool` wrappers around the public SDK.

Reference: [Interactions API supported SDKs](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/interactions) and [Python Gen AI SDK Interactions guide](https://googleapis.github.io/python-genai/index.html#interactions).

## Optional dependency policy

- Core local examples install with `uv sync`.
- A2A examples install with `uv sync --extra a2a`.
- MCP examples install with `uv sync --extra mcp`.
- SQLAlchemy-backed persistent sessions install with `uv sync --extra db`; this is intentionally excluded from the default install.
- Google Cloud Storage artifact storage installs with `uv sync --extra gcs`; this is intentionally excluded from the default install.
- Agent Platform deployment examples install with `uv sync --extra agent-platform`.
- Jupyter walkthroughs install with `uv sync --extra notebooks`; notebook execution is validated in a separate optional CI job and does not affect the core install.
- The grounded RAG baseline uses Python stdlib SQLite FTS5; no vector database or embedding service is required.
- Do not add `google-generativeai` or the old `google-cloud-aiplatform[agent_engines]` line alongside the ADK 2.15.1 baseline: their Google Gen AI dependency constraints conflict with `google-genai>=2.34`.
- LiteLLM is not a direct dependency of the core examples. If an optional integration brings it transitively, use the lockfile and current upstream constraints rather than carrying a stale direct pin for the March 2026 1.82.7/1.82.8 incident.
- Private-index dependencies must never block the default install or credential-free CI.

## Validation performed for this baseline

- `uv lock`: passed; lockfile now resolves ADK 2.15.1 and Google Gen AI SDK 2.34.0.
- `uv sync --locked`: passed for the default environment.
- `uv sync --locked --extra a2a`: passed; A2A imports passed.
- `uv sync --locked --extra mcp`: passed; MCP and core ADK imports passed.
- `uv sync --locked --extra agent-platform`: passed; `google.cloud.aiplatform` and Agent Platform package imports passed.
- `python -m compileall` over the maintained Python sample folders: passed.
- `uv lock --check`: passed.
- Live model calls and cloud deployment were not run; no API credentials were used.

The baseline dependency validation ran on Python 3.12.7 selected by uv. The ADK-15 language implementations were subsequently validated locally with their required toolchains: Go tests/build/vet/race checks, TypeScript clean install/type-check/build, and Java Maven clean verify (including offline verification and five JUnit tests). The repository Python regression suite passed with 205 tests and 2 skips; the catalogue validator checked 58 examples. These are local results; consult GitHub Actions for the status of any specific remote workflow run.
