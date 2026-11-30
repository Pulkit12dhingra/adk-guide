# Example-by-example compatibility inventory

**Last audited:** 2026-11-30  
**Baseline:** ADK Python 2.15.1 / Google Gen AI SDK 2.34.0

This inventory separates syntax/import validation from behavioural validation. A file that compiles or whose imports resolve is not automatically considered compatible with the ADK 2.x workflow runtime.

## Python examples

| Example | Current classification | Evidence / issue | Remaining validation / limitation |
|---|---|---|---|
| Blog 01 `01_single_agent.py` | Syntax-checked; behavioural validation outstanding | Core `Agent`, runner, session and Google Search symbols are available in the 2.15.1 environment; syntax compilation passes. No live model call was made. | The manifest validates Python syntax only; no deterministic Runner execution test covers this historical sample yet. |
| Blog 01 `02_custom_tool_agent.py` | Syntax-checked; behavioural validation outstanding | Core tool/agent imports are available; syntax compilation passes. | The manifest validates Python syntax only; add mocked tool-contract tests before treating runtime behaviour as verified. |
| Blog 01 `03_multi_agent_system.py` | Needs behavioural validation | Uses `LlmAgent` and sub-agent composition; syntax compilation passes. | No dedicated deterministic delegation/handoff test currently covers this historical sample. |
| Blog 01 `04_streaming_agent.py` | Needs behavioural validation | Core streaming imports are available; syntax compilation passes. | No dedicated deterministic streaming-event test currently covers this historical sample. |
| Blog 01 `05_mcp_tool_agent.py` | Migrated to MCP 2.x | Delegates to a workspace-confined read-only `MCPServer` and current `McpToolset` client. | Local stdio handshake and tool invocation tests in `tests/test_mcp_a2a_integrations.py`. |
| Blog 02 `01_sequential_agent_pipeline.py` | Migrated to ADK 2.x Workflow | Uses three `Agent(mode="single_turn")` nodes in a `Workflow` sequence; no template workflow agent. | Construction tests assert the Workflow graph and node configuration; live model execution remains opt-in. |
| Blog 02 `02_parallel_agent_research.py` | Migrated to ADK 2.x Workflow | Three single-turn agents fan out in parallel, join at a `JoinNode`, then synthesize. | Construction tests assert parallel branches and the JoinNode; model-backed branch execution is not part of CI. |
| Blog 02 `03_deploy_to_agent_engine.py` | Optional cloud integration; migration review required | `vertexai` and `vertexai.preview.reasoning_engines` imports resolve with `--extra agent-platform`; `AdkApp` and `ReasoningEngine` symbols exist. No deployment was attempted. | Cloud deployment and remote lifecycle have not been exercised; verify current project/region support before use. |
| Blog 02 `04_agent_with_session_state.py` | Migrated to ADK 2.x Workflow | Four single-turn agent nodes share the workflow session and write named output keys. | Construction tests cover the Workflow and node configuration; session persistence and multi-user isolation are covered separately in the session test suite. |
| Blog 04 `01_basic_interactions_api.py` | Migrated to supported SDK | Uses `google-genai` `client.aio.interactions.create(model=..., input=...)` and `output_text`. | Offline helper tests in `tests/test_interactions_api.py`; live calls require credentials. |
| Blog 04 `02_stateful_conversation.py` | Migrated to supported SDK | Continues a server-stored conversation using `previous_interaction_id`; each request supplies its model. | Offline helper tests; live calls require stored interaction support. |
| Blog 04 `03_background_execution.py` | Migrated to supported SDK | Uses stored background interactions, bounded polling and cancellation on timeout. | Offline fake-client tests cover polling, terminal errors, cancellation and timeout. |
| Blog 04 `04_deep_research_agent.py` | Migrated; optional managed agent | Uses the managed Deep Research agent through the current Interactions API. Availability depends on project/region access. | Offline helper tests; no live research task was submitted. |
| Blog 04 `05_adk_with_interactions_adapter.py` | Migrated to public SDK adapter | Wraps Interactions API calls in async ADK `FunctionTool`s; no private transport or fabricated A2A bridge. | Agent construction tested with a fake client; live execution requires model and managed-agent access. |
| Blog 06 `01_loop_agent.py` | Migrated to ADK 2.x Workflow | Uses a conditional graph cycle with an explicit two-pass bound. | Offline workflow execution tests in `tests/test_workflow_patterns.py`. |
| Blog 06 `02_conditional_routing.py` | Migrated to ADK 2.x Workflow | Router sets `Context.route`; graph includes urgent, standard and default paths. | Offline workflow execution tests in `tests/test_workflow_patterns.py`. |
| Blog 06 `03_human_in_the_loop.py` | Current local confirmation/resume example; production identity remains host-owned | Uses `FunctionTool(require_confirmation=True)`, presents the original tool call to a separate reviewer, sends the synthetic `adk_request_confirmation` FunctionResponse and resumes the same invocation. | Offline fake-model tests cover approval, denial, one-time tool execution and fail-closed reviewer validation. Production identity, durable approval storage and protected UI/API remain consuming-application responsibilities. |
| Blog 06 `04_graph_workflow.py` | Migrated to a real graph workflow | Uses three parallel function nodes, `JoinNode` and a final aggregation node. | Offline fan-out/fan-in execution tests in `tests/test_workflow_patterns.py`. |
| Blog 06 `05_custom_orchestrator.py` | Migrated to graph-based routing | Replaces a custom `BaseAgent` execution override with a `Workflow` conditional router. | Offline route selection tests in `tests/test_workflow_patterns.py`. |

### Session and memory examples

| Example group | Current classification | Evidence / limitation | Remaining validation / limitation |
|---|---|---|---|
| `examples/sessions/state_scopes.py` | Current and offline-tested | Demonstrates session, `user:`, `app:` and `temp:` scopes using event state deltas. | Offline tests cover scoped state behaviour; production identity, authorization and multi-user concurrency remain application responsibilities. |
| `examples/sessions/persistent_sessions.py` | Current optional integration | Uses `DatabaseSessionService` with the official `db` extra and SQLite; tested across service recreation. | The sample is SQLite-focused; production database migrations, backups and concurrency controls are backend-specific. |
| `examples/memory/sqlite_memory.py` | Current local memory example | Uses `SqliteMemoryService`; explicit ingestion and keyword/full-text retrieval. It does not provide semantic vector search or individual memory deletion. | Evaluate managed/vector memory options in future memory/RAG work and deletion-capable backends in the security/privacy workstream. |

### Protocol integration examples

| Example group | Current classification | Evidence / limitation | Remaining validation / limitation |
|---|---|---|---|
| MCP protocol examples | Current optional integration | MCP SDK 2.3.0; `MCPServer`, `McpToolset`, stdio and Streamable HTTP. | Local stdio handshake, tool discovery and tool invocation tests run in the optional protocol CI job. |
| A2A protocol examples | Current optional integration | A2A SDK 1.3.1; `to_a2a` server and `RemoteA2aAgent(use_legacy=False)` client with the current integration extension. | Agent Card endpoint, protocol version and client integration configuration are tested locally; model-backed remote conversations are not run in CI. |

### Security guardrails

| Component | Current classification | Evidence / limitation | Remaining validation / limitation |
|---|---|---|---|
| `examples/security/guardrails.py` | Current and offline-tested | Fixed tool allow-list, role and tenant context, argument schema, one-time argument-bound approval, input/output/call/loop bounds, audit pseudonymization and common-secret redaction. | Extend the synthetic red-team corpus as additional tool classes are introduced. |
| `examples/security/secure_agent.py` | Current optional model-backed example | ADK 2.x agent exposes one read-only `FunctionTool`; trusted session mapping supplies tenant and role. No live model call is part of CI. | Validate host-specific authentication, data-layer ACLs and approval UI in consuming applications. |
| `notebook_examples/09_security_guardrails.ipynb` | Current optional notebook | Offline walkthrough of allow-list, injection, approval, redaction and ADK tool-schema boundaries. | Keep notebook and test coverage aligned. |

### Resilience and long-running workflows

| Component | Current classification | Evidence / limitation | Remaining validation / limitation |
|---|---|---|---|
| `examples/resilience/primitives.py` | Current and offline-tested | Bounded retry/deadline, payload-bound in-process idempotency, atomic local checkpoint files, bounded worker queue and graceful shutdown/flush. | Replace process-local stores with durable shared services in production applications. |
| `examples/resilience/runner.py` | Current ADK integration wrapper | Uses `Runner.run_async` abort signal, deadline, cancellation and cleanup wait; reports tasks that refuse to stop. | Validate provider-specific cancellation behaviour in each deployment. |
| `examples/resilience/agent_deadline.py` | Current optional model-backed example | Credential-gated ADK Runner example with an application-level deadline; no live call in CI. | Tune deadlines and I/O timeouts to the consuming service's SLOs. |
| `examples/resilience/long_running_job.py` | Current offline example | Demonstrates retry, idempotency, checkpoint/resume, bounded concurrency and graceful shutdown using synthetic operations. | Use durable idempotency and checkpoint storage for multi-process workloads. |
| `notebook_examples/11_resilience.ipynb` | Current optional notebook | Offline retry, idempotency, checkpoint, concurrency and cancellation examples. | Keep notebook and tested primitives aligned. |

### Evaluation harness

| Component | Current classification | Evidence / limitation | Remaining validation / limitation |
|---|---|---|---|
| `evaluation/runner.py` and `scripts/evaluate_agents.py` | Current and offline-tested | Versioned datasets, deterministic mock outputs, tool/routing/schema/task metrics, retrieval recall/MRR, source coverage, citation precision, latency/tokens/cost, threshold comparison and explicit live-adapter budget gate. | Add domain-specific datasets and provider adapters only with explicit cost controls. |
| `evaluation/baselines/adk_core_v1.json` | Versioned regression baseline | Committed machine-readable output for the five-case core dataset. | Update only with a dataset version change and reviewed rationale. |
| `notebook_examples/08_agent_evaluation.ipynb` | Current optional notebook | Runs deterministic metrics and fabricated-citation regression without provider calls. | Keep notebook and CLI outputs aligned. |

### Grounded RAG examples

| Example | Current classification | Evidence / limitation | Remaining validation / limitation |
|---|---|---|---|
| `examples/rag/ingest_fixtures.py` | Current and offline-tested | Idempotently ingests synthetic source documents into SQLite FTS5. | Expand fixtures and ingestion validation with future data-source connectors. |
| `examples/rag/local_rag.py` | Current and offline-tested | Tenant-scoped lexical retrieval, metadata filters, BM25 ranking, source IDs, citation membership and document deletion. | Add a semantic retriever behind the same interface only with a retrieval benchmark. |
| `examples/rag/rag_agent.py` | Current optional model-backed example | One fixed read-only retrieval tool; tenant is bound by application code; validates returned citation IDs. | Add groundedness/faithfulness evaluation and production auth in later work. |
| `scripts/evaluate_rag.py` | Current offline evaluation script | Reports document-level Recall@k and MRR against a small labelled synthetic fixture set. | Expand and independently review the evaluation corpus before drawing quality conclusions. |
| `notebook_examples/07_grounded_rag.ipynb` | Current optional notebook | Executes end-to-end offline with temporary SQLite data. | Add notebooks for other major patterns as those features are completed. |

## Other languages

| Example group | Current classification | Evidence / issue | Remaining validation / limitation |
|---|---|---|---|
| Go Blog 03 | Current SDK APIs; offline compile and tests verified | ADK Go v2.8.0, Go 1.26.10 directive, committed go.sum; all four examples compile. Custom timezone tools have deterministic tests; A2A uses the current remote-agent API; database tools use the current MCP toolset with an explicit allowlist and confirmation. | Keep go test ./..., go vet ./... and go test -race ./... as credential-free gates; service/model execution remains opt-in. |
| TypeScript Blog 05 | Current SDK APIs; offline type-check and build verified | ADK/devtools 2.5.0 with committed npm lockfile; all four samples pass strict TypeScript type-check and build. Migrated final-response checks to isFinalResponse, tools to Zod-backed object configuration, and event observation to BasePlugin. The code-inspection sample does not execute supplied code. | Keep npm ci, npm run typecheck and npm run build as credential-free gates; model-backed execution remains opt-in. |
| Java Blog 02 | Current SDK APIs; offline Maven build and tests verified | ADK Java 1.15.0, Java 17 compiler target, standalone Maven project and Maven Wrapper 3.9.11. Agent uses current LlmAgent, FunctionTool and InMemoryRunner APIs. Five deterministic tests cover city allowlisting, structured errors and daylight-saving-aware timezone output. | Keep ./mvnw -B clean verify as a credential-free gate; model-backed execution remains opt-in. |

## Validation boundary

- All maintained Python sample folders passed `python -m compileall` under the selected Python 3.12.7 environment.
- Core ADK imports passed against ADK 2.15.1; MCP imports passed with the MCP extra; A2A imports passed with the A2A extra; Agent Platform imports passed with the Agent Platform extra.
- This does not establish that all agent executions, remote deployments, Interactions API calls or cross-language builds work. Those require the task-specific tests listed above.


### Deployment and scaling

| Component | Current classification | Evidence / limitation | Remaining validation / limitation |
|---|---|---|---|
| `deployment/app.py` | Current offline-tested API wrapper | ADK FastAPI factory, liveness/readiness, startup configuration checks, shared bearer middleware and declared request-size cap. | Replace sample shared-token auth with an identity-aware gateway and per-user authorization for production. |
| `deployment/Dockerfile` | Container reference; CI-built | Multi-stage locked install, non-root UID, read-only runtime, bounded `/tmp`, writable `/data`, health check. | Pin base image digests and add image signing/scanning in a production release pipeline. |
| `.github/workflows/adk-deployment-container.yml` | Container smoke-tested in CI | Builds image and runs it read-only with fake credentials, health probes and API auth check. | Add deployment-specific integration tests only when a cloud target is selected. |
| `deployment/agents/health_demo/agent.py` | Current synthetic agent | No model call during container smoke tests. | Replace fixture with the consuming application's agent and tools. |

### Security guardrail examples

| Example | Current classification | Evidence / limitation | Remaining validation / limitation |
|---|---|---|---|
| `examples/security/guardrails.py` | Current deterministic controls | Host-side allow-list, role checks, argument validation, resource limits, approval, audit and redaction. | Add deployment-specific policy adapters where needed. |
| `examples/security/secure_agent.py` | Current optional model-backed agent | One read-only tool; trusted session-to-tenant mapping; model cannot choose tenant or register tools. | Add identity-provider and approval-UI adapters in a deployment reference project. |
| `examples/security/fixtures/red_team_cases.json` | Current synthetic corpus | Direct/indirect injection, tool escalation, cross-tenant, approval bypass, resource and secret leakage cases. | Expand with reviewed domain-specific adversarial cases. |
| `notebook_examples/09_security_guardrails.ipynb` | Current optional notebook | Offline examples of allow-list, redaction, approval and loop guards. | Keep aligned with the Python guardrail API. |

### Observability and tracing

| Component | Current classification | Evidence / limitation | Remaining validation / limitation |
|---|---|---|---|
| `examples/observability/plugin.py` | Current and offline-tested | ADK `BasePlugin` captures metadata-only run/model/tool events, latency, attempts/failures/retries, provider token usage and cost only with explicit rates. | Add service-specific exporter integration only when required by a deployment. |
| `examples/observability/tracing.py` | Current and offline-tested | Uses ADK's SQLite span exporter with parent/child trace correlation and a failure-contained wrapper. | Use a managed exporter in production if operational needs justify it. |
| `examples/observability/agent.py` | Current optional model-backed example | ADK `Runner` uses `TelemetryConfig(NO_CONTENT)` and local SQLite/JSONL output. No live model call is part of CI. | Validate provider-specific token and cost reporting in the consuming environment. |
| `notebook_examples/10_observability.ipynb` | Current optional notebook | Offline simulated usage, local parent/child spans, privacy and exporter failure checks. | Keep notebook and callback schema aligned. |


### End-to-end reference project

| Component | Current classification | Evidence / limitation | Remaining validation / limitation |
|---|---|---|---|
| examples/reference_project/research.py | Current offline-tested orchestration | Deterministic bounded query planning, tenant-scoped FTS5 retrieval, fixed tool allow-list, provenance ledger, cooperative cancellation and metadata-only events. | Evaluate retrieval relevance on representative domain corpora before tuning ranking thresholds. |
| examples/reference_project/agent.py | Optional model-backed ADK integration | Host-scoped read-only retrieval tool, bounded tool calls, ADK session, 45-second default deadline, metadata-only plugin events and local SQLite traces. No live provider call in CI. | Add provider-specific live evaluation only as an explicit opt-in with a budget and test corpus. |
| examples/reference_project/architecture.md | Current architecture and trust-boundary guide | Documents identity boundaries, untrusted evidence, approval-gated export and failure handling. | Revisit when durable approval/session backends are introduced. |
| notebook_examples/12_reference_project.ipynb | Current offline notebook | Synthetic fixture corpus, evidence retrieval, cross-tenant isolation and denied export path. | Keep notebook aligned with deterministic pipeline tests. |
