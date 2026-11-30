"""Deterministic tests for retries, idempotency, checkpoints and shutdown."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from examples.resilience.long_running_job import run_checkpointed_steps
from examples.resilience.primitives import (
    CheckpointStore,
    IdempotencyConflictError,
    IdempotencyLedger,
    InvalidCheckpointError,
    RetryAfterError,
    RetryDeadlineExceeded,
    RetryExecutor,
    RetryPolicy,
    ShutdownFlushError,
    ShutdownTaskError,
    TransientError,
    bounded_map,
    graceful_shutdown,
)
from examples.resilience.runner import (
    RunnerCleanupError,
    RunnerCleanupTimeout,
    RunnerDeadlineExceeded,
    run_with_deadline,
)


@pytest.mark.asyncio
async def test_retry_distinguishes_transient_and_permanent_errors() -> None:
    attempts = 0

    async def flaky(attempt: int) -> str:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise TransientError("temporary")
        return "ok"

    retry = RetryExecutor(
        RetryPolicy(max_attempts=3, base_delay_seconds=0, max_delay_seconds=0, jitter_ratio=0)
    )
    assert await retry.run(flaky) == "ok"
    assert attempts == 2

    permanent_attempts = 0

    async def permanent(attempt: int) -> None:
        nonlocal permanent_attempts
        permanent_attempts += 1
        raise ValueError("not retryable")

    with pytest.raises(ValueError, match="not retryable"):
        await retry.run(permanent)
    assert permanent_attempts == 1


@pytest.mark.asyncio
async def test_retry_respects_max_attempts_and_elapsed_deadline() -> None:
    attempts = 0

    async def always_transient(attempt: int) -> None:
        nonlocal attempts
        attempts += 1
        raise TransientError("temporary")

    bounded = RetryExecutor(
        RetryPolicy(max_attempts=2, base_delay_seconds=0, max_delay_seconds=0, jitter_ratio=0)
    )
    with pytest.raises(TransientError):
        await bounded.run(always_transient)
    assert attempts == 2

    clock_value = 0.0
    deadline_attempts = 0

    def clock() -> float:
        return clock_value

    async def advance(delay: float) -> None:
        nonlocal clock_value
        clock_value += delay

    async def transient_again(attempt: int) -> None:
        nonlocal deadline_attempts
        deadline_attempts += 1
        raise TransientError("still unavailable")

    deadline_retry = RetryExecutor(
        RetryPolicy(
            max_attempts=5,
            base_delay_seconds=0.4,
            max_delay_seconds=0.4,
            max_elapsed_seconds=0.5,
            jitter_ratio=0,
        ),
        clock=clock,
        sleep=advance,
        random_value=lambda: 0.5,
    )
    with pytest.raises(RetryDeadlineExceeded, match="backoff"):
        await deadline_retry.run(transient_again)
    assert deadline_attempts == 2
    assert clock_value == pytest.approx(0.4)


@pytest.mark.asyncio
async def test_retry_timeout_and_retry_after_hint() -> None:
    retry = RetryExecutor(
        RetryPolicy(max_attempts=3, base_delay_seconds=0, max_delay_seconds=0, jitter_ratio=0)
    )
    with pytest.raises(RetryDeadlineExceeded, match="deadline"):
        await retry.run(lambda attempt: asyncio.sleep(0.1), timeout_seconds=0.005)

    attempts = 0
    delays: list[float] = []

    async def sleeper(delay: float) -> None:
        delays.append(delay)

    async def retry_after(attempt: int) -> str:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RetryAfterError("slow down", retry_after_seconds=0.25)
        return "ok"

    retry_with_hint = RetryExecutor(
        RetryPolicy(max_attempts=2, base_delay_seconds=0.05, max_delay_seconds=0.5, jitter_ratio=0),
        sleep=sleeper,
        random_value=lambda: 0.5,
    )
    assert await retry_with_hint.run(retry_after) == "ok"
    assert delays == [0.25]


@pytest.mark.asyncio
async def test_retry_propagates_cancellation_without_retrying() -> None:
    attempts = 0

    async def cancelled(attempt: int) -> None:
        nonlocal attempts
        attempts += 1
        raise asyncio.CancelledError()

    retry = RetryExecutor()
    with pytest.raises(asyncio.CancelledError):
        await retry.run(cancelled)
    assert attempts == 1


@pytest.mark.asyncio
async def test_idempotency_ledger_deduplicates_concurrent_duplicate_side_effects() -> None:
    ledger: IdempotencyLedger[str] = IdempotencyLedger()
    calls = 0

    async def side_effect() -> str:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.01)
        return "processed"

    results = await asyncio.gather(
        *[
            ledger.execute("invoice-1", {"invoice": "1", "amount": 50}, side_effect)
            for _ in range(8)
        ]
    )
    assert results == ["processed"] * 8
    assert calls == 1


@pytest.mark.asyncio
async def test_idempotency_key_is_bound_to_payload_and_failed_work_can_retry() -> None:
    ledger: IdempotencyLedger[str] = IdempotencyLedger()
    calls = 0

    async def side_effect() -> str:
        nonlocal calls
        calls += 1
        return "done"

    await ledger.execute("payment-1", {"amount": 10}, side_effect)
    with pytest.raises(IdempotencyConflictError):
        await ledger.execute("payment-1", {"amount": 100}, side_effect)
    assert calls == 1

    async def fail() -> str:
        raise TransientError("temporary failure")

    with pytest.raises(TransientError):
        await ledger.execute("retryable-1", {"payload": "x"}, fail)
    assert await ledger.execute("retryable-1", {"payload": "x"}, side_effect) == "done"
    with pytest.raises(ValueError, match="idempotency key"):
        await ledger.execute("../unsafe", {}, side_effect)


@pytest.mark.asyncio
async def test_checkpoint_store_round_trips_and_resumes_at_last_saved_step(tmp_path: Path) -> None:
    store = CheckpointStore(tmp_path / "checkpoints")

    async def add_a(state: dict) -> dict:
        return {**state, "items": [*state.get("items", []), "a"]}

    async def add_b(state: dict) -> dict:
        return {**state, "items": [*state["items"], "b"]}

    async def add_c(state: dict) -> dict:
        return {**state, "items": [*state["items"], "c"]}

    partial = await run_checkpointed_steps("job-1", [add_a, add_b], store)
    assert partial["items"] == ["a", "b"]
    assert store.load("job-1").step == 2
    final = await run_checkpointed_steps("job-1", [add_a, add_b, add_c], store)
    assert final["items"] == ["a", "b", "c"]
    assert store.load("job-1").step == 3
    assert store.delete("job-1") is True
    assert store.load("job-1") is None


@pytest.mark.parametrize(
    "payload",
    [
        "{not-json",
        json.dumps(
            {"schema_version": 2, "job_id": "job-1", "step": 0, "updated_at": "now", "state": {}}
        ),
        json.dumps(
            {"schema_version": True, "job_id": "job-1", "step": 0, "updated_at": "now", "state": {}}
        ),
        '{"schema_version":1,"job_id":"job-1","step":0,"updated_at":"now","state":{"x":NaN}}',
    ],
)
def test_invalid_checkpoint_fails_closed(tmp_path: Path, payload: str) -> None:
    store = CheckpointStore(tmp_path / "checkpoints")
    path = store._path("job-1")
    path.write_text(payload, encoding="utf-8")
    with pytest.raises(InvalidCheckpointError):
        store.load("job-1")


def test_checkpoint_rejects_path_traversal_and_oversized_state(tmp_path: Path) -> None:
    store = CheckpointStore(tmp_path / "checkpoints", max_bytes=80)
    with pytest.raises(ValueError, match="job_id"):
        store.load("../outside")
    with pytest.raises(ValueError, match="size limit"):
        store.save("job-1", step=1, state={"blob": "x" * 500})


@pytest.mark.asyncio
async def test_bounded_map_enforces_concurrency_limit_and_preserves_order() -> None:
    active = 0
    maximum = 0

    async def worker(item: int) -> int:
        nonlocal active, maximum
        active += 1
        maximum = max(maximum, active)
        try:
            await asyncio.sleep(0.005)
            return item * 10
        finally:
            active -= 1

    results = await bounded_map(list(range(10)), worker, max_concurrency=3, max_queue_size=2)
    assert results == [item * 10 for item in range(10)]
    assert maximum <= 3
    assert active == 0


@pytest.mark.asyncio
async def test_bounded_map_cancellation_cleans_up_workers() -> None:
    active = 0
    started = asyncio.Event()

    async def worker(item: int) -> int:
        nonlocal active
        active += 1
        started.set()
        try:
            await asyncio.Event().wait()
            return item
        finally:
            active -= 1

    task = asyncio.create_task(
        bounded_map(list(range(20)), worker, max_concurrency=2, max_queue_size=1)
    )
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert active == 0


@pytest.mark.asyncio
async def test_graceful_shutdown_signals_workers_and_flushes() -> None:
    stop_event = asyncio.Event()
    cleanup = asyncio.Event()
    flush_calls = 0

    async def worker() -> None:
        try:
            await stop_event.wait()
        finally:
            cleanup.set()

    async def flush() -> bool:
        nonlocal flush_calls
        flush_calls += 1
        return True

    task = asyncio.create_task(worker())
    report = await graceful_shutdown([task], stop_event, flush)
    assert cleanup.is_set()
    assert flush_calls == 1
    assert report.flush_succeeded is True
    assert report.completed_tasks == 1
    assert report.cancelled_tasks == 0
    assert report.failed_tasks == 0


@pytest.mark.asyncio
async def test_graceful_shutdown_cancels_stragglers_and_still_flushes() -> None:
    stop_event = asyncio.Event()
    cleanup = asyncio.Event()
    flush_calls = 0

    async def worker() -> None:
        try:
            await asyncio.Event().wait()
        finally:
            cleanup.set()

    def flush() -> bool:
        nonlocal flush_calls
        flush_calls += 1
        return True

    task = asyncio.create_task(worker())
    report = await graceful_shutdown(
        [task], stop_event, flush, timeout_seconds=0.005, cancellation_timeout_seconds=0.1
    )
    assert task.cancelled()
    assert cleanup.is_set()
    assert flush_calls == 1
    assert report.cancelled_tasks == 1


@pytest.mark.asyncio
async def test_graceful_shutdown_reports_tasks_that_ignore_cancellation() -> None:
    stop_event = asyncio.Event()
    flush_called = False

    async def stubborn_worker() -> None:
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            await asyncio.sleep(0.03)

    def flush() -> bool:
        nonlocal flush_called
        flush_called = True
        return True

    task = asyncio.create_task(stubborn_worker())
    with pytest.raises(TimeoutError, match="did not stop"):
        await graceful_shutdown(
            [task],
            stop_event,
            flush,
            timeout_seconds=0.001,
            cancellation_timeout_seconds=0.001,
        )
    assert flush_called is True
    await task  # Ensure the deliberately slow cleanup task is not leaked by the test.


@pytest.mark.asyncio
async def test_graceful_shutdown_reports_task_and_flush_failures() -> None:
    stop_event = asyncio.Event()

    async def failed_worker() -> None:
        raise ValueError("private worker failure")

    with pytest.raises(ShutdownTaskError, match="ValueError"):
        await graceful_shutdown([asyncio.create_task(failed_worker())], stop_event, lambda: True)

    with pytest.raises(ShutdownFlushError):
        await graceful_shutdown([], asyncio.Event(), lambda: False)


class FakeRunner:
    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.cleaned = asyncio.Event()

    async def run_async(self, *, abort_signal: asyncio.Event, **kwargs):
        del kwargs
        self.started.set()
        try:
            yield "started"
            await abort_signal.wait()
            yield "aborted"
        finally:
            self.cleaned.set()


@pytest.mark.asyncio
async def test_adk_runner_deadline_signals_abort_and_awaits_cleanup() -> None:
    runner = FakeRunner()
    with pytest.raises(RunnerDeadlineExceeded):
        await run_with_deadline(
            runner,
            timeout_seconds=0.01,
            cleanup_timeout_seconds=0.2,
            user_id="u",
            session_id="s",
        )
    with pytest.raises(ValueError, match="managed"):
        await run_with_deadline(runner, timeout_seconds=1, abort_signal=asyncio.Event())
    assert runner.started.is_set()
    assert runner.cleaned.is_set()


@pytest.mark.asyncio
async def test_adk_runner_external_cancellation_cleans_up_consumer_task() -> None:
    runner = FakeRunner()
    task = asyncio.create_task(
        run_with_deadline(
            runner,
            timeout_seconds=10,
            cleanup_timeout_seconds=0.2,
            user_id="u",
            session_id="s",
        )
    )
    await runner.started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert runner.cleaned.is_set()


@pytest.mark.asyncio
async def test_idempotency_owner_cancellation_releases_inflight_key() -> None:
    ledger: IdempotencyLedger[str] = IdempotencyLedger()
    started = asyncio.Event()

    async def blocked() -> str:
        started.set()
        await asyncio.Event().wait()
        return "never"

    owner = asyncio.create_task(ledger.execute("cancel-1", {"request": 1}, blocked))
    await started.wait()
    waiter = asyncio.create_task(ledger.execute("cancel-1", {"request": 1}, blocked))
    await asyncio.sleep(0)
    owner.cancel()
    with pytest.raises(asyncio.CancelledError):
        await owner
    with pytest.raises(asyncio.CancelledError):
        await waiter

    async def recovered() -> str:
        return "recovered"

    assert await ledger.execute("cancel-1", {"request": 1}, recovered) == "recovered"


@pytest.mark.asyncio
async def test_adk_runner_cleanup_error_is_not_silently_suppressed() -> None:
    class ErrorDuringAbort:
        async def run_async(self, *, abort_signal, **kwargs):
            del kwargs
            yield "started"
            await abort_signal.wait()
            raise RuntimeError("private cleanup detail")

    with pytest.raises(RunnerCleanupError, match="RuntimeError"):
        await run_with_deadline(
            ErrorDuringAbort(), timeout_seconds=0.01, cleanup_timeout_seconds=0.1
        )


@pytest.mark.asyncio
async def test_adk_runner_reports_non_cooperative_cancellation_without_leaking_test_task() -> None:
    class StubbornRunner:
        def __init__(self):
            self.release = asyncio.Event()
            self.cleaned = asyncio.Event()

        async def run_async(self, *, abort_signal, **kwargs):
            del abort_signal, kwargs
            try:
                yield "started"
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                await self.release.wait()
            finally:
                self.cleaned.set()

    runner = StubbornRunner()
    with pytest.raises(RunnerCleanupTimeout):
        await run_with_deadline(runner, timeout_seconds=0.01, cleanup_timeout_seconds=0.005)
    runner.release.set()
    await asyncio.wait_for(runner.cleaned.wait(), timeout=0.1)


@pytest.mark.asyncio
async def test_bounded_map_surfaces_worker_failure_without_leaking_workers() -> None:
    active = 0

    async def worker(item: int) -> int:
        nonlocal active
        active += 1
        try:
            await asyncio.sleep(0)
            if item == 2:
                raise ValueError("synthetic worker failure")
            return item
        finally:
            active -= 1

    with pytest.raises(ValueError, match="synthetic worker failure"):
        await bounded_map(list(range(20)), worker, max_concurrency=3, max_queue_size=2)
    assert active == 0
