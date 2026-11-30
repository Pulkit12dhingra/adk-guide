# Human approval and tool-confirmation lifecycle

This guide demonstrates the host-owned lifecycle around ADK's `FunctionTool(require_confirmation=True)` feature. ADK emits a synthetic `adk_request_confirmation` function call and pauses the invocation. The host displays the original tool name and arguments, obtains a decision from an independent reviewer, and resumes the same invocation with a `FunctionResponse` addressed to the synthetic confirmation call ID.

## Local end-to-end example

From the `adk-guide/` directory, configure Google Gen AI API-key or Vertex AI credentials and run:

```bash
uv run python blog_06_python_2_alpha_graph_workflows/03_human_in_the_loop.py
```

The example:

1. Starts a model-backed agent with a harmless, fixture-only delete tool protected by `require_confirmation=True`.
2. Detects the pending confirmation interrupt in the runner event stream.
3. Shows the requested tool and exact arguments to the reviewer.
4. Requires a reviewer ID distinct from the requesting actor and an explicit `yes` decision.
5. Sends a user `FunctionResponse` with the synthetic confirmation call ID and name `adk_request_confirmation`.
6. Resumes the original invocation and lets ADK execute the tool only if it was approved.

The reusable host adapter is `examples/workflows/human_approval.py`. It fails closed on malformed interrupts, missing invocation/call IDs, unknown interrupt types, self-approval, missing reviewer identity, and multiple simultaneous confirmations. It bounds one run to three confirmation rounds.

## Security boundary

The terminal example is a protocol demonstration, not an authenticated approval service. The typed `reviewer_id` is trusted input to the adapter; entering a string in the terminal does not authenticate a person. A production host must:

- derive actor and reviewer identities from authenticated middleware, not model arguments or user-editable request fields;
- enforce reviewer authorization and separation of duties outside the model;
- bind the decision to the invocation, tool name and exact arguments, and reject stale or replayed decisions;
- protect the approval transport, persist pending approvals safely, and record tamper-resistant audit events;
- define expiry, cancellation, timeout, retry and recovery behaviour;
- never execute a side effect when the decision is missing, malformed, expired or denied.

The separate `examples/security/guardrails.py` module demonstrates host-enforced, one-time approvals bound to actor, tenant, role, session, turn, tool and canonical argument digest. Its approval manager and audit sink are in-memory and process-local; they are not a production identity provider, durable approval service or shared multi-worker store.

## ADK response contract

A confirmation response is a user message containing a `FunctionResponse` whose `id` is the synthetic `adk_request_confirmation` call ID, whose `name` is `adk_request_confirmation`, and whose `response` includes `{"confirmed": true}` or `{"confirmed": false}`. When resuming a resumable invocation, the host must also pass the original `invocation_id` to the runner. Do not respond to the original tool-call ID instead of the synthetic confirmation-call ID.

## Tests

Run the credential-free lifecycle tests:

```bash
uv run --no-sync python -m pytest tests/test_human_approval.py -q
```

The tests use a deterministic fake ADK model and the real `Runner`/`InMemorySessionService`. They prove that the side-effecting fixture is not executed before the decision, runs exactly once after approval, and is never run after denial or a malformed/self-approved decision. They do not make network or model-provider calls.

## Limitations

The local example uses an in-memory session service and terminal prompt. It is not a multi-user web UI, identity provider, durable approval queue or production deployment. The model-backed initial turn requires provider credentials; the deterministic lifecycle tests do not.

## References

- [ADK human input and tool confirmation](https://adk.dev/graphs/human-input/)
- [ADK action confirmations](https://adk.dev/tools-custom/confirmation/)
