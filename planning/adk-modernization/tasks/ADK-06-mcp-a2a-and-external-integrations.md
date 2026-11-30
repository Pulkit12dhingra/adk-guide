# ADK-06 — Modernize MCP, A2A, Interactions API and external tool integrations

> Status: planning specification · Priority: P1  
> Dependencies: ADK-01 and ADK-03; coordinate with ADK-10

## Objective
Verify MCP/A2A clients, servers, transports and SDK versions. Revalidate Interactions API and private transport; make unavailable dependencies optional or archive. Add REST tool example with auth, schema validation, timeout, retry, rate limit and least privilege.

## Scope and expected improvements
- [ ] Verify MCP/A2A clients, servers, transports and SDK versions.
- [ ] Revalidate Interactions API and private transport; make unavailable dependencies optional or archive.
- [ ] Add REST tool example with auth, schema validation, timeout, retry, rate limit and least privilege.

## Deliverables
- [ ] Updated protocol samples
- [ ] REST tool and test doubles
- [ ] Interactions API compatibility decision.

## Required test cases
1. [ ] MCP unavailable/missing tool/malformed result/disconnect
2. [ ] A2A invalid card/timeout/remote error
3. [ ] REST 2xx/4xx/5xx/429/timeout/bad JSON
4. [ ] secrets absent from logs
5. [ ] offline default tests.

## Acceptance criteria
- [ ] External tools allowlisted
- [ ] bounded timeouts/retries
- [ ] private deps do not block install
- [ ] protocol roles accurately described.

## Regression and compatibility gates
- [ ] Record baseline behaviour before changing existing examples.
- [ ] Run the complete relevant suite, not just newly added tests.
- [ ] Default checks are deterministic, offline and credential-free.
- [ ] Test negative/failure paths and resource boundaries, not only happy paths.
- [ ] Verify imports, dependency metadata, run commands and docs against the supported SDK matrix.
- [ ] Report exact commands, pass/fail counts, skipped checks and known limitations.
- [ ] Do not merge without review and explicit approval.

## Out of scope
No arbitrary shell/filesystem tools or always-on remote service.

## Implementation notes
Keep changes reviewable. Update relevant example READMEs in the implementation PR. If an API or dependency cannot be verified from an official source, document the blocker and propose an explicit optional/archive path rather than inventing behaviour.
