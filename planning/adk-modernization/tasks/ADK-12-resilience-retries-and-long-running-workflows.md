# ADK-12 — Add resilience patterns for timeouts, retries and long-running agents

> Planning specification · Priority: P2  
> Dependencies: ADK-04, ADK-06 and ADK-08

## Objective and scope
Implement error-aware bounded retries/backoff, deadlines, cancellation, graceful shutdown, idempotency, deduplication and checkpoint/resume only where supported or clearly labelled application-level.

## Deliverables
Retry/timeout examples; long-running workflow sample; failure-mode table.

## Required test cases
1. [ ] Transient vs permanent errors
2. [ ] max attempts/deadline
3. [ ] duplicate side effect prevented
4. [ ] cancellation cleanup
5. [ ] shutdown flush
6. [ ] invalid checkpoint safe failure
7. [ ] concurrency/backpressure bounds.

## Acceptance criteria
- [ ] Retries bounded
- [ ] side effects idempotent or deduplicated
- [ ] background tasks not silently abandoned.

## Regression gates
- [ ] Capture baseline behaviour before refactoring.
- [ ] Run the complete relevant suite and report exact commands/results.
- [ ] Keep default checks deterministic, offline and credential-free.
- [ ] Cover negative paths, time/resource limits and privacy boundaries.
- [ ] Verify SDK APIs and dependencies against the compatibility matrix.
- [ ] Update the relevant example documentation in the implementation PR.
- [ ] Do not merge without review and explicit approval.

## Out of scope
No distributed queue or paid scheduler requirement.

Implementation must remain independently reviewable. If an API cannot be verified, document the limitation rather than inventing behaviour.
