# ADK-07 — Add a grounded RAG reference pattern

> Status: planning specification · Priority: P2  
> Dependencies: ADK-03 and ADK-06; ADK-09 recommended

## Objective
Build local/free ingestion and retrieval interfaces; demonstrate chunking, metadata, filters, ranking, source ID preservation, freshness/deletion, context assembly and limitations of citations.

## Scope and expected improvements
- [ ] Build local/free ingestion and retrieval interfaces; demonstrate chunking, metadata, filters, ranking, source ID preservation, freshness/deletion, context assembly and limitations of citations.

## Deliverables
- [ ] End-to-end RAG sample with fixture documents
- [ ] retriever abstraction
- [ ] trade-off notes.

## Required test cases
1. [ ] Deterministic/idempotent ingestion
2. [ ] tenant filters
3. [ ] deleted docs absent
4. [ ] empty/low-confidence retrieval qualification
5. [ ] fabricated citation IDs rejected
6. [ ] indirect prompt injection cannot expand tools
7. [ ] retrieval recall/source attribution fixtures.

## Acceptance criteria
- [ ] Local no-paid-store path
- [ ] traceable sources
- [ ] explicitly state citation checks do not prove entailment or factuality.

## Regression and compatibility gates
- [ ] Record baseline behaviour before changing existing examples.
- [ ] Run the complete relevant suite, not just newly added tests.
- [ ] Default checks are deterministic, offline and credential-free.
- [ ] Test negative/failure paths and resource boundaries, not only happy paths.
- [ ] Verify imports, dependency metadata, run commands and docs against the supported SDK matrix.
- [ ] Report exact commands, pass/fail counts, skipped checks and known limitations.
- [ ] Do not merge without review and explicit approval.

## Out of scope
No claim RAG guarantees truth; no hosted vector DB requirement.

## Implementation notes
Keep changes reviewable. Update relevant example READMEs in the implementation PR. If an API or dependency cannot be verified from an official source, document the blocker and propose an explicit optional/archive path rather than inventing behaviour.
