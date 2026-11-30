"""Deadline and cancellation wrapper for the supported ADK Runner API."""

from __future__ import annotations

import asyncio
import math
from typing import Any


class RunnerDeadlineExceeded(TimeoutError):
    """The ADK invocation exceeded its application-level deadline."""


class RunnerCleanupTimeout(RuntimeError):
    """The ADK run task did not stop after abort and cancellation signals."""


class RunnerCleanupError(RuntimeError):
    """The ADK run task failed while processing an abort/cleanup signal."""


async def _stop_run_task(task: asyncio.Task[Any], cleanup_timeout_seconds: float) -> None:
    """Wait for cooperative exit, cancel if needed, and never hide cleanup errors."""
    done, pending = await asyncio.wait({task}, timeout=cleanup_timeout_seconds)
    if pending:
        task.cancel()
        done, pending = await asyncio.wait({task}, timeout=cleanup_timeout_seconds)
    if pending:
        raise RunnerCleanupTimeout("ADK run task did not stop after cancellation")
    if task.cancelled():
        return
    error = task.exception()
    if error is not None:
        raise RunnerCleanupError(
            f"ADK run task failed during abort cleanup ({type(error).__name__})"
        ) from error


async def run_with_deadline(
    runner: Any,
    *,
    timeout_seconds: float,
    cleanup_timeout_seconds: float = 1.0,
    **run_kwargs: Any,
) -> list[Any]:
    """Collect ADK events until completion or a deadline, then clean up explicitly.

    The current ADK `Runner.run_async` accepts `abort_signal`. On deadline this
    wrapper signals it, waits briefly for cooperative shutdown, then cancels
    the consumer task. If the task still refuses cancellation it raises
    `RunnerCleanupTimeout` rather than silently abandoning the task.
    """
    for name, value in (
        ("timeout_seconds", timeout_seconds),
        ("cleanup_timeout_seconds", cleanup_timeout_seconds),
    ):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value <= 0
        ):
            raise ValueError(f"{name} must be finite and positive")

    if "abort_signal" in run_kwargs:
        raise ValueError("abort_signal is managed by run_with_deadline")
    abort_signal = asyncio.Event()

    async def collect_events() -> list[Any]:
        events: list[Any] = []
        async for event in runner.run_async(**run_kwargs, abort_signal=abort_signal):
            events.append(event)
        return events

    run_task = asyncio.create_task(collect_events(), name="adk-run-with-deadline")
    deadline_scope = asyncio.timeout(timeout_seconds)
    try:
        async with deadline_scope:
            return await asyncio.shield(run_task)
    except TimeoutError as exc:
        if not deadline_scope.expired():
            raise
        abort_signal.set()
        try:
            await _stop_run_task(run_task, cleanup_timeout_seconds)
        except RunnerCleanupTimeout as cleanup_error:
            raise cleanup_error from exc
        raise RunnerDeadlineExceeded("ADK invocation exceeded its deadline") from exc
    except asyncio.CancelledError:
        abort_signal.set()
        await _stop_run_task(run_task, cleanup_timeout_seconds)
        raise
