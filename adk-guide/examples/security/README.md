# Security guardrails example

This example demonstrates application-enforced controls around ADK tools. It is deliberately local and credential-free for tests; running the model-backed agent requires Google Gen AI credentials.

## Run the offline checks

```bash
uv run --locked --group dev python -m pytest tests/test_security_guardrails.py -q
uv run python -m examples.security.secure_agent
```

The first command is offline and deterministic. The second command starts a model-backed ADK runner and therefore requires `GOOGLE_API_KEY` or Vertex AI authentication.

## Components

- `guardrails.py` — fixed tool allow-lists, role checks, argument schemas and validators, input/output/argument bounds, per-turn call and loop budgets, session/tenant/actor context, one-time approvals bound to exact arguments, structured audit events and common-secret redaction.
- `secure_agent.py` — ADK `Agent` with one read-only `FunctionTool`. Trusted application code maps ADK session IDs to tenant and role; the model-facing schema exposes only `topic`, not tenant identity or arbitrary tool names.
- `fixtures/red_team_cases.json` — synthetic direct/indirect injection, tool escalation, cross-tenant, approval bypass, resource exhaustion and secret-exposure scenarios.

## Approval contract

The host creates an approval request for a specific actor, tenant, role, session, turn, tool and canonical argument digest. A separate authenticated reviewer approves or denies it. The caller then passes the approval ID in a trusted `SecurityContext`. The executor consumes the grant exactly once. The initiating actor cannot approve their own action. The application must authenticate `approved_by` and protect the approval UI/API; this library does not provide an identity provider or approval frontend.

## Limitations

These controls are defense in depth, not a prompt-injection detector or process sandbox. Escaping and labelling retrieved content does not guarantee that a model will ignore malicious instructions. Tool handlers must implement their own network/database timeouts and cancellation; this synchronous executor does not forcibly terminate a blocking handler. Secret redaction covers common credential patterns and sensitive key names, not every possible secret format. Audit identifiers are process-local pseudonymous hashes, not a durable cross-process identity system.
