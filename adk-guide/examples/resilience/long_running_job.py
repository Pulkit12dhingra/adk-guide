"""Credential-free example of retries, deduplication, checkpoint/resume and backpressure."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Awaitable, Callable, Sequence

from examples.resilience.primitives import (
    CheckpointStore,
    IdempotencyLedger,
    RetryExecutor,
    RetryPolicy,
    TransientError,
    bounded_map,
    graceful_shutdown,
)


async def run_checkpointed_steps(
    job_id: str,
    steps: Sequence[Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]],
    store: CheckpointStore,
) -> dict[str, Any]:
    """Resume from the last successfully saved step (application-level checkpoint)."""
    checkpoint = store.load(job_id)
    state = dict(checkpoint.state) if checkpoint else {}
    start_step = checkpoint.step if checkpoint else 0
    for index in range(start_step, len(steps)):
        state = await steps[index](state)
        store.save(job_id, step=index + 1, state=state)
    return state


async def main() -> None:
    data_dir = Path("data/resilience")
    checkpoints = CheckpointStore(data_dir / "checkpoints")

    async def step_one(state: dict[str, Any]) -> dict[str, Any]:
        return {**state, "research": "complete"}

    async def step_two(state: dict[str, Any]) -> dict[str, Any]:
        return {**state, "analysis": "complete"}

    async def step_three(state: dict[str, Any]) -> dict[str, Any]:
        return {**state, "report": "ready"}

    steps = [step_one, step_two, step_three]
    # Simulate a process interruption after step two, then resume the full plan.
    await run_checkpointed_steps("demo-job", steps[:2], checkpoints)
    final_state = await run_checkpointed_steps("demo-job", steps, checkpoints)
    print("Resumed checkpoint:", final_state)

    retry_attempts = 0

    async def transient_operation(attempt: int) -> str:
        nonlocal retry_attempts
        retry_attempts += 1
        if attempt == 1:
            raise TransientError("synthetic temporary failure")
        return "recovered"

    retry = RetryExecutor(
        RetryPolicy(
            max_attempts=3,
            base_delay_seconds=0,
            max_delay_seconds=0,
            max_elapsed_seconds=2,
            jitter_ratio=0,
        )
    )
    print("Retry result:", await retry.run(transient_operation), "attempts:", retry_attempts)

    ledger: IdempotencyLedger[str] = IdempotencyLedger()
    side_effect_count = 0

    async def charge_invoice() -> str:
        nonlocal side_effect_count
        side_effect_count += 1
        return "invoice-processed"

    first = await ledger.execute("invoice-42", {"invoice_id": "42", "amount": 100}, charge_invoice)
    duplicate = await ledger.execute(
        "invoice-42", {"invoice_id": "42", "amount": 100}, charge_invoice
    )
    print("Idempotent result:", first, duplicate, "side effects:", side_effect_count)

    async def work(item: int) -> int:
        await asyncio.sleep(0.01)
        return item * 2

    print(
        "Bounded concurrent results:",
        await bounded_map(list(range(6)), work, max_concurrency=2, max_queue_size=2),
    )

    stop_event = asyncio.Event()

    async def background_worker() -> None:
        await stop_event.wait()

    worker_task = asyncio.create_task(background_worker())
    shutdown = await graceful_shutdown(
        [worker_task],
        stop_event,
        flush=lambda: True,
        timeout_seconds=0.5,
    )
    print("Graceful shutdown:", shutdown)


if __name__ == "__main__":
    asyncio.run(main())
