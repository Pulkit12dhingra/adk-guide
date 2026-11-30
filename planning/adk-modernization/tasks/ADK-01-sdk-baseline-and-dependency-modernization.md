# ADK-01 — Define supported ADK SDK baseline and modernize dependencies

> Status: planning specification · Priority: P0  
> Dependencies: No dependencies; foundational

## Objective
Verify official release status, API support, deprecations and runtime compatibility for all Python/Go/TS/Java examples. Set bounded dependency policy, optional extras, Python matrix and regenerate lockfile. Audit google-adk, google-generativeai, Vertex AI, A2A, LiteLLM and private Interactions transport. Classify every example as current, migrated, historical, optional or blocked.

## Scope and expected improvements
- [ ] Verify official release status, API support, deprecations and runtime compatibility for all Python/Go/TS/Java examples.
- [ ] Set bounded dependency policy, optional extras, Python matrix and regenerate lockfile.
- [ ] Audit google-adk, google-generativeai, Vertex AI, A2A, LiteLLM and private Interactions transport.
- [ ] Classify every example as current, migrated, historical, optional or blocked.

## Deliverables
- [ ] Compatibility decision record with dated official references
- [ ] updated pyproject/uv.lock
- [ ] example-to-API migration inventory
- [ ] language/runtime matrix.

## Required test cases
1. [ ] Clean install and locked sync on supported Python versions
2. [ ] uv lock --check
3. [ ] import smoke tests without network
4. [ ] dependency declaration audit
5. [ ] tests confirm private integrations do not block base install
6. [ ] deprecated API scan.

## Acceptance criteria
- [ ] Do not claim SDK stability without official evidence and reproducible checks
- [ ] default install needs no private package, cloud account or paid service
- [ ] every sample has a disposition.

## Regression and compatibility gates
- [ ] Record baseline behaviour before changing existing examples.
- [ ] Run the complete relevant suite, not just newly added tests.
- [ ] Default checks are deterministic, offline and credential-free.
- [ ] Test negative/failure paths and resource boundaries, not only happy paths.
- [ ] Verify imports, dependency metadata, run commands and docs against the supported SDK matrix.
- [ ] Report exact commands, pass/fail counts, skipped checks and known limitations.
- [ ] Do not merge without review and explicit approval.

## Out of scope
No mass rewrite or new features. Research and dependency foundation only.

## Implementation notes
Keep changes reviewable. Update relevant example READMEs in the implementation PR. If an API or dependency cannot be verified from an official source, document the blocker and propose an explicit optional/archive path rather than inventing behaviour.
