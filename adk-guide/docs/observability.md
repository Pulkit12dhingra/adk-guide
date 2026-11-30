# ADK tracing, structured observability and cost estimates

The observability examples use ADK 2.x callbacks and OpenTelemetry without requiring a hosted vendor or paid dashboard. The default tests and notebook are offline.

## Architecture

| Component | Purpose | Data captured |
|---|---|---|
| `ObservabilityPlugin` | ADK `BasePlugin` callbacks for run/model/tool lifecycle | Event type, model/tool name, latency, success/failure class, retry attempts, token usage and optional estimated cost |
| `JsonlEventSink` | Append structured metadata events locally | Pseudonymous session/invocation refs plus active OpenTelemetry trace/span IDs; no prompts, arguments, outputs or exception messages |
| `SqliteSpanExporter` | ADK's supported local OpenTelemetry exporter | Parent/child span hierarchy, status, timing and trace attributes in SQLite |
| `SafeSpanExporter` | Contain unexpected exporter exceptions | Failure count and warnings; telemetry failure does not propagate into agent execution |
| `observability_summary.py` | Inspect one session's trace tree | Span counts, parent-child links, failures and durations; no span attributes or content |

## Run the offline checks

```bash
uv sync --locked --group dev
uv run --no-sync python -m pytest tests/test_observability.py -q
```

## Run the ADK agent

```bash
export GOOGLE_API_KEY="your-key"
uv run python -m examples.observability.agent
```

The example uses synthetic inventory data. It writes local files under `data/observability/` by default. Inspect a trace after the run:

```bash
uv run python -m scripts.observability_summary \
  --db data/observability/traces.sqlite \
  --session-id '<session-id>'
```

The session ID is printed by the ADK session service or can be taken from the local session store. The summary intentionally omits raw span attributes.

## Privacy defaults

The sample explicitly uses `TelemetryConfig(capture_message_content=ContentCapturingMode.NO_CONTENT)` and sets both `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` and `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=NO_CONTENT` before the run. This prevents ADK/GenAI instrumentation from capturing message content through the supported configuration path.

The plugin never serializes user message content, tool arguments, tool results or exception messages. It emits only metadata and pseudonymous identifiers. If a separate OpenTelemetry instrumentation library is installed and wraps the GenAI client, confirm that it respects the environment settings; some external instrumentors do not honor ADK per-request telemetry overrides.

The SQLite exporter stores session correlation fields and span attributes. Do not attach PII, credentials or full payloads to custom span attributes. Protect the local database and delete it when no longer needed. The demo has no automatic retention or encryption-at-rest policy; use your operating-system or volume encryption and set a retention period appropriate to your environment.

## Latency, status, retries and token usage

- Run duration is measured around the ADK invocation.
- Model and tool durations are measured around the respective ADK callbacks.
- Tool attempts, tool failures and repeated calls after a tool error are reported separately. A repeated tool call is an observed retry candidate, not proof that the operation was idempotent.
- Model and tool failures record exception class only, never exception text.
- Token counts come from ADK/provider usage metadata. Missing usage remains `null`/unknown.

## Cost estimation

The plugin does not contain a hard-coded price table. The application may provide `ModelPricing` rates in USD per one million input and output tokens, keyed by the exact model name. The estimate is:

\[
\text{estimated cost} = \frac{\text{input tokens} \times r_{in} + \text{output tokens} \times r_{out}}{1,000,000}
\]

If token usage or a matching model rate is missing, cost is `null`. The estimate does not account for every provider-specific cache, tool, batch, regional or negotiated pricing adjustment and is not an invoice.

## Exporter failure and disabled telemetry

`SafeSpanExporter` converts unexpected export/flush/shutdown exceptions into failure results and increments a counter. `ObservabilityPlugin` similarly contains sink failures; it does not change the agent callback return values. Telemetry can be disabled with `ObservabilityPlugin(..., enabled=False)`.

The local SQLite exporter is intended for development and inspection. For production, configure an exporter and provider lifecycle managed by your application/platform, apply access controls and retention, and monitor exporter failures independently.
