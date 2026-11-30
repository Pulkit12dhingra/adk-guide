# Google Gen AI Interactions API integration

The Blog 04 examples have been migrated from the unsupported `google-generativeai` client to the supported `google-genai` SDK. The shared, testable helper layer lives in `examples/integrations/interactions_api.py`.

## Install and configure

Official references: [Interactions API overview](https://ai.google.dev/gemini-api/docs/interactions-overview), [Google Gen AI Python SDK](https://github.com/googleapis/python-genai), and [Deep Research on Agent Platform](https://docs.cloud.google.com/gemini-enterprise-agent-platform/agents/use-deep-research).

The Interactions API uses the core `google-genai` dependency already included in the locked Python environment:

```bash
uv sync --locked --group dev
```

Configure either a Google AI API key or Vertex AI authentication using `.env.example`. Do not commit credentials or print them in logs.

## Current SDK contract

Use `from google import genai` and `client.aio.interactions` for async code. A model interaction uses `model` and `input`:

```python
response = await client.aio.interactions.create(
    model="gemini-2.5-flash",
    input="Explain workflow graphs in three paragraphs.",
    store=True,
)
print(response.output_text)
```

The SDK's `output_text` convenience field is preferred over indexing into response candidates or internal step arrays. The response identifier is `response.id`, and lifecycle state is `response.status`.

## Server-side state and privacy

Stored interactions are the default and enable server-side conversation continuation. Pass the previous response's ID as `previous_interaction_id` on the next create request. Each new request must still provide its own model and any per-request configuration.

```python
first = await client.aio.interactions.create(
    model="gemini-2.5-flash",
    input="My preferred language is Python.",
    store=True,
)
second = await client.aio.interactions.create(
    model="gemini-2.5-flash",
    input="Which language did I mention?",
    previous_interaction_id=first.id,
    store=True,
)
```

Use `store=False` when server-side retention is not wanted and the request is stateless. Stateless interactions cannot be continued with `previous_interaction_id` and cannot use background execution. Retention periods and data handling can vary by Google product, account tier and region; verify the applicable provider policy before sending sensitive data. Do not assume a stored interaction is an appropriate place for secrets or regulated personal information.

## Background execution

Set `background=True` on a stored interaction to receive an ID while the work continues. Poll with `client.aio.interactions.get(id=...)`; the helper in this repository applies a hard timeout and handles terminal failure states. It deliberately raises if an interaction requires an action or continuation token that the simple polling example does not implement.

```python
interaction_id = await start_background_interaction(
    client,
    "Compare production agent orchestration patterns.",
    model="gemini-2.5-pro",
)
result = await poll_interaction(client, interaction_id, timeout_seconds=600)
print(interaction_text(result))
```

Use `cancel_interaction` when a task exceeds its deadline or is no longer needed. `delete_interaction` is exposed by the SDK, but availability and deletion semantics depend on the provider endpoint and account. Do not equate cancelling a task with deleting its stored history.

## Managed agents: Deep Research

A managed agent is selected with the `agent` parameter, not by passing its name as a model. The example uses `deep-research-preview-04-2026` as documented by the current SDK. Preview agent access can vary by project and region; treat an access error as a prerequisite issue, not a reason to silently fall back to a standard model.

The Deep Research sample runs in background mode and uses bounded polling. It does not expose intermediate thought content as a user-facing answer; use supported progress events if building a streaming UI.

## ADK integration

`05_adk_with_interactions_adapter.py` demonstrates calling the public Interactions API from async ADK `FunctionTool`s. The ADK agent remains responsible for deciding when to invoke the tool; the helper manages the remote interaction lifecycle. This is a direct SDK adapter, not an A2A transport implementation. Use the dedicated A2A examples for agent-to-agent protocol communication.

The old `interactions-api-transport` dependency was private/unavailable and has been removed. No third-party or private package is needed for these samples.

## Tests and limitations

The tests use fake async clients and cover request construction, server-side conversation chaining, stateless constraints, background submission, polling, terminal failures, timeouts, cancellation and ADK tool construction. They make no live API calls.

```bash
uv run --no-sync python -m pytest tests/test_interactions_api.py -q
```

Live model/agent execution is not part of CI because it requires credentials, incurs usage charges and may depend on preview access. The example helper does not implement every possible Interactions API state: action-required and continuation-required interactions are surfaced as explicit errors for the caller to handle.
