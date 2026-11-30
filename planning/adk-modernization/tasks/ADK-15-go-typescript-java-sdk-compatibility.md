# ADK-15 — Audit and align Go, TypeScript and Java ADK examples

> Planning specification · Priority: P2  
> Dependencies: ADK-01; language CI may be separate

## Objective and scope
Verify official SDK/runtime support; update dependency manifests/lockfiles; compile examples; document MCP/A2A/streaming support and language gaps; archive unsupported samples explicitly.

## Deliverables
Dated compatibility matrix; working build/test commands; updated dependencies and guides.

## Required test cases
1. [ ] Go test/vet
2. [ ] TypeScript clean install/typecheck/build
3. [ ] Maven clean compile/test
4. [ ] supported runtime matrix
5. [ ] builds need no model credentials
6. [ ] documented feature gaps checked.

## Acceptance criteria
- [ ] Every advertised sample builds or is clearly archived
- [ ] versions are source-backed
- [ ] no forced parity.

## Regression gates
- [ ] Capture baseline behaviour before refactoring.
- [ ] Run the complete relevant suite and report exact commands/results.
- [ ] Keep default checks deterministic, offline and credential-free.
- [ ] Cover negative paths, time/resource limits and security boundaries.
- [ ] Verify SDK APIs and dependencies against the compatibility matrix.
- [ ] Update relevant docs and example run commands in the implementation PR.
- [ ] Do not merge without review and explicit approval.

## Out of scope
No shared abstraction rewrite or speculative API substitutions.

Implementation must remain independently reviewable. If an API cannot be verified, document the limitation rather than inventing behaviour.
