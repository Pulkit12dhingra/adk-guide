# Google ADK Guide — Modernization Programme

This index tracks the planned improvements to `Pulkit12dhingra/adk-guide`. Each task has an independent planning PR and a detailed checklist. These are planning PRs only; they do not implement the feature work.

## Scope boundaries

- In scope: `adk-guide/` examples and repository-level tooling/documentation required to maintain them.
- Out of scope: the separate `query_automation/` project. Changes there need their own audit and plan.
- No paid VM or always-on cloud infrastructure is required. Cloud examples must be optional and cost-bounded.
- No implementation PR is to be merged without review and explicit approval.

## Programme principles

1. Verify official SDK releases, API status, deprecations and supported runtimes before changing code.
2. Preserve historical tutorial context while making current recommended paths unambiguous.
3. Keep examples independently understandable and runnable.
4. Default tests must be deterministic, offline and credential-free.
5. Live model evaluation, external integrations and deployment tests must be opt-in and bounded.
6. Every implementation PR updates tests and relevant example documentation.
7. Report exact commands, results, skipped checks and known limitations.

## Planning PR register

| ID | Task | Priority | Planning PR |
|---|---|---:|---|
| ADK-01 | SDK baseline and dependency modernization | P0 | [PR #1](https://github.com/Pulkit12dhingra/adk-guide/pull/1) |
| ADK-02 | Developer tooling and CI | P0 | [PR #2](https://github.com/Pulkit12dhingra/adk-guide/pull/2) |
| ADK-03 | Agent fundamentals and tool contracts | P1 | [PR #3](https://github.com/Pulkit12dhingra/adk-guide/pull/3) |
| ADK-04 | Orchestration, graph workflows and HITL | P1 | [PR #4](https://github.com/Pulkit12dhingra/adk-guide/pull/4) |
| ADK-05 | Sessions, state and memory | P1 | [PR #5](https://github.com/Pulkit12dhingra/adk-guide/pull/5) |
| ADK-06 | MCP, A2A and external integrations | P1 | [PR #6](https://github.com/Pulkit12dhingra/adk-guide/pull/6) |
| ADK-07 | Grounded RAG reference pattern | P2 | [PR #7](https://github.com/Pulkit12dhingra/adk-guide/pull/7) |
| ADK-08 | Automated tests and example validation | P0 | [PR #8](https://github.com/Pulkit12dhingra/adk-guide/pull/8) |
| ADK-09 | Evaluation and regression benchmarks | P2 | [PR #9](https://github.com/Pulkit12dhingra/adk-guide/pull/9) |
| ADK-10 | Security guardrails and red-team tests | P1 | [PR #10](https://github.com/Pulkit12dhingra/adk-guide/pull/10) |
| ADK-11 | Observability, tracing and cost reporting | P2 | [PR #11](https://github.com/Pulkit12dhingra/adk-guide/pull/11) |
| ADK-12 | Resilience and long-running workflows | P2 | [PR #12](https://github.com/Pulkit12dhingra/adk-guide/pull/12) |
| ADK-13 | Containerization and optional deployment | P3 | [PR #13](https://github.com/Pulkit12dhingra/adk-guide/pull/13) |
| ADK-14 | End-to-end reference project | P3 | [PR #14](https://github.com/Pulkit12dhingra/adk-guide/pull/14) |
| ADK-15 | Go, TypeScript and Java compatibility | P2 | [PR #15](https://github.com/Pulkit12dhingra/adk-guide/pull/15) |
| ADK-16 | Documentation, navigation and migration guide | P1 | [PR #16](https://github.com/Pulkit12dhingra/adk-guide/pull/16) |

Each PR description contains its own summary, expected improvement, dependencies, deliverables, acceptance criteria and required test cases. The detailed task specification is committed under `planning/adk-modernization/tasks/` on the corresponding PR branch.

## Recommended execution order

**Foundation:** ADK-01, ADK-02, ADK-08.  
**Core examples:** ADK-03, ADK-04, ADK-05, ADK-06.  
**Quality and trust:** ADK-07, ADK-09, ADK-10, ADK-11.  
**Operational patterns:** ADK-12, ADK-13.  
**Composition and language breadth:** ADK-14, ADK-15.  
**Final navigation pass:** ADK-16.

ADK-02 and the scaffolding portion of ADK-08 can begin alongside the SDK audit. SDK-dependent implementation must wait for ADK-01 decisions. ADK-03 through ADK-06 can be developed on separate branches after the baseline is agreed. ADK-09, ADK-10 and ADK-11 can progress in parallel once the relevant interfaces and fixtures exist.

## Programme-level definition of done

- Every maintained example is catalogued with a supported run and test path.
- Default CI is deterministic, offline and credential-free.
- SDK versions and API claims are supported by official documentation and reproducible builds.
- Tests cover happy paths, invalid inputs, failure paths, isolation and relevant security boundaries.
- Documentation distinguishes current, optional and historical/archived examples.
- Paid infrastructure is not a prerequisite for development or required CI.
- The full regression suite is run after each meaningful increment and results are recorded in its implementation PR.
