# ADK-16 — Consolidate repository docs, navigation and migration guidance

> Planning specification · Priority: P1  
> Dependencies: ADK-01; final consistency pass after other work

## Objective and scope
Create root README and docs index for setup, configuration, architecture, testing, troubleshooting, security and deployment. Distinguish historical blog chronology from current status; catalogue language, prerequisites, run/test commands; document migration/deprecation policy.

## Deliverables
Root README; docs index; example catalogue; migration and contribution guide.

## Required test cases
1. [ ] Internal links/path checks
2. [ ] catalogue entries map to real examples/commands
3. [ ] clean offline quick-start
4. [ ] docs commands match CI
5. [ ] version claims match compatibility matrix
6. [ ] Markdown/link validation.

## Acceptance criteria
- [ ] New user can locate/run offline sample
- [ ] historical attribution preserved
- [ ] feature PRs update docs as they land.

## Regression gates
- [ ] Capture baseline behaviour before refactoring.
- [ ] Run the complete relevant suite and report exact commands/results.
- [ ] Keep default checks deterministic, offline and credential-free.
- [ ] Cover negative paths, time/resource limits and security boundaries.
- [ ] Verify SDK APIs and dependencies against the compatibility matrix.
- [ ] Update relevant docs and example run commands in the implementation PR.
- [ ] Do not merge without review and explicit approval.

## Out of scope
No blog-site changes or unrelated docs overhaul.

Implementation must remain independently reviewable. If an API cannot be verified, document the limitation rather than inventing behaviour.
