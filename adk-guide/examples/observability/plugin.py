"""Privacy-conscious ADK plugin for structured latency, token and cost telemetry."""

from __future__ import annotations

import contextvars
import hashlib
import json
import logging
import math
import secrets
import threading
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping, Protocol

from google.adk.plugins import BasePlugin
from opentelemetry import trace

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ModelPricing:
    """Explicit caller-supplied rates in USD per one million tokens."""

    input_usd_per_million: float
    output_usd_per_million: float

    def __post_init__(self) -> None:
        for name in ("input_usd_per_million", "output_usd_per_million"):
            value = getattr(self, name)
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value < 0
            ):
                raise ValueError(f"{name} must be a finite non-negative number")


def estimate_cost_usd(
    model: str,
    input_tokens: int | None,
    output_tokens: int | None,
    pricing: Mapping[str, ModelPricing],
) -> float | None:
    """Estimate cost only when token counts and explicit model rates are known."""
    if input_tokens is None or output_tokens is None:
        return None
    if model not in pricing:
        return None
    if (
        isinstance(input_tokens, bool)
        or isinstance(output_tokens, bool)
        or not isinstance(input_tokens, int)
        or not isinstance(output_tokens, int)
        or input_tokens < 0
        or output_tokens < 0
    ):
        raise ValueError("token counts must be non-negative integers")
    rates = pricing[model]
    return (
        input_tokens * rates.input_usd_per_million + output_tokens * rates.output_usd_per_million
    ) / 1_000_000


class EventSink(Protocol):
    def write(self, event: Mapping[str, Any]) -> None: ...


class JsonlEventSink:
    """Append structured metadata-only events to a local JSONL file."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def write(self, event: Mapping[str, Any]) -> None:
        line = json.dumps(event, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        with self._lock, self.path.open("a", encoding="utf-8") as stream:
            stream.write(line + "\n")
            stream.flush()


class MemoryEventSink:
    """Thread-safe in-memory sink for deterministic tests and notebooks."""

    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []
        self._lock = threading.Lock()

    def write(self, event: Mapping[str, Any]) -> None:
        with self._lock:
            self.events.append(dict(event))


class ObservabilityPlugin(BasePlugin):
    """Capture metadata-only run/tool/model events without prompts or payloads.

    Pricing is optional and must be supplied explicitly by the application.
    Unknown models or missing token usage produce `estimated_cost_usd=None`,
    never a fabricated zero.
    """

    def __init__(
        self,
        sink: EventSink,
        *,
        pricing: Mapping[str, ModelPricing] | None = None,
        enabled: bool = True,
    ) -> None:
        super().__init__(name="adk_observability")
        self.sink = sink
        self.pricing = MappingProxyType(dict(pricing or {}))
        self.enabled = enabled
        self._salt = secrets.token_bytes(32)
        self._lock = threading.Lock()
        self._sink_failures = 0
        self._run_started: contextvars.ContextVar[float | None] = contextvars.ContextVar(
            f"adk_obs_run_start_{id(self)}", default=None
        )
        self._model_started: contextvars.ContextVar[tuple[str, float] | None] = (
            contextvars.ContextVar(f"adk_obs_model_start_{id(self)}", default=None)
        )
        self._tool_started: contextvars.ContextVar[tuple[str, float] | None] = (
            contextvars.ContextVar(f"adk_obs_tool_start_{id(self)}", default=None)
        )
        self._usage: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
        self._counts: dict[str, dict[str, int]] = defaultdict(
            lambda: {"tool_attempts": 0, "tool_failures": 0, "tool_retries": 0, "model_errors": 0}
        )
        self._retry_pending: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    @property
    def sink_failures(self) -> int:
        with self._lock:
            return self._sink_failures

    def _ref(self, value: str | None) -> str | None:
        if not value:
            return None
        return hashlib.sha256(self._salt + value.encode("utf-8")).hexdigest()[:20]

    @staticmethod
    def _identity(context: Any) -> tuple[str | None, str | None, str | None]:
        session = getattr(context, "session", None)
        return (
            getattr(session, "id", None),
            getattr(context, "invocation_id", None),
            getattr(getattr(context, "agent", None), "name", None)
            or getattr(getattr(context, "root_agent", None), "name", None),
        )

    def _emit(
        self,
        event_name: str,
        context: Any,
        **fields: Any,
    ) -> None:
        if not self.enabled:
            return
        session_id, invocation_id, agent_name = self._identity(context)
        span_context = trace.get_current_span().get_span_context()
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "event": event_name,
            "session_ref": self._ref(session_id),
            "invocation_ref": self._ref(invocation_id),
            "trace_id": f"{span_context.trace_id:032x}" if span_context.is_valid else None,
            "span_id": f"{span_context.span_id:016x}" if span_context.is_valid else None,
            "agent": agent_name,
            **fields,
        }
        try:
            self.sink.write(record)
        except Exception as exc:  # Telemetry must not change agent behaviour.
            with self._lock:
                self._sink_failures += 1
            logger.warning("Observability sink failed (%s)", type(exc).__name__)

    @staticmethod
    def _token_count(usage: Any, field: str) -> int | None:
        value = getattr(usage, field, None) if usage is not None else None
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            return None
        return value

    def _record_usage(self, invocation_id: str, model: str, usage: Any) -> dict[str, Any]:
        input_tokens = self._token_count(usage, "prompt_token_count")
        output_tokens = self._token_count(usage, "candidates_token_count")
        reported_total = self._token_count(usage, "total_token_count")
        total_tokens = (
            reported_total
            if reported_total is not None
            else input_tokens + output_tokens
            if input_tokens is not None and output_tokens is not None
            else None
        )
        cost = estimate_cost_usd(model, input_tokens, output_tokens, self.pricing)
        with self._lock:
            entry = self._usage[invocation_id].setdefault(
                model,
                {
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                    "usage_events": 0,
                    "missing_usage_events": 0,
                    "missing_usage_fields": 0,
                    "estimated_cost_usd": 0.0,
                    "unpriced": False,
                    "input_complete": True,
                    "output_complete": True,
                    "total_complete": True,
                },
            )
            if usage is None:
                entry["missing_usage_events"] += 1
                entry["unpriced"] = True
                entry["input_complete"] = False
                entry["output_complete"] = False
                entry["total_complete"] = False
            else:
                entry["usage_events"] += 1
                if input_tokens is not None:
                    entry["input_tokens"] += input_tokens
                else:
                    entry["missing_usage_fields"] += 1
                    entry["input_complete"] = False
                if output_tokens is not None:
                    entry["output_tokens"] += output_tokens
                else:
                    entry["missing_usage_fields"] += 1
                    entry["output_complete"] = False
                if total_tokens is not None:
                    entry["total_tokens"] += total_tokens
                else:
                    entry["total_complete"] = False
                if cost is None:
                    entry["unpriced"] = True
                else:
                    entry["estimated_cost_usd"] += cost
        return {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": total_tokens,
            "estimated_cost_usd": cost,
            "usage_available": usage is not None,
        }

    def _summary(self, invocation_id: str) -> dict[str, Any]:
        with self._lock:
            by_model = self._usage.pop(invocation_id, {})
            counts = self._counts.pop(invocation_id, {})
            self._retry_pending.pop(invocation_id, None)
        if not by_model:
            usage_summary: dict[str, Any] = {
                "input_tokens": None,
                "output_tokens": None,
                "total_tokens": None,
                "estimated_cost_usd": None,
                "unpriced_models": [],
                "models": {},
            }
        else:
            unpriced = sorted(model for model, item in by_model.items() if item["unpriced"])
            usage_summary = {
                "input_tokens": (
                    sum(item["input_tokens"] for item in by_model.values())
                    if all(item["input_complete"] for item in by_model.values())
                    else None
                ),
                "output_tokens": (
                    sum(item["output_tokens"] for item in by_model.values())
                    if all(item["output_complete"] for item in by_model.values())
                    else None
                ),
                "total_tokens": (
                    sum(item["total_tokens"] for item in by_model.values())
                    if all(item["total_complete"] for item in by_model.values())
                    else None
                ),
                "estimated_cost_usd": (
                    None
                    if unpriced
                    else sum(item["estimated_cost_usd"] for item in by_model.values())
                ),
                "unpriced_models": unpriced,
                "models": {
                    model: {
                        key: value
                        for key, value in item.items()
                        if key
                        not in {"input_complete", "output_complete", "total_complete", "unpriced"}
                    }
                    for model, item in by_model.items()
                },
            }
        default_counts = {
            "tool_attempts": 0,
            "tool_failures": 0,
            "tool_retries": 0,
            "model_errors": 0,
        }
        default_counts.update(counts)
        default_counts["telemetry_sink_failures"] = self.sink_failures
        return {**usage_summary, **default_counts}

    async def on_user_message_callback(self, *, invocation_context: Any, user_message: Any) -> None:
        del user_message  # Never serialize prompts or attachments.
        self._emit("user_message.received", invocation_context)
        return None

    async def on_event_callback(self, *, invocation_context: Any, event: Any) -> None:
        """Record ADK event status without event content or error messages."""
        error_code = getattr(event, "error_code", None)
        interrupted = bool(getattr(event, "interrupted", False))
        turn_complete = bool(getattr(event, "turn_complete", False))
        status = (
            "failed"
            if error_code
            else "cancelled"
            if interrupted
            else "completed"
            if turn_complete
            else "in_progress"
        )
        self._emit(
            "adk.event",
            invocation_context,
            author=getattr(event, "author", None),
            status=status,
            error_code=error_code,
            interrupted=interrupted,
            turn_complete=turn_complete,
        )
        return None

    async def before_run_callback(self, *, invocation_context: Any) -> None:
        self._run_started.set(time.perf_counter())
        self._emit("run.started", invocation_context)
        return None

    async def after_run_callback(self, *, invocation_context: Any) -> None:
        started = self._run_started.get()
        duration = (time.perf_counter() - started) * 1000 if started is not None else None
        _, invocation_id, _ = self._identity(invocation_context)
        summary = self._summary(invocation_id or "")
        self._emit("run.completed", invocation_context, latency_ms=duration, **summary)
        self._run_started.set(None)

    async def before_model_callback(self, *, callback_context: Any, llm_request: Any) -> None:
        model = getattr(llm_request, "model", None) or "unknown"
        self._model_started.set((model, time.perf_counter()))
        self._emit("model.started", callback_context, model=model)
        return None

    async def after_model_callback(self, *, callback_context: Any, llm_response: Any) -> None:
        started = self._model_started.get()
        model = started[0] if started else getattr(llm_response, "model_version", None) or "unknown"
        latency = (time.perf_counter() - started[1]) * 1000 if started else None
        _, invocation_id, _ = self._identity(callback_context)
        usage = getattr(llm_response, "usage_metadata", None)
        metrics = self._record_usage(invocation_id or "", model, usage)
        self._emit("model.completed", callback_context, model=model, latency_ms=latency, **metrics)
        self._model_started.set(None)
        return None

    async def on_model_error_callback(
        self, *, callback_context: Any, llm_request: Any, error: Exception
    ) -> None:
        started = self._model_started.get()
        model = getattr(llm_request, "model", None) or (started[0] if started else "unknown")
        latency = (time.perf_counter() - started[1]) * 1000 if started else None
        _, invocation_id, _ = self._identity(callback_context)
        with self._lock:
            self._counts[invocation_id or ""]["model_errors"] += 1
        self._emit(
            "model.failed",
            callback_context,
            model=model,
            latency_ms=latency,
            error_type=type(error).__name__,
        )
        self._model_started.set(None)
        return None

    async def before_tool_callback(
        self, *, tool: Any, tool_args: dict[str, Any], tool_context: Any
    ) -> None:
        del tool_args  # Never serialize raw tool arguments.
        tool_name = getattr(tool, "name", "unknown")
        self._tool_started.set((tool_name, time.perf_counter()))
        _, invocation_id, _ = self._identity(tool_context)
        with self._lock:
            counts = self._counts[invocation_id or ""]
            counts["tool_attempts"] += 1
            pending_retries = self._retry_pending[invocation_id or ""]
            if pending_retries.get(tool_name, 0) > 0:
                counts["tool_retries"] += 1
                pending_retries[tool_name] -= 1
        self._emit("tool.started", tool_context, tool=tool_name)
        return None

    async def after_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
        result: dict[str, Any],
    ) -> None:
        del tool_args, result  # Do not capture arguments or tool output.
        started = self._tool_started.get()
        tool_name = getattr(tool, "name", "unknown")
        latency = (time.perf_counter() - started[1]) * 1000 if started else None
        self._emit("tool.completed", tool_context, tool=tool_name, latency_ms=latency)
        self._tool_started.set(None)
        return None

    async def on_tool_error_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
        error: Exception,
    ) -> None:
        del tool_args
        started = self._tool_started.get()
        tool_name = getattr(tool, "name", "unknown")
        latency = (time.perf_counter() - started[1]) * 1000 if started else None
        _, invocation_id, _ = self._identity(tool_context)
        with self._lock:
            counts = self._counts[invocation_id or ""]
            counts["tool_failures"] += 1
            self._retry_pending[invocation_id or ""][tool_name] += 1
        self._emit(
            "tool.failed",
            tool_context,
            tool=tool_name,
            latency_ms=latency,
            error_type=type(error).__name__,
        )
        self._tool_started.set(None)
        return None
