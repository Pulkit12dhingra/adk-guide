# ADK observability example

This example uses ADK's supported OpenTelemetry callbacks and local SQLite span exporter. The structured event plugin records metadata only: it never writes prompts, tool arguments, tool results or exception messages.

## Run the offline checks

```bash
uv run --no-sync python -m pytest tests/test_observability.py -q
```

## Run the model-backed demo

Set `GOOGLE_API_KEY` or configure Vertex AI authentication, then:

```bash
uv run python -m examples.observability.agent
```

The default output directory is `data/observability/`:

- `traces.sqlite` — ADK/OpenTelemetry spans, correlated by the ADK session ID.
- `events.jsonl` — metadata-only run, model and tool events. Session and invocation identifiers are process-local pseudonymous references.

Summarize a session's local trace tree:

```bash
uv run python -m scripts.observability_summary --session-id '<session-id>'
```

## Token usage and estimated cost

ADK model callbacks expose provider-reported token usage when available. Cost is estimated only when the application supplies explicit rates for the exact model name, in USD per million input/output tokens:

```bash
export MODEL_INPUT_USD_PER_MILLION=0.30
export MODEL_OUTPUT_USD_PER_MILLION=2.50
```

These values are examples only; replace them with the rates relevant to your contract/model. If usage or a model rate is missing, `estimated_cost_usd` is `null`, never zero. This is an estimate, not a provider invoice.

## Privacy and retention

- The example explicitly sets ADK and GenAI OpenTelemetry content capture to `NO_CONTENT`.
- Structured JSONL events omit prompts, attachments, tool arguments, tool results and exception messages.
- The local SQLite trace database stores span attributes and the session ID required for trace lookup. Protect the file and avoid PII in session IDs or custom span attributes.
- Delete `data/observability/` when the local trace is no longer needed. No automatic retention policy is implied by this demo.
- The synchronous local exporter is for development and single-process inspection, not a production telemetry backend.
- If another library installs a global OpenTelemetry provider first, configure processors through that provider rather than attempting to replace it.
