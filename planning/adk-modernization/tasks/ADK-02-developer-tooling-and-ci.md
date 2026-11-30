# ADK-02 — Add repository-wide quality tooling and CI safeguards

> Status: planning specification · Priority: P0  
> Dependencies: ADK-01 for final runtime matrix; baseline can start now

## Objective
Add formatting/lint/type checks appropriate to codebase, GitHub Actions, secret hygiene, .env.example and local developer commands. Keep CI credential-free and avoid modifying the separate query_automation project.

## Scope and expected improvements
- [ ] Add formatting/lint/type checks appropriate to codebase, GitHub Actions, secret hygiene, .env.example and local developer commands.
- [ ] Keep CI credential-free and avoid modifying the separate query_automation project.

## Deliverables
- [ ] CI workflows
- [ ] dev dependency configuration
- [ ] local quality command guide
- [ ] secret/generated-file hygiene.

## Required test cases
1. [ ] Clean GitHub runner passes without API keys
2. [ ] lint/format/type checks
3. [ ] intentionally failing test fails CI
4. [ ] fake secret fixture detected without printing value
5. [ ] pre-commit works on macOS/Linux without absolute paths
6. [ ] no external model calls.

## Acceptance criteria
- [ ] Local checks match CI
- [ ] optional integration tests are gated
- [ ] deterministic, free and network-light required checks
- [ ] query_automation unchanged.

## Regression and compatibility gates
- [ ] Record baseline behaviour before changing existing examples.
- [ ] Run the complete relevant suite, not just newly added tests.
- [ ] Default checks are deterministic, offline and credential-free.
- [ ] Test negative/failure paths and resource boundaries, not only happy paths.
- [ ] Verify imports, dependency metadata, run commands and docs against the supported SDK matrix.
- [ ] Report exact commands, pass/fail counts, skipped checks and known limitations.
- [ ] Do not merge without review and explicit approval.

## Out of scope
No broad refactor, paid runner or cloud deployment.

## Implementation notes
Keep changes reviewable. Update relevant example READMEs in the implementation PR. If an API or dependency cannot be verified from an official source, document the blocker and propose an explicit optional/archive path rather than inventing behaviour.
