# Workflow graphs in Google ADK Python 2.x

This repository targets the current ADK Python `Workflow` runtime. The examples in this guide are built and tested against the locked `google-adk==2.15.1` package.

## Why Workflow replaces template workflow agents

The older `SequentialAgent`, `ParallelAgent` and `LoopAgent` classes express a small set of fixed orchestration templates. Python and TypeScript now deprecate those templates in favour of graph-based workflows. A `Workflow` is itself a node: its edges describe execution order, branching and data dependencies. Use it for new sequential, parallel, conditional and looping patterns.

A `Workflow` graph is compiled and structurally validated when constructed. This catches issues such as unreachable nodes, duplicate edges, invalid routing, unconditional cycles and incompatible node schemas before a run starts. Structural validation does not prove that a node emits the route its outgoing edges expect, so behavioural tests are still necessary.

## Graph building blocks

- `Workflow`: graph-based orchestration node.
- `START`: graph entry sentinel, imported from `google.adk.workflow`.
- `JoinNode`: waits for all incoming parallel branches and aggregates their outputs.
- `Context.route`: selects conditional outgoing edges from the currently executing function node.
- Function nodes: typed Python functions can be used directly in chain tuples; they receive the previous node output as `node_input`.
- `max_concurrency`: caps the number of graph-scheduled nodes executing at once.

## Patterns implemented here

The credential-free examples in `examples/workflows/workflow_patterns.py` demonstrate:

1. **Sequence:** `(START, normalize, plan, render)` passes each node's output to the next.
2. **Fan-out/fan-in:** three independent nodes run in parallel, then a `JoinNode` waits for all of them before aggregation.
3. **Conditional routing:** a router sets `ctx.route`, and the graph follows the matching edge or `DEFAULT_ROUTE`.
4. **Bounded loop:** a conditional edge loops through a refinement node, with an explicit counter that guarantees termination.

Run the examples:

```bash
uv run python examples/workflows/workflow_patterns.py
```

The script uses only deterministic Python functions and the local in-memory session service. It does not need an API key, call a model, or contact a network service.

## Agent nodes

An `Agent`/`LlmAgent` can also be a workflow node. For an agent that consumes the preceding node's output, set `mode="single_turn"`. The migrated Blog 02 examples demonstrate:

- a sequential researcher → summariser → report-writer graph;
- parallel specialist agents → `JoinNode` → synthesis agent.

The model-backed examples require credentials and may incur provider costs. They are syntax-checked and graph-constructed offline, but their live model behaviour is not claimed as tested by the default suite.

## Migration guidance

| Legacy pattern | Current graph equivalent |
|---|---|
| `SequentialAgent(sub_agents=[a, b])` | `Workflow(edges=[(START, a, b)])` |
| `ParallelAgent(sub_agents=[a, b])` | `Workflow(edges=[(START, (a, b), join)])` |
| `LoopAgent` | Conditional graph cycle with a bounded exit route |
| Custom router subclassing `BaseAgent` | Function node setting `Context.route` and conditional edges |
| Parallel branch aggregation | `JoinNode` followed by a typed aggregation node |

Do not override `_run_async_impl()` merely to implement a route or graph. `BaseAgent` remains appropriate when you need a genuinely new agent lifecycle or execution primitive; for graph orchestration, prefer `Workflow`.

## Human approval boundary

The migrated Blog 06 human-in-the-loop example uses `FunctionTool(require_confirmation=True)`. The host adapter in `examples/workflows/human_approval.py` now demonstrates the complete local pause/review/resume path: it extracts the synthetic `adk_request_confirmation` call, shows the original tool and arguments, requires an independent reviewer decision, sends the matching `FunctionResponse`, and resumes the same invocation. Approval and denial are both covered by deterministic tests. See the [human approval guide](human-approval.md).

The terminal reviewer ID is illustrative, not authenticated. Production hosts must derive reviewer identity from authenticated middleware, enforce reviewer authorization and separation of duties, persist pending approvals safely, and protect the approval transport. The repository does not provide an identity provider, production approval API/UI or durable multi-worker approval store. The security module's one-time argument-bound approval manager remains a separate host-enforced guardrail.

## Testing

`tests/test_workflow_patterns.py` executes the pure-function graphs through the real ADK `Runner` and `InMemorySessionService`, with no model calls. It covers sequential output hand-off, parallel branch joining, urgent/standard route selection, bounded loop termination and graph-construction validation. `tests/test_human_approval.py` uses a deterministic fake model and the real ADK runner to prove that approval resumes the original invocation and executes the side effect exactly once, while denial and invalid reviewer identity do not execute it.

```bash
uv run --no-sync python -m pytest tests/test_workflow_patterns.py -q
```

The test suite blocks network socket connections by default.
