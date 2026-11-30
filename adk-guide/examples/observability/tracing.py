"""Optional local OpenTelemetry tracing using ADK's supported SQLite exporter."""

from __future__ import annotations

import logging
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Sequence

from google.adk.telemetry.sqlite_span_exporter import SqliteSpanExporter
from opentelemetry import trace
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult
from opentelemetry.trace import ProxyTracerProvider, StatusCode

logger = logging.getLogger(__name__)


class SafeSpanExporter(SpanExporter):
    """Prevent exporter exceptions from propagating into agent execution."""

    def __init__(self, delegate: SpanExporter) -> None:
        self.delegate = delegate
        self.failures = 0

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        try:
            result = self.delegate.export(spans)
            if result is SpanExportResult.FAILURE:
                self.failures += 1
            return result
        except Exception as exc:
            self.failures += 1
            logger.warning("Trace exporter failed (%s)", type(exc).__name__)
            return SpanExportResult.FAILURE

    def force_flush(self, timeout_millis: int = 30_000) -> bool:
        try:
            return self.delegate.force_flush(timeout_millis)
        except Exception as exc:
            self.failures += 1
            logger.warning("Trace exporter flush failed (%s)", type(exc).__name__)
            return False

    def shutdown(self) -> None:
        try:
            self.delegate.shutdown()
        except Exception as exc:
            self.failures += 1
            logger.warning("Trace exporter shutdown failed (%s)", type(exc).__name__)


def create_sqlite_tracer_provider(db_path: str | Path) -> tuple[TracerProvider, SafeSpanExporter]:
    """Create an isolated provider; callers decide when/how to install it globally."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    exporter = SafeSpanExporter(SqliteSpanExporter(db_path=str(path)))
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider, exporter


def install_sqlite_tracing(db_path: str | Path) -> tuple[TracerProvider, SafeSpanExporter]:
    """Install local tracing once; fail clearly if another provider is already active."""
    current = trace.get_tracer_provider()
    if not isinstance(current, ProxyTracerProvider):
        raise RuntimeError(
            "OpenTelemetry already has a global TracerProvider; configure it explicitly"
        )
    provider, exporter = create_sqlite_tracer_provider(db_path)
    trace.set_tracer_provider(provider)
    if trace.get_tracer_provider() is not provider:
        provider.shutdown()
        raise RuntimeError("Unable to install the local OpenTelemetry provider")
    return provider, exporter


def summarize_spans(spans: Sequence[ReadableSpan]) -> dict[str, object]:
    """Return a content-free summary of span timing, hierarchy and failures."""
    names: Counter[str] = Counter()
    error_count = 0
    cancelled_count = 0
    parent_count = 0
    durations_ms: list[float] = []
    for span in spans:
        names[span.name] += 1
        if span.parent is not None:
            parent_count += 1
        if span.status.status_code is StatusCode.ERROR:
            error_count += 1
        if any(
            event.name.casefold() in {"cancelled", "canceled", "invocation.cancelled"}
            for event in span.events
        ):
            cancelled_count += 1
        if span.start_time is not None and span.end_time is not None:
            durations_ms.append(max(0, span.end_time - span.start_time) / 1_000_000)
    return {
        "span_count": len(spans),
        "parent_child_span_count": parent_count,
        "error_span_count": error_count,
        "cancelled_span_count": cancelled_count,
        "span_duration_sum_ms": sum(durations_ms) if durations_ms else None,
        "span_duration_max_ms": max(durations_ms) if durations_ms else None,
        "span_names": dict(sorted(names.items())),
    }


def load_session_summary(db_path: str | Path, session_id: str) -> dict[str, object]:
    """Load local spans for one session and summarize without exposing attributes."""
    if not isinstance(session_id, str) or not session_id.strip():
        raise ValueError("session_id is required")
    exporter = SqliteSpanExporter(db_path=str(db_path))
    try:
        spans = exporter.get_all_spans_for_session(session_id)
        return {"session_id": session_id, **summarize_spans(spans)}
    finally:
        exporter.shutdown()


def verify_trace_database(db_path: str | Path) -> bool:
    """Check that the local SQLite trace database is readable."""
    connection: sqlite3.Connection | None = None
    try:
        connection = sqlite3.connect(str(db_path))
        connection.execute("SELECT 1 FROM spans LIMIT 1").fetchone()
        return True
    except sqlite3.Error:
        return False
    finally:
        if connection is not None:
            connection.close()
