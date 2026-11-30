# ADK-14 — Build a complete end-to-end reference agent project

> Planning specification · Priority: P3  
> Dependencies: ADK-03 through ADK-12; select project after foundations

## Objective and scope
Choose one flagship research/evidence assistant; compose planning, retrieval/tools, orchestration, sessions, evaluation, security, observability and bounded execution. Provide local/free path, trust boundaries and non-goals.

## Deliverables
One runnable project; offline fixtures; architecture/data-flow diagrams; runbook and extension guide.

## Required test cases
1. [ ] Offline happy path
2. [ ] empty/malformed sources
3. [ ] tool timeout/model failure
4. [ ] approval rejection
5. [ ] injection/secret leakage
6. [ ] evidence evaluation
7. [ ] cancellation/resource limits
8. [ ] fresh-clone setup.

## Acceptance criteria
- [ ] One coherent tested project
- [ ] no paid infrastructure
- [ ] demo outputs not presented as guaranteed model outcomes.

## Regression gates
- [ ] Capture baseline behaviour before refactoring.
- [ ] Run the complete relevant suite and report exact commands/results.
- [ ] Keep default checks deterministic, offline and credential-free.
- [ ] Cover negative paths, time/resource limits and security boundaries.
- [ ] Verify SDK APIs and dependencies against the compatibility matrix.
- [ ] Update relevant docs and example run commands in the implementation PR.
- [ ] Do not merge without review and explicit approval.

## Out of scope
Do not create several overlapping apps or a generic framework.

Implementation must remain independently reviewable. If an API cannot be verified, document the limitation rather than inventing behaviour.
