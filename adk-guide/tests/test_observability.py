"""Offline tests for ADK tracing, privacy-safe events and cost/latency summaries."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.telemetry.context import ContentCapturingMode, TelemetryConfig
from google.adk.telemetry.sqlite_span_exporter import SqliteSpanExporter
from google.genai import types
from opentelemetry.sdk.trace.export import SpanExportResult
from opentelemetry.trace import Status, StatusCode

from examples.observability.plugin import (
    JsonlEventSink,
    MemoryEventSink,
    ModelPricing,
    ObservabilityPlugin,
    estimate_cost_usd,
)
from examples.observability.tracing import (
    SafeSpanExporter,
    create_sqlite_tracer_provider,
    load_session_summary,
    summarize_spans,
    verify_trace_database,
)


class FailingSink:
    def write(self, event):
        raise OSError("local disk failure with synthetic private detail")


class FailingExporter:
    def export(self, spans):
        raise OSError("exporter backend detail")

    def force_flush(self, timeout_millis=30_000):
        raise OSError("flush backend detail")

    def shutdown(self):
        raise OSError("shutdown backend detail")


def callback_context():
    return SimpleNamespace(
        session=SimpleNamespace(id="session-private-123"),
        invocation_id="invocation-private-456",
        agent=SimpleNamespace(name="test-agent"),
        user_id="person@example.invalid",
    )


def test_observability_agent_builds_without_credentials_or_network_calls() -> None:
    from examples.observability.agent import build_agent

    agent = build_agent("local-test-model")
    assert agent.name == "inventory_observability_agent"
    assert agent.model == "local-test-model"
    assert [tool.name for tool in agent.tools] == ["lookup_inventory"]


def test_explicit_pricing_estimates_cost_and_unknown_inputs_remain_unknown() -> None:
    rates = {"model-a": ModelPricing(1.0, 2.0)}
    assert estimate_cost_usd("model-a", 1_000_000, 500_000, rates) == pytest.approx(2.0)
    assert estimate_cost_usd("model-b", 100, 10, rates) is None
    assert estimate_cost_usd("model-a", None, 10, rates) is None
    with pytest.raises(ValueError, match="token counts"):
        estimate_cost_usd("model-a", True, 10, rates)
    with pytest.raises(ValueError, match="finite non-negative"):
        ModelPricing(float("nan"), 1.0)


@pytest.mark.asyncio
async def test_plugin_logs_metadata_only_and_aggregates_usage_latency_and_retries() -> None:
    sink = MemoryEventSink()
    plugin = ObservabilityPlugin(
        sink,
        pricing={"model-a": ModelPricing(input_usd_per_million=1.0, output_usd_per_million=2.0)},
    )
    context = callback_context()
    prompt_secret = "private prompt: customer email person@example.invalid"
    tool_secret = "api_key=super-secret-value"
    output_secret = "private tool output: account 123-45-6789"

    await plugin.before_run_callback(invocation_context=context)
    await plugin.on_user_message_callback(
        invocation_context=context,
        user_message=types.Content(role="user", parts=[types.Part(text=prompt_secret)]),
    )
    tool = SimpleNamespace(name="lookup_record")
    await plugin.before_tool_callback(
        tool=tool,
        tool_args={"api_key": tool_secret, "query": "private"},
        tool_context=context,
    )
    await plugin.on_tool_error_callback(
        tool=tool,
        tool_args={"api_key": tool_secret},
        tool_context=context,
        error=RuntimeError(output_secret),
    )
    await plugin.before_tool_callback(
        tool=tool,
        tool_args={"query": "retry"},
        tool_context=context,
    )
    await plugin.after_tool_callback(
        tool=tool,
        tool_args={"query": "retry"},
        tool_context=context,
        result={"result": output_secret},
    )
    await plugin.before_model_callback(
        callback_context=context,
        llm_request=LlmRequest(model="model-a"),
    )
    await plugin.on_model_error_callback(
        callback_context=context,
        llm_request=LlmRequest(model="model-a"),
        error=RuntimeError("private model error details"),
    )
    await plugin.before_model_callback(
        callback_context=context,
        llm_request=LlmRequest(model="model-a"),
    )
    usage = types.GenerateContentResponseUsageMetadata(
        prompt_token_count=1_000,
        candidates_token_count=200,
        total_token_count=1_200,
    )
    await plugin.after_model_callback(
        callback_context=context,
        llm_response=LlmResponse(usage_metadata=usage),
    )
    await plugin.after_run_callback(invocation_context=context)

    rendered = json.dumps(sink.events)
    for secret in (prompt_secret, tool_secret, output_secret, "person@example.invalid"):
        assert secret not in rendered
    assert "api_key" not in rendered
    assert all("session-private-123" not in str(event) for event in sink.events)
    run = next(event for event in sink.events if event["event"] == "run.completed")
    assert run["input_tokens"] == 1_000
    assert run["output_tokens"] == 200
    assert run["estimated_cost_usd"] == pytest.approx(0.0014)
    assert run["tool_attempts"] == 2
    assert run["tool_failures"] == 1
    assert run["tool_retries"] == 1
    assert run["model_errors"] == 1
    assert "private model error details" not in rendered
    assert run["latency_ms"] is not None
    assert run["session_ref"] != "session-private-123"


@pytest.mark.asyncio
async def test_adk_event_status_is_recorded_without_error_message_or_content() -> None:
    sink = MemoryEventSink()
    plugin = ObservabilityPlugin(sink)
    private_detail = "customer-secret-message"
    event = SimpleNamespace(
        author="test-agent",
        error_code="TOOL_ERROR",
        error_message=private_detail,
        interrupted=True,
        turn_complete=False,
        content=types.Content(role="model", parts=[types.Part(text=private_detail)]),
    )
    await plugin.on_event_callback(invocation_context=callback_context(), event=event)
    rendered = json.dumps(sink.events)
    assert private_detail not in rendered
    assert sink.events[0]["status"] == "failed"
    assert sink.events[0]["error_code"] == "TOOL_ERROR"


@pytest.mark.asyncio
async def test_missing_usage_means_unknown_cost_not_zero() -> None:
    sink = MemoryEventSink()
    plugin = ObservabilityPlugin(
        sink,
        pricing={"model-a": ModelPricing(input_usd_per_million=1.0, output_usd_per_million=1.0)},
    )
    context = callback_context()
    await plugin.before_run_callback(invocation_context=context)
    await plugin.before_model_callback(
        callback_context=context,
        llm_request=LlmRequest(model="model-a"),
    )
    await plugin.after_model_callback(
        callback_context=context,
        llm_response=LlmResponse(usage_metadata=None),
    )
    await plugin.after_run_callback(invocation_context=context)
    summary = next(event for event in sink.events if event["event"] == "run.completed")
    assert summary["input_tokens"] is None
    assert summary["output_tokens"] is None
    assert summary["estimated_cost_usd"] is None
    assert summary["unpriced_models"] == ["model-a"]


@pytest.mark.asyncio
async def test_disabled_plugin_does_not_interfere_with_callback_results() -> None:
    sink = MemoryEventSink()
    plugin = ObservabilityPlugin(sink, enabled=False)
    context = callback_context()
    message = types.Content(role="user", parts=[types.Part(text="hello")])
    assert (
        await plugin.on_user_message_callback(invocation_context=context, user_message=message)
        is None
    )
    assert await plugin.before_run_callback(invocation_context=context) is None
    assert (
        await plugin.before_tool_callback(
            tool=SimpleNamespace(name="lookup"), tool_args={}, tool_context=context
        )
        is None
    )
    assert await plugin.after_run_callback(invocation_context=context) is None
    assert sink.events == []


def test_structured_events_include_trace_correlation_when_span_is_active() -> None:
    from opentelemetry.sdk.trace import TracerProvider

    sink = MemoryEventSink()
    plugin = ObservabilityPlugin(sink)
    provider = TracerProvider()
    tracer = provider.get_tracer("observability-event-test")
    with tracer.start_as_current_span("test-invocation") as span:
        plugin._emit("test.event", callback_context())
        span_context = span.get_span_context()
    event = sink.events[0]
    assert event["trace_id"] == f"{span_context.trace_id:032x}"
    assert event["span_id"] == f"{span_context.span_id:016x}"
    provider.shutdown()


@pytest.mark.asyncio
async def test_sink_outage_does_not_change_agent_callback_results() -> None:
    plugin = ObservabilityPlugin(FailingSink())
    context = callback_context()
    assert await plugin.before_run_callback(invocation_context=context) is None
    assert plugin.sink_failures == 1


def test_telemetry_config_defaults_to_no_content_for_this_example() -> None:
    config = TelemetryConfig(capture_message_content=ContentCapturingMode.NO_CONTENT)
    assert config.resolved_content_capturing_mode is ContentCapturingMode.NO_CONTENT
    assert config.should_add_content_to_logs is False
    assert config.should_add_content_to_experimental_spans is False
    assert config.should_add_content_to_legacy_spans is False


def test_sqlite_exporter_preserves_parent_child_and_failed_cancelled_spans(tmp_path: Path) -> None:
    db_path = tmp_path / "traces.sqlite"
    provider, safe_exporter = create_sqlite_tracer_provider(db_path)
    tracer = provider.get_tracer("observability-tests")
    with tracer.start_as_current_span(
        "invoke_agent",
        attributes={
            "gcp.vertex.agent.session_id": "session-fixture",
            "gcp.vertex.agent.invocation_id": "invocation-fixture",
        },
    ):
        with tracer.start_as_current_span("execute_tool"):
            pass
        with tracer.start_as_current_span("cancelled_tool") as cancelled:
            cancelled.set_status(Status(StatusCode.ERROR, "cancelled"))
            cancelled.add_event("cancelled")
    assert provider.force_flush()

    provider.shutdown()
    session_summary = load_session_summary(db_path, "session-fixture")
    reader = SqliteSpanExporter(db_path=str(db_path))
    try:
        spans = reader.get_all_spans_for_session("session-fixture")
    finally:
        reader.shutdown()

    assert session_summary["span_count"] == 3
    assert len(spans) == 3
    assert any(span.parent and span.name == "execute_tool" for span in spans)
    summary = summarize_spans(spans)
    assert summary["span_count"] == 3
    assert summary["parent_child_span_count"] == 2
    assert summary["error_span_count"] == 1
    assert summary["cancelled_span_count"] == 1
    assert summary["span_duration_sum_ms"] is not None
    assert safe_exporter.failures == 0
    assert verify_trace_database(db_path)


def test_exporter_failure_is_contained_and_reported() -> None:
    exporter = SafeSpanExporter(FailingExporter())
    assert exporter.export([]) is SpanExportResult.FAILURE
    assert exporter.force_flush() is False
    exporter.shutdown()
    assert exporter.failures == 3


def test_trace_database_summary_is_content_free(tmp_path: Path) -> None:
    db_path = tmp_path / "empty.sqlite"
    provider, _ = create_sqlite_tracer_provider(db_path)
    provider.shutdown()
    assert verify_trace_database(db_path)


def test_jsonl_sink_appends_one_valid_metadata_event_per_line(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    sink = JsonlEventSink(path)
    sink.write({"event": "run.started", "session_ref": "opaque-ref"})
    sink.write({"event": "run.completed", "estimated_cost_usd": None})
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["event"] == "run.started"
    assert json.loads(lines[1])["estimated_cost_usd"] is None
