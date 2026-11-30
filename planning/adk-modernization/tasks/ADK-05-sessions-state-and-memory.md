# ADK-05 — Build session, state and memory examples with lifecycle guarantees

> Status: planning specification · Priority: P1  
> Dependencies: ADK-01 and ADK-03; ADK-08 harness recommended

## Objective
Clarify session vs durable memory; show in-memory and supported persistent session store, state scope/ownership, concurrent updates, serialization, user-approved memory, summarization, retention/deletion and tenant isolation.

## Scope and expected improvements
- [ ] Clarify session vs durable memory; show in-memory and supported persistent session store, state scope/ownership, concurrent updates, serialization, user-approved memory, summarization, retention/deletion and tenant isolation.

## Deliverables
- [ ] Session lifecycle examples
- [ ] minimal persistence adapter
- [ ] deterministic memory fake
- [ ] privacy/lifecycle guide.

## Required test cases
1. [ ] Create/read/update/delete
2. [ ] cross-user/session isolation
3. [ ] concurrent update
4. [ ] invalid serialization
5. [ ] memory tenant filtering
6. [ ] deletion removes index/cache records
7. [ ] summary preserves facts and does not elevate untrusted text to instructions.

## Acceptance criteria
- [ ] No implicit durable memory
- [ ] lifecycle and deletion explicit
- [ ] persistence failures visible and safe.

## Regression and compatibility gates
- [ ] Record baseline behaviour before changing existing examples.
- [ ] Run the complete relevant suite, not just newly added tests.
- [ ] Default checks are deterministic, offline and credential-free.
- [ ] Test negative/failure paths and resource boundaries, not only happy paths.
- [ ] Verify imports, dependency metadata, run commands and docs against the supported SDK matrix.
- [ ] Report exact commands, pass/fail counts, skipped checks and known limitations.
- [ ] Do not merge without review and explicit approval.

## Out of scope
No opaque autonomous memory collection or sensitive profiling.

## Implementation notes
Keep changes reviewable. Update relevant example READMEs in the implementation PR. If an API or dependency cannot be verified from an official source, document the blocker and propose an explicit optional/archive path rather than inventing behaviour.
