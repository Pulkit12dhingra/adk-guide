# ADK-04 — Validate orchestration, graph workflows and human approval

> Status: planning specification · Priority: P1  
> Dependencies: ADK-01 and ADK-03

## Objective
Audit SequentialAgent, ParallelAgent, LoopAgent, routing, graph/DAG claims and custom BaseAgent against official APIs. Demonstrate state handoff, fan-out/fan-in, bounded loops, failure propagation and explicit human approval lifecycle.

## Scope and expected improvements
- [ ] Audit SequentialAgent, ParallelAgent, LoopAgent, routing, graph/DAG claims and custom BaseAgent against official APIs.
- [ ] Demonstrate state handoff, fan-out/fan-in, bounded loops, failure propagation and explicit human approval lifecycle.

## Deliverables
- [ ] Updated workflow samples
- [ ] deterministic fake-agent workflow
- [ ] approval state-transition documentation.

## Required test cases
1. [ ] Sequential order/state
2. [ ] parallel branch success/failure
3. [ ] loop success/max-iteration
4. [ ] every route/default
5. [ ] HITL approve/reject/expiry/duplicate/resume
6. [ ] cancellation, exception and cleanup.

## Acceptance criteria
- [ ] Claims match SDK semantics
- [ ] loops and calls bounded
- [ ] protected action cannot run before approval
- [ ] duplicate approval idempotent.

## Regression and compatibility gates
- [ ] Record baseline behaviour before changing existing examples.
- [ ] Run the complete relevant suite, not just newly added tests.
- [ ] Default checks are deterministic, offline and credential-free.
- [ ] Test negative/failure paths and resource boundaries, not only happy paths.
- [ ] Verify imports, dependency metadata, run commands and docs against the supported SDK matrix.
- [ ] Report exact commands, pass/fail counts, skipped checks and known limitations.
- [ ] Do not merge without review and explicit approval.

## Out of scope
No generic workflow engine or distributed scheduler.

## Implementation notes
Keep changes reviewable. Update relevant example READMEs in the implementation PR. If an API or dependency cannot be verified from an official source, document the blocker and propose an explicit optional/archive path rather than inventing behaviour.
