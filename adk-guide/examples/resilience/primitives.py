"""Bounded retries, idempotency, checkpoints, backpressure and graceful shutdown."""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import json
import math
import os
import random
import re
import tempfile
import time
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable, Generic, Mapping, Sequence, TypeVar

T = TypeVar("T")
R = TypeVar("R")
_JOB_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_IDEMPOTENCY_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"invalid JSON numeric constant: {value}")


class TransientError(RuntimeError):
    """A failure that the caller has classified as safe to retry."""


class RetryAfterError(TransientError):
    """A transient error carrying a server-suggested minimum delay."""

    def __init__(self, message: str, retry_after_seconds: float) -> None:
        super().__init__(message)
        if (
            isinstance(retry_after_seconds, bool)
            or not isinstance(retry_after_seconds, (int, float))
            or not math.isfinite(retry_after_seconds)
            or retry_after_seconds < 0
        ):
            raise ValueError("retry_after_seconds must be finite and non-negative")
        self.retry_after_seconds = float(retry_after_seconds)


class RetryDeadlineExceeded(TimeoutError):
    """The retry budget expired before another attempt could complete."""


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    max_attempts: int = 3
    base_delay_seconds: float = 0.1
    max_delay_seconds: float = 2.0
    max_elapsed_seconds: float = 10.0
    jitter_ratio: float = 0.2
    retryable_exceptions: tuple[type[Exception], ...] = (
        TransientError,
        TimeoutError,
        ConnectionError,
    )

    def __post_init__(self) -> None:
        if (
            isinstance(self.max_attempts, bool)
            or not isinstance(self.max_attempts, int)
            or self.max_attempts < 1
        ):
            raise ValueError("max_attempts must be a positive integer")
        for name in ("base_delay_seconds", "max_delay_seconds", "max_elapsed_seconds"):
            value = getattr(self, name)
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value < 0
            ):
                raise ValueError(f"{name} must be finite and non-negative")
        if self.max_elapsed_seconds <= 0:
            raise ValueError("max_elapsed_seconds must be positive")
        if self.max_delay_seconds < self.base_delay_seconds:
            raise ValueError("max_delay_seconds cannot be below base_delay_seconds")
        if (
            isinstance(self.jitter_ratio, bool)
            or not isinstance(self.jitter_ratio, (int, float))
            or not math.isfinite(self.jitter_ratio)
            or not 0 <= self.jitter_ratio <= 1
        ):
            raise ValueError("jitter_ratio must be between 0 and 1")
        if (
            not isinstance(self.retryable_exceptions, tuple)
            or not self.retryable_exceptions
            or not all(
                isinstance(item, type) and issubclass(item, Exception)
                for item in self.retryable_exceptions
            )
        ):
            raise ValueError("retryable_exceptions must be an immutable tuple of Exception classes")


class RetryExecutor:
    """Execute an async operation with bounded attempts, backoff and a deadline."""

    def __init__(
        self,
        policy: RetryPolicy | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        random_value: Callable[[], float] = random.random,
    ) -> None:
        self.policy = policy or RetryPolicy()
        self._clock = clock
        self._sleep = sleep
        self._random = random_value

    def _delay(self, attempt: int, error: Exception) -> float:
        ceiling = min(
            self.policy.max_delay_seconds,
            self.policy.base_delay_seconds * (2 ** (attempt - 1)),
        )
        random_value = self._random()
        if (
            isinstance(random_value, bool)
            or not isinstance(random_value, (int, float))
            or not math.isfinite(random_value)
            or not 0 <= random_value <= 1
        ):
            raise ValueError("random_value must return a finite number between 0 and 1")
        jitter = 1 - self.policy.jitter_ratio + 2 * self.policy.jitter_ratio * random_value
        delay = ceiling * jitter
        retry_after = getattr(error, "retry_after_seconds", 0.0)
        if isinstance(retry_after, (int, float)) and not isinstance(retry_after, bool):
            delay = max(delay, float(retry_after))
        return delay

    async def run(
        self,
        operation: Callable[[int], Awaitable[T]],
        *,
        timeout_seconds: float | None = None,
    ) -> T:
        """Run operation(attempt_number); cancellation is never caught or retried."""
        if not callable(operation):
            raise ValueError("operation must be callable")
        if timeout_seconds is not None and (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, (int, float))
            or not math.isfinite(timeout_seconds)
            or timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be finite and positive")
        started = self._clock()
        budget = min(
            self.policy.max_elapsed_seconds,
            float(timeout_seconds) if timeout_seconds is not None else float("inf"),
        )
        deadline = started + budget
        last_error: Exception | None = None

        for attempt in range(1, self.policy.max_attempts + 1):
            remaining = deadline - self._clock()
            if remaining <= 0:
                raise RetryDeadlineExceeded(
                    "retry deadline expired before an attempt"
                ) from last_error
            timeout_scope = asyncio.timeout(remaining)
            try:
                async with timeout_scope:
                    return await operation(attempt)
            except asyncio.CancelledError:
                raise
            except TimeoutError as exc:
                if timeout_scope.expired():
                    raise RetryDeadlineExceeded("operation exceeded its retry deadline") from exc
                if not isinstance(exc, self.policy.retryable_exceptions):
                    raise
                last_error = exc
            except Exception as exc:
                if not isinstance(exc, self.policy.retryable_exceptions):
                    raise
                last_error = exc

            if attempt >= self.policy.max_attempts:
                assert last_error is not None
                raise last_error
            delay = self._delay(attempt, last_error)
            remaining = deadline - self._clock()
            if delay >= remaining:
                raise RetryDeadlineExceeded(
                    "backoff would exceed the retry deadline"
                ) from last_error
            await self._sleep(delay)

        raise AssertionError("unreachable retry state")


class IdempotencyConflictError(RuntimeError):
    """An idempotency key was reused with a different request payload."""


@dataclass(slots=True)
class _Outcome(Generic[T]):
    value: T | None = None
    error: BaseException | None = None


@dataclass(slots=True)
class _InFlight(Generic[T]):
    fingerprint: str
    future: asyncio.Future[_Outcome[T]]


class IdempotencyLedger(Generic[T]):
    """In-process concurrent deduplication bound to a canonical request digest.

    This is process-local memory, not a durable or distributed idempotency store.
    """

    def __init__(self, *, max_entries: int = 1024, max_request_bytes: int = 64_000) -> None:
        if isinstance(max_entries, bool) or not isinstance(max_entries, int) or max_entries < 1:
            raise ValueError("max_entries must be a positive integer")
        if (
            isinstance(max_request_bytes, bool)
            or not isinstance(max_request_bytes, int)
            or max_request_bytes < 1
        ):
            raise ValueError("max_request_bytes must be a positive integer")
        self.max_entries = max_entries
        self.max_request_bytes = max_request_bytes
        self._completed: OrderedDict[str, tuple[str, T]] = OrderedDict()
        self._in_flight: dict[str, _InFlight[T]] = {}
        self._lock = asyncio.Lock()

    def _fingerprint(self, payload: Mapping[str, Any]) -> str:
        if not isinstance(payload, Mapping):
            raise ValueError("request_payload must be a mapping")
        try:
            encoded = json.dumps(
                payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
            ).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ValueError("request_payload must be finite JSON data") from exc
        if len(encoded) > self.max_request_bytes:
            raise ValueError("request_payload exceeds the configured size limit")
        return hashlib.sha256(encoded).hexdigest()

    async def execute(
        self,
        key: str,
        request_payload: Mapping[str, Any],
        operation: Callable[[], Awaitable[T]],
    ) -> T:
        """Run once per key+payload; concurrent duplicate callers share the result."""
        if not isinstance(key, str) or not _IDEMPOTENCY_KEY_RE.fullmatch(key):
            raise ValueError("idempotency key must be 1-128 safe ASCII characters")
        if not callable(operation):
            raise ValueError("operation must be callable")
        fingerprint = self._fingerprint(request_payload)
        loop = asyncio.get_running_loop()
        owner = False
        async with self._lock:
            completed = self._completed.get(key)
            if completed is not None:
                old_fingerprint, value = completed
                if old_fingerprint != fingerprint:
                    raise IdempotencyConflictError(
                        "idempotency key was reused with a different payload"
                    )
                self._completed.move_to_end(key)
                return value
            in_flight = self._in_flight.get(key)
            if in_flight is not None:
                if in_flight.fingerprint != fingerprint:
                    raise IdempotencyConflictError(
                        "in-flight idempotency key has a different payload"
                    )
                future = in_flight.future
            else:
                future = loop.create_future()
                self._in_flight[key] = _InFlight(fingerprint, future)
                owner = True

        if not owner:
            outcome = await asyncio.shield(future)
            if outcome.error is not None:
                raise outcome.error
            return outcome.value  # type: ignore[return-value]

        try:
            value = await operation()
        except BaseException as exc:
            async with self._lock:
                self._in_flight.pop(key, None)
                if not future.done():
                    future.set_result(_Outcome(error=exc))
            raise
        else:
            async with self._lock:
                self._completed[key] = (fingerprint, value)
                self._completed.move_to_end(key)
                while len(self._completed) > self.max_entries:
                    self._completed.popitem(last=False)
                self._in_flight.pop(key, None)
                if not future.done():
                    future.set_result(_Outcome(value=value))
            return value


class InvalidCheckpointError(ValueError):
    """A persisted application checkpoint is malformed or unsupported."""


@dataclass(frozen=True, slots=True)
class Checkpoint:
    job_id: str
    step: int
    state: dict[str, Any]
    updated_at: str
    schema_version: int = 1


class CheckpointStore:
    """Atomic local JSON checkpoints; application-level, not ADK session state."""

    def __init__(self, directory: str | Path, *, max_bytes: int = 256_000) -> None:
        if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes < 1:
            raise ValueError("max_bytes must be a positive integer")
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.max_bytes = max_bytes

    @staticmethod
    def _validate_job_id(job_id: str) -> None:
        if not isinstance(job_id, str) or not _JOB_ID_RE.fullmatch(job_id):
            raise ValueError("job_id must be a safe 1-64 character identifier")

    def _path(self, job_id: str) -> Path:
        self._validate_job_id(job_id)
        path = (self.directory / f"{job_id}.json").resolve()
        if not path.is_relative_to(self.directory.resolve()):
            raise ValueError("checkpoint path escaped the configured directory")
        return path

    def save(self, job_id: str, *, step: int, state: Mapping[str, Any]) -> Checkpoint:
        path = self._path(job_id)
        if isinstance(step, bool) or not isinstance(step, int) or step < 0:
            raise ValueError("step must be a non-negative integer")
        if not isinstance(state, Mapping):
            raise ValueError("state must be a mapping")
        checkpoint = {
            "schema_version": 1,
            "job_id": job_id,
            "step": step,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "state": dict(state),
        }
        try:
            encoded = json.dumps(
                checkpoint, ensure_ascii=False, sort_keys=True, allow_nan=False
            ).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ValueError("checkpoint state must contain finite JSON data") from exc
        if len(encoded) > self.max_bytes:
            raise ValueError("checkpoint exceeds the configured size limit")

        fd, temporary_name = tempfile.mkstemp(
            prefix=f".{job_id}.", suffix=".tmp", dir=self.directory
        )
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            Path(temporary_name).replace(path)
        except BaseException:
            try:
                Path(temporary_name).unlink(missing_ok=True)
            finally:
                raise
        return Checkpoint(job_id, step, dict(state), checkpoint["updated_at"])

    def load(self, job_id: str) -> Checkpoint | None:
        path = self._path(job_id)
        if not path.exists():
            return None
        try:
            raw = path.read_bytes()
            if len(raw) > self.max_bytes:
                raise InvalidCheckpointError("checkpoint exceeds the configured size limit")
            data = json.loads(raw, parse_constant=_reject_json_constant)
        except InvalidCheckpointError:
            raise
        except (OSError, json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
            raise InvalidCheckpointError("checkpoint file is unreadable or invalid JSON") from exc
        if not isinstance(data, dict):
            raise InvalidCheckpointError("checkpoint root must be an object")
        schema_version = data.get("schema_version")
        if (
            isinstance(schema_version, bool)
            or not isinstance(schema_version, int)
            or schema_version != 1
        ):
            raise InvalidCheckpointError("unsupported checkpoint schema version")
        if set(data) != {"schema_version", "job_id", "step", "updated_at", "state"}:
            raise InvalidCheckpointError("checkpoint contains missing or unsupported fields")
        if data.get("job_id") != job_id:
            raise InvalidCheckpointError("checkpoint job_id does not match requested job")
        step = data.get("step")
        if isinstance(step, bool) or not isinstance(step, int) or step < 0:
            raise InvalidCheckpointError("checkpoint step must be a non-negative integer")
        state = data.get("state")
        if not isinstance(state, dict):
            raise InvalidCheckpointError("checkpoint state must be an object")
        updated_at = data.get("updated_at")
        if not isinstance(updated_at, str) or not updated_at:
            raise InvalidCheckpointError("checkpoint updated_at is missing")
        try:
            datetime.fromisoformat(updated_at)
        except ValueError as exc:
            raise InvalidCheckpointError(
                "checkpoint updated_at is not a valid ISO timestamp"
            ) from exc
        return Checkpoint(job_id, step, state, updated_at)

    def delete(self, job_id: str) -> bool:
        path = self._path(job_id)
        if not path.exists():
            return False
        path.unlink()
        return True


async def bounded_map(
    items: Sequence[T],
    worker: Callable[[T], Awaitable[R]],
    *,
    max_concurrency: int,
    max_queue_size: int,
) -> list[R]:
    """Process a sequence with a fixed worker pool and bounded producer queue."""
    for name, value in (("max_concurrency", max_concurrency), ("max_queue_size", max_queue_size)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"{name} must be a positive integer")
    if not isinstance(items, Sequence):
        raise ValueError("items must be a finite Sequence")
    if not callable(worker):
        raise ValueError("worker must be callable")
    queue: asyncio.Queue[object] = asyncio.Queue(maxsize=max_queue_size)
    sentinel = object()
    results: list[Any] = [None] * len(items)
    errors: list[Exception] = []

    async def worker_loop() -> None:
        while True:
            item = await queue.get()
            try:
                if item is sentinel:
                    return
                index, value = item  # type: ignore[misc]
                if errors:
                    continue
                try:
                    results[index] = await worker(value)
                except Exception as exc:
                    errors.append(exc)
            finally:
                queue.task_done()

    async def produce() -> None:
        for index, item in enumerate(items):
            await queue.put((index, item))
        for _ in range(max_concurrency):
            await queue.put(sentinel)

    async with asyncio.TaskGroup() as group:
        for _ in range(max_concurrency):
            group.create_task(worker_loop())
        group.create_task(produce())
    if errors:
        raise errors[0]
    return results


class ShutdownTimeoutError(TimeoutError):
    """One or more background tasks did not stop within the shutdown budget."""


class ShutdownFlushError(RuntimeError):
    """The shutdown flush failed or timed out."""


class ShutdownTaskError(RuntimeError):
    """One or more background tasks failed before shutdown completed."""


@dataclass(frozen=True, slots=True)
class ShutdownReport:
    completed_tasks: int
    cancelled_tasks: int
    failed_tasks: int
    flush_succeeded: bool


async def graceful_shutdown(
    tasks: Sequence[asyncio.Task[Any]],
    stop_event: asyncio.Event,
    flush: Callable[[], Any],
    *,
    timeout_seconds: float = 2.0,
    cancellation_timeout_seconds: float = 1.0,
    flush_timeout_seconds: float = 1.0,
) -> ShutdownReport:
    """Signal, await, cancel stragglers and flush telemetry/resources before return."""
    for name, value in (
        ("timeout_seconds", timeout_seconds),
        ("cancellation_timeout_seconds", cancellation_timeout_seconds),
        ("flush_timeout_seconds", flush_timeout_seconds),
    ):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
        ):
            raise ValueError(f"{name} must be finite and positive")
    if not callable(flush):
        raise ValueError("flush must be callable")
    if not isinstance(stop_event, asyncio.Event):
        raise ValueError("stop_event must be an asyncio.Event")
    if not all(isinstance(task, asyncio.Task) for task in tasks):
        raise ValueError("tasks must contain asyncio.Task instances")
    stop_event.set()
    task_set = set(tasks)
    if task_set:
        done, pending = await asyncio.wait(task_set, timeout=timeout_seconds)
    else:
        done, pending = set(), set()
    if pending:
        for task in pending:
            task.cancel()
        cancelled_done, pending = await asyncio.wait(pending, timeout=cancellation_timeout_seconds)
        done |= cancelled_done
    cancelled = sum(task.cancelled() for task in done)

    flush_succeeded = False
    flush_error: Exception | None = None
    try:
        result = flush()
        if inspect.isawaitable(result):
            result = await asyncio.wait_for(result, timeout=flush_timeout_seconds)
        if result is False:
            raise ShutdownFlushError("flush callback reported failure")
        flush_succeeded = True
    except Exception as exc:
        flush_error = exc

    # Retrieve task exceptions so shutdown does not leave unobserved failures.
    failures: list[Exception] = []
    for task in done:
        if not task.cancelled():
            try:
                failure = task.exception()
                if failure is not None:
                    failures.append(failure)
            except asyncio.CancelledError:
                pass

    if pending:
        raise ShutdownTimeoutError(f"{len(pending)} background task(s) did not stop")
    if flush_error is not None:
        if isinstance(flush_error, ShutdownFlushError):
            raise flush_error
        raise ShutdownFlushError("shutdown flush failed or timed out") from flush_error
    if failures:
        failure_types = ", ".join(sorted({type(item).__name__ for item in failures}))
        raise ShutdownTaskError(f"{len(failures)} background task(s) failed: {failure_types}")
    return ShutdownReport(
        completed_tasks=len(done) - cancelled,
        cancelled_tasks=cancelled,
        failed_tasks=len(failures),
        flush_succeeded=flush_succeeded,
    )
