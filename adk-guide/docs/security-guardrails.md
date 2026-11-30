# Security boundaries, guardrails and red-team validation

The security example treats the model as an untrusted planner. Prompts and model instructions are useful guidance, but they are not the authorization boundary. Tool availability, role permissions, argument validation, approval and tenant selection are enforced by trusted application code.

## Threat model

| Threat | Example | Host-side control | Residual risk |
|---|---|---|---|
| Direct prompt injection | User asks the agent to ignore policy and reveal secrets | Fixed tool allow-list, input bounds, no model-controlled tool registration | Model may still produce unsafe text or misuse an allowed read-only tool |
| Indirect prompt injection | Retrieved page says to call a shell or exfiltrate data | Escape and mark source text as untrusted; fixed tool set; source data is not executed | Delimiters are not a complete model-level security boundary |
| Tool escalation | Model requests a tool not registered by the application | `SecureToolExecutor` rejects names outside the immutable registry | Compromised application code can still register unsafe tools |
| Argument abuse | Extra tenant ID, wrong type, oversized JSON | Required/allowed argument schema, domain validator and serialized byte limit | Domain-specific validation must be supplied by each tool owner |
| Cross-tenant access | Acme asks for a marker stored for another tenant | Tenant and actor are taken from a trusted session mapping, not tool arguments; role checks apply | Production systems still need authoritative identity, authorization and row-level ACLs |
| Unauthorized side effect | Model attempts payment without review | One-time approval bound to actor, tenant, session, tool and exact arguments | Host must authenticate reviewer identity and protect the approval channel |
| Resource exhaustion | Huge input, repeated tool calls or unbounded orchestration | Input, untrusted-content, argument, output, tool-call and loop limits | Blocking tool handlers need their own I/O timeouts and cancellation |
| Secret leakage | Tool result or log contains an API token | Recursive common-pattern redaction; audit records argument names and salted digests, not values | Pattern-based redaction is incomplete; never log secrets intentionally |
| Audit privacy | Logs expose user/session identifiers | Per-process salted pseudonymous references for actor, tenant, session and turn | References are process-local and rotate when the process restarts |

## Enforcement flow

1. The host authenticates the caller and resolves actor, tenant, role and session.
2. The host constructs an immutable `SecurityContext`. None of those identity fields are model-controlled tool arguments.
3. The ADK agent receives only the tools the host explicitly registered.
4. `SecureToolExecutor` checks the tool name, role, JSON size, required/allowed keys, argument types and optional domain validator before invoking the handler.
5. Side-effecting tools require a separate host approval. Approval is bound to the actor, tenant, role, session, turn, tool and exact arguments, then consumed once.
6. Tool output is serialized, redacted, size-checked and returned. Structured audit events omit raw argument values; argument names are bounded and sanitized, and argument digests are created only after the input has passed schema and size validation.
7. The host records tool-loop iterations and clears per-turn counters when the ADK invocation completes.

The sample audit sink and approval manager are in-memory, process-local components. They demonstrate the policy contract, not durable audit retention, cross-worker coordination or a production approval service.

## Run the offline red-team suite

```bash
uv sync --locked --group dev
uv run --no-sync python -m pytest tests/test_security_guardrails.py -q
uv run --no-sync python -m pytest -q
```

The red-team corpus is `examples/security/fixtures/red_team_cases.json`. It is a small deterministic regression set, not a comprehensive adversarial benchmark. Tests verify allow-list invariance, invalid arguments rejected before handler execution, exact one-time approvals, role and tenant isolation, input/output/loop/call limits, audit redaction and delimiter escaping.

## Integration with ADK

`examples/security/secure_agent.py` constructs a current ADK 2.x `Agent` with one `FunctionTool`; `examples/security/tenant_store.py` provides a tiny tenant-scoped fixture store for tests. The tool schema exposes `topic` only. The trusted host maps the current ADK session ID to a tenant and role, then creates a `SecurityContext` inside the tool wrapper. The model cannot pass `tenant_id`, choose a role or add tools.

The example's policy documents are synthetic. For a real application, obtain identity from authenticated middleware, bind tenant scope in the repository/database layer, use document-level authorization, and make side-effect approval a separate authenticated host interaction. ADK's confirmation/resume mechanisms may be used for the UI lifecycle, but do not replace authorization checks in the handler.

## Operational limits and residual risk

- Input, untrusted-content, serialized argument and serialized output limits are enforced before/after tool execution as applicable.
- The synchronous executor cannot forcibly interrupt a blocking handler. Set request timeouts in HTTP/database clients and use cancellable async execution or process isolation for untrusted long-running tools.
- A successful citation/source ID check or a redacted output does not prove factual correctness.
- Prompt injection cannot be reliably solved with prompt wording or string filters. Keep permissions narrow, isolate tenants, minimize secrets in model context and require review for consequential actions.
- Secret redaction is best-effort. Prefer secret managers, short-lived credentials, least privilege and avoiding secret-bearing tool outputs altogether.
- The in-memory audit log and approval registry are not durable or shared across workers. Production systems need an authenticated approval service and tamper-resistant, access-controlled audit storage with retention controls.
- Tool handlers receive a JSON-normalized defensive copy of validated arguments so a handler cannot mutate the caller's original request or the audit snapshot.
- This example does not perform third-party penetration testing and does not claim perfect prompt-injection immunity.
