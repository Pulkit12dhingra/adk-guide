# ADK-03 — Modernize core agent and tool examples

> Status: planning specification · Priority: P1  
> Dependencies: ADK-01; ADK-02 recommended

## Objective
Update single-agent, custom function tool, coordinator/sub-agent and streaming samples. Demonstrate typed tool contracts, validation, structured output, callbacks, error handling and configuration-driven model selection using verified APIs.

## Scope and expected improvements
- [ ] Update single-agent, custom function tool, coordinator/sub-agent and streaming samples.
- [ ] Demonstrate typed tool contracts, validation, structured output, callbacks, error handling and configuration-driven model selection using verified APIs.

## Deliverables
- [ ] Runnable core examples
- [ ] focused tests
- [ ] per-example setup/run/expected-output notes.

## Required test cases
1. [ ] Construction/import without credentials
2. [ ] tool valid/missing/invalid input
3. [ ] unexpected input and exception
4. [ ] structured-output schema and malformed output
5. [ ] streaming event order, partial output and cancellation
6. [ ] verify secrets never logged.

## Acceptance criteria
- [ ] All samples use current supported APIs or are clearly historical
- [ ] each is independently runnable/tested
- [ ] no hard-coded secrets.

## Regression and compatibility gates
- [ ] Record baseline behaviour before changing existing examples.
- [ ] Run the complete relevant suite, not just newly added tests.
- [ ] Default checks are deterministic, offline and credential-free.
- [ ] Test negative/failure paths and resource boundaries, not only happy paths.
- [ ] Verify imports, dependency metadata, run commands and docs against the supported SDK matrix.
- [ ] Report exact commands, pass/fail counts, skipped checks and known limitations.
- [ ] Do not merge without review and explicit approval.

## Out of scope
No advanced orchestration, persistence or deployment.

## Implementation notes
Keep changes reviewable. Update relevant example READMEs in the implementation PR. If an API or dependency cannot be verified from an official source, document the blocker and propose an explicit optional/archive path rather than inventing behaviour.
