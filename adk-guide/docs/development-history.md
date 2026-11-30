# Development history

This page records the repository's development milestones using the dates present in its Git history. It distinguishes the original learning material from the later modernization work; the milestones are not intended to imply that repository changes were made on upstream SDK release dates.

## 6 November 2025: Repository tooling foundation

- Introduced pre-commit hooks, Ruff linting and pytest.
- Established the initial quality-tooling baseline.

## 28 March 2026: Original ADK learning material

- Added the original ADK guide blog examples covering blogs 01–06.
- Added `uv` project setup, `pyproject.toml` and the dependency lockfile.
- Preserved the tutorial chronology as the historical foundation for the maintained examples.

## 30 November 2026: Repository modernization

The modernization work was committed on this date and delivered through a sequence of focused implementation and documentation changes:

### SDK baseline and engineering safeguards

- Defined the supported SDK and runtime baselines and modernized dependency groups.
- Added repository-wide quality workflows and deterministic example validation.

### Agent patterns and integrations

- Modernized core agent and tool examples.
- Added workflow graph patterns, scoped session state and persistent-memory examples.
- Updated Interactions API examples and added MCP and A2A integration patterns.
- Added a grounded local RAG reference implementation.

### Evaluation, security and operations

- Added deterministic evaluation and regression checks.
- Added security guardrails and red-team tests.
- Added resilient long-running workflow patterns.
- Added tracing, cost/latency observability and a hardened container deployment reference.
- Added an end-to-end research evidence assistant.

### Language coverage and documentation

- Modernized the Go, TypeScript and Java examples.
- Consolidated documentation, navigation and migration guidance.
- Completed the host-side human approval and invocation-resume example.
- Added automated dependency updates, a vulnerability reporting policy, a PR review template and licensing guidance.
- Configured all CI workflows to run on version-tag pushes in preparation for a future source release.

## Interpreting these dates

- The dates above are taken from the repository's recorded commits, not inferred from upstream product announcements.
- The November 2026 modernization sequence remains dated 30 November 2026 in Git. Its logical sections describe scope and order, not separate historical dates.
- Pull-request merge records and commit provenance are retained. No historical timestamps have been fabricated or backdated by this document.
- This page is a summary, not a substitute for the commit log, pull-request discussions or the [SDK compatibility matrix](compatibility-matrix.md).
