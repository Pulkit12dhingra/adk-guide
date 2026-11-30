# ADK-13 — Add reproducible container and optional deployment examples

> Planning specification · Priority: P3  
> Dependencies: ADK-01, ADK-02, ADK-10; ADK-11/12 recommended

## Objective and scope
Add minimal non-root container, health/readiness, secret injection, resource limits, graceful shutdown and optional currently supported deployment sample with budget/teardown instructions.

## Deliverables
Dockerfile; local run instructions; container smoke tests; optional deployment guide.

## Required test cases
1. [ ] Clean build
2. [ ] non-root runtime
3. [ ] secret/image scan
4. [ ] health/readiness transitions
5. [ ] read-only filesystem or documented writable paths
6. [ ] missing secret safe
7. [ ] deployment tests opt-in
8. [ ] teardown verified.

## Acceptance criteria
- [ ] Local path free
- [ ] cloud path optional/user-triggered and cost bounded
- [ ] no secrets baked into layers.

## Regression gates
- [ ] Capture baseline behaviour before refactoring.
- [ ] Run the complete relevant suite and report exact commands/results.
- [ ] Keep default checks deterministic, offline and credential-free.
- [ ] Cover negative paths, time/resource limits and privacy boundaries.
- [ ] Verify SDK APIs and dependencies against the compatibility matrix.
- [ ] Update the relevant example documentation in the implementation PR.
- [ ] Do not merge without review and explicit approval.

## Out of scope
No paid VM, always-on service or mandatory cloud infrastructure.

Implementation must remain independently reviewable. If an API cannot be verified, document the limitation rather than inventing behaviour.
