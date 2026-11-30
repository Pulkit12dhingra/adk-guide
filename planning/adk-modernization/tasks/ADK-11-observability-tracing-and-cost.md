# ADK-11 — Add tracing, structured observability and cost/latency reporting

> Planning specification · Priority: P2  
> Dependencies: ADK-03 and ADK-08; verify hooks in ADK-01

## Objective and scope
Use supported callbacks/tracing/OpenTelemetry; correlate agent/tool spans; capture latency, status, retries, token usage and estimated cost; provide an optional local exporter and privacy/retention guidance.

## Deliverables
Tracing sample; structured log schema; local exporter or CLI summary; privacy notes.

## Required test cases
1. [ ] Parent-child trace correlation
2. [ ] failed/cancelled spans
3. [ ] seeded secret/PII redaction
4. [ ] missing usage means unknown cost
5. [ ] disabled telemetry does not change results
6. [ ] exporter outage handled safely.

## Acceptance criteria
- [ ] Telemetry optional
- [ ] no sensitive prompt or credentials by default
- [ ] estimates distinguished from measured values.

## Regression gates
- [ ] Capture baseline behaviour before refactoring.
- [ ] Run the complete relevant suite and report exact commands/results.
- [ ] Keep default checks deterministic, offline and credential-free.
- [ ] Cover negative paths, time/resource limits and privacy boundaries.
- [ ] Verify SDK APIs and dependencies against the compatibility matrix.
- [ ] Update the relevant example documentation in the implementation PR.
- [ ] Do not merge without review and explicit approval.

## Out of scope
No mandatory paid vendor or hosted dashboard.

Implementation must remain independently reviewable. If an API cannot be verified, document the limitation rather than inventing behaviour.
