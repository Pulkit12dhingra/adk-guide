# ADK-09 — Add agent evaluation and regression benchmark harness

> Status: planning specification · Priority: P2  
> Dependencies: ADK-08 and relevant feature examples

## Objective
Version datasets for tool choice, task completion, routing, retrieval and attribution. Define metrics for success, tool correctness, schema validity, recall, source coverage, latency and token/cost. Separate deterministic mock runs from opt-in model evaluations.

## Scope and expected improvements
- [ ] Version datasets for tool choice, task completion, routing, retrieval and attribution.
- [ ] Define metrics for success, tool correctness, schema validity, recall, source coverage, latency and token/cost.
- [ ] Separate deterministic mock runs from opt-in model evaluations.

## Deliverables
- [ ] Evaluation runner/datasets/metric definitions
- [ ] machine-readable results
- [ ] comparison command.

## Required test cases
1. [ ] Metric edge cases
2. [ ] dataset schema/duplicate IDs
3. [ ] deterministic mock output
4. [ ] threshold regression
5. [ ] missing metrics
6. [ ] live eval requires explicit budget/model opt-in
7. [ ] fabricated citations fail.

## Acceptance criteria
- [ ] Metric definitions and limitations documented
- [ ] mock eval offline
- [ ] model variance not treated as deterministic unit test.

## Regression and compatibility gates
- [ ] Record baseline behaviour before changing existing examples.
- [ ] Run the complete relevant suite, not just newly added tests.
- [ ] Default checks are deterministic, offline and credential-free.
- [ ] Test negative/failure paths and resource boundaries, not only happy paths.
- [ ] Verify imports, dependency metadata, run commands and docs against the supported SDK matrix.
- [ ] Report exact commands, pass/fail counts, skipped checks and known limitations.
- [ ] Do not merge without review and explicit approval.

## Out of scope
No unsupported model leaderboard or incomparable benchmark claims.

## Implementation notes
Keep changes reviewable. Update relevant example READMEs in the implementation PR. If an API or dependency cannot be verified from an official source, document the blocker and propose an explicit optional/archive path rather than inventing behaviour.
