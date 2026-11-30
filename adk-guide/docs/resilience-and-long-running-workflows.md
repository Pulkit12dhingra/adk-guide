# Resilience, retries and long-running ADK workflows

The examples provide explicit application-level controls for transient failures, deadlines, cancellation, idempotency, bounded concurrency, checkpoint/resume and shutdown. They do not imply that ADK automatically retries tools or persists arbitrary workflow state.

## Failure-mode map

| Failure mode | Control | Behaviour | Important boundary |
|---|---|---|---|
| Temporary network/service error | `RetryExecutor` | Exponential backoff, bounded attempts, jitter, optional server retry-after and total elapsed deadline | Retry only explicitly classified transient exceptions |
| Permanent validation/auth error | Error classification | Propagates immediately; no retry | Caller defines the retryable exception set |
| Deadline exceeded | `RetryExecutor` / `run_with_deadline` | Stops attempts or signals ADK `abort_signal`; waits for cleanup and cancels the consumer if needed | Async cancellation is cooperative; blocking code may not stop |
| Duplicate side-effect request | `IdempotencyLedger` | Concurrent duplicate calls with the same key and payload share one result; key reuse with a different payload is rejected | In-memory, per-process, bounded cache; production needs durable storage and a database uniqueness constraint |
| Process interruption | `CheckpointStore` | Versioned JSON checkpoint written with fsync and atomic replacement; job resumes from last saved step | Application-level local file example, not ADK-managed state or distributed workflow persistence |
| Unbounded task fan-out | `bounded_map` | Fixed worker count and bounded producer queue provide backpressure | Input must be a finite sequence; result list still scales with input size |
| Shutdown / deployment restart | `graceful_shutdown` | Signals workers, waits, cancels stragglers, flushes resources and reports failures | Does not silently claim success if a task refuses cancellation or flush fails |

## Retry policy

`RetryPolicy` bounds attempts and elapsed time. Backoff grows exponentially up to a cap and applies configurable jitter. A `RetryAfterError` can carry a minimum server-suggested delay. `RetryExecutor` propagates `asyncio.CancelledError` and does not retry permanent errors.

Use retries around idempotent operations such as reads or writes protected by a durable idempotency key. Do not blindly retry a model generation or payment call: it may incur another charge or duplicate a side effect. The retry helper does not infer whether an operation is safe.

## Idempotency and deduplication

`IdempotencyLedger` canonicalizes and hashes the request payload, never stores the raw payload, and binds it to a bounded opaque key. Concurrent calls with the same key/payload share the in-flight result. A different payload with the same key raises `IdempotencyConflictError`. Failed operations are not cached, so the caller may retry after correcting the failure.

The included ledger is process-local and evicts old completed entries. It is not safe across multiple workers or restarts. Production systems should store key, payload fingerprint and result/status in a durable database with a unique constraint and an explicit expiry/retention policy.

## Deadlines and cancellation with ADK Runner

`run_with_deadline` wraps the current `Runner.run_async` API and passes an `asyncio.Event` as `abort_signal`. At deadline it signals abort, waits for the run task to finish, then cancels the consumer task if needed. If cleanup still does not complete, `RunnerCleanupTimeout` is raised. External cancellation also signals abort and awaits cleanup.

The wrapper does not automatically retry the ADK run. A model call may be billable or non-idempotent; decide retry semantics at the application boundary.

## Checkpoint and resume

`CheckpointStore` writes a versioned, bounded JSON object using a temporary file, `fsync` and atomic replace. It rejects path traversal, unsupported schema versions, malformed JSON, non-finite values, oversized files and mismatched job IDs. `run_checkpointed_steps` is an illustrative application-level resume loop.

A checkpoint is not a transaction log. Persist only the minimum state required to resume. For production, add encryption/access control, schema migrations, durable storage and atomic coordination between checkpoint advancement and external side effects.

## Backpressure and graceful shutdown

`bounded_map` creates a fixed number of workers and a bounded queue; it does not create one task per input item. Worker failures are surfaced after the pool drains queued work. Cancellation propagates through the `TaskGroup` and worker `finally` blocks.

`graceful_shutdown` sets a stop event, waits for tasks, cancels stragglers, executes a flush callback and raises explicit errors for pending tasks, task failures or failed flushes. Synchronous flush callbacks must return promptly; use an async flush callback with its own timeout for slow I/O.

## Run the tests

```bash
uv sync --locked --group dev
uv run --no-sync python -m pytest tests/test_resilience.py -q
```

All tests use fake clocks, synthetic operations, temporary files and fake Runner instances. No credentials, live model calls, paid queues or hosted infrastructure are required.
