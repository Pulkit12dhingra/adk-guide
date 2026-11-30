# Reference project architecture

## Components and trust boundaries

Trusted host identity and request -> input validation and bounded query planner
-> research orchestrator -> SecureToolExecutor -> SQLite FTS5 retriever
-> tenant-scoped source corpus -> evidence ledger -> metadata-only observability.

The optional ADK synthesis agent receives the evidence ledger and must cite
returned source IDs. The runner rejects cited IDs not present in evidence
retrieved during that turn; this remains a provenance check, not entailment. The optional report exporter is separate from the model
and writes only after one-time host approval.

The ADK model is not trusted with tenant selection, identity, write access or
approval. Retrieved text is untrusted evidence. Export is a separate host-side
operation and cannot be invoked by the model.

## Request lifecycle

1. Validate question length and trusted host context.
2. Produce a bounded deterministic query plan.
3. For each query, enforce role, schema, tenant filter and tool-call budget.
4. Deduplicate chunks and preserve source/document/chunk identifiers.
5. Escape source text and cap total evidence size.
6. Return either evidence_found or insufficient_evidence with limitations.
7. Record metadata-only success/failure telemetry.
8. If requested, export the report only after explicit one-time host approval.

## Failure handling

| Failure | Expected behavior |
|---|---|
| Empty or malformed question | Reject before retrieval |
| Empty corpus / no lexical match | Return insufficient evidence, no fabricated citation |
| Malformed source text / forged delimiters | Escape as untrusted evidence |
| Other-tenant match | Never return; tenant filter is mandatory |
| Tool schema / role / size violation | Deny and audit |
| Tool timeout / elapsed budget | Fail closed with a typed timeout; local SQLite operations are checked between calls |
| Host cancellation | Propagate cancellation; do not return a partial success |
| Export approval denied or absent | Do not write a report |
| Unknown source ID in a synthesis response | Reject citation membership check |

## Operational boundaries

The offline path uses only local SQLite and synthetic fixtures. It is a
single-process reference implementation, not a multi-tenant hosted service.
The optional ADK agent requires model credentials and may produce incorrect
synthesis despite valid source identifiers. Always review claim-to-source
entailment separately.
