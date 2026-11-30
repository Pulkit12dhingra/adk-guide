# ADK-08 — Create deterministic test harness and validate runnable examples

> Status: planning specification · Priority: P0  
> Dependencies: ADK-01 and ADK-02; scaffolding may start now

## Objective
Add unit/integration/smoke layers, safe fake model/tool fixtures, example manifest and validator for paths, imports, env vars and run commands. Capture existing baseline before refactors.

## Scope and expected improvements
- [ ] Add unit/integration/smoke layers, safe fake model/tool fixtures, example manifest and validator for paths, imports, env vars and run commands.
- [ ] Capture existing baseline before refactors.

## Deliverables
- [ ] Test layout/fixtures
- [ ] example manifest
- [ ] validator script
- [ ] test guide and coverage policy.

## Required test cases
1. [ ] Validator catches missing paths, duplicate IDs, invalid languages/env vars
2. [ ] offline mode blocks network
3. [ ] every credential-free sample imports
4. [ ] broken sample yields actionable error
5. [ ] integration tests skip explicitly without credentials.

## Acceptance criteria
- [ ] Every maintained example has automated validation
- [ ] no silent live model calls
- [ ] CI cost/time bounded.

## Regression and compatibility gates
- [ ] Record baseline behaviour before changing existing examples.
- [ ] Run the complete relevant suite, not just newly added tests.
- [ ] Default checks are deterministic, offline and credential-free.
- [ ] Test negative/failure paths and resource boundaries, not only happy paths.
- [ ] Verify imports, dependency metadata, run commands and docs against the supported SDK matrix.
- [ ] Report exact commands, pass/fail counts, skipped checks and known limitations.
- [ ] Do not merge without review and explicit approval.

## Out of scope
Never execute untrusted repository content outside an allowlisted manifest.

## Implementation notes
Keep changes reviewable. Update relevant example READMEs in the implementation PR. If an API or dependency cannot be verified from an official source, document the blocker and propose an explicit optional/archive path rather than inventing behaviour.
