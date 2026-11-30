# ADK-10 — Add security boundaries, guardrails and prompt-injection tests

> Status: planning specification · Priority: P1  
> Dependencies: ADK-03, ADK-06, ADK-08; coordinate ADK-04

## Objective
Threat model direct/indirect injection, tool abuse, exfiltration, secrets, DoS and cross-session leakage. Add tool allowlists, argument validation, approval gates, untrusted-content boundaries, redaction, audit events and resource limits.

## Scope and expected improvements
- [ ] Threat model direct/indirect injection, tool abuse, exfiltration, secrets, DoS and cross-session leakage.
- [ ] Add tool allowlists, argument validation, approval gates, untrusted-content boundaries, redaction, audit events and resource limits.

## Deliverables
- [ ] Threat model
- [ ] guardrail patterns
- [ ] red-team corpus and known-limitations report.

## Required test cases
1. [ ] Direct/indirect injection cannot expand tool permissions
2. [ ] invalid tool args rejected pre-execution
3. [ ] approval required before side effect
4. [ ] cross-tenant seeded secret inaccessible
5. [ ] input/tool/loop limits
6. [ ] secrets redacted in logs.

## Acceptance criteria
- [ ] Controls enforced outside prompt where possible
- [ ] residual risk documented
- [ ] no secrets in fixtures/logs.

## Regression and compatibility gates
- [ ] Record baseline behaviour before changing existing examples.
- [ ] Run the complete relevant suite, not just newly added tests.
- [ ] Default checks are deterministic, offline and credential-free.
- [ ] Test negative/failure paths and resource boundaries, not only happy paths.
- [ ] Verify imports, dependency metadata, run commands and docs against the supported SDK matrix.
- [ ] Report exact commands, pass/fail counts, skipped checks and known limitations.
- [ ] Do not merge without review and explicit approval.

## Out of scope
No claim of perfect prompt-injection immunity or third-party offensive testing.

## Implementation notes
Keep changes reviewable. Update relevant example READMEs in the implementation PR. If an API or dependency cannot be verified from an official source, document the blocker and propose an explicit optional/archive path rather than inventing behaviour.
