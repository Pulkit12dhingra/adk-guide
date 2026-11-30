# ADK resilience and long-running workflow examples

These examples show application-level resilience patterns around ADK and async Python. The tests and notebook are offline; only `agent_deadline.py` makes a model request.

## Run offline examples and tests

```bash
uv run --no-sync python -m pytest tests/test_resilience.py -q
uv run python -m examples.resilience.long_running_job
```

`long_running_job.py` demonstrates bounded retries, an in-process idempotency ledger, application-level checkpoint/resume, bounded concurrency and graceful shutdown/flush.

## ADK Runner deadline example

Set `GOOGLE_API_KEY` or configure Vertex AI authentication, then:

```bash
export ADK_RUN_TIMEOUT_SECONDS=20
uv run python -m examples.resilience.agent_deadline
```

The wrapper uses ADK `Runner.run_async(..., abort_signal=...)`, signals cooperative abort at the deadline, waits for cleanup and cancels the consumer task if necessary. If the task still refuses cancellation it raises `RunnerCleanupTimeout` instead of silently abandoning it.

## Important boundaries

- Retry only classified transient failures. Never retry arbitrary exceptions by default.
- Retrying a side effect is safe only when the downstream operation has a real idempotency guarantee. The included ledger is process-local memory, not a distributed or durable store.
- The JSON checkpoint store is an application-level example, not ADK-managed session persistence or a durable workflow engine. It uses atomic file replacement and strict version/size checks.
- `bounded_map` uses a fixed worker pool and bounded queue. It accepts a finite sequence, so result storage is still proportional to the input size.
- Cancellation is cooperative. Blocking synchronous code and clients that ignore cancellation need their own I/O timeouts or process isolation.
- Checkpoint state can contain sensitive information. Store only the minimum necessary and protect/encrypt production state.
