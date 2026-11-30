"""Deterministic research pipeline composing the guide's existing foundations."""

from __future__ import annotations

import json
import math
import re
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

from examples.observability.plugin import EventSink, MemoryEventSink
from examples.rag.local_rag import SQLiteFTSRetriever
from examples.security.guardrails import (
    ApprovalManager,
    AuditLog,
    GuardrailConfig,
    SecureToolExecutor,
    SecurityContext,
    ToolSpec,
    validate_user_input,
    wrap_untrusted_content,
)

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")
_REPORT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_QUERY_STOPWORDS = {
    "a",
    "an",
    "the",
    "is",
    "are",
    "was",
    "were",
    "what",
    "which",
    "who",
    "when",
    "where",
    "why",
    "how",
    "do",
    "does",
    "did",
    "before",
    "after",
    "for",
    "to",
    "of",
    "in",
    "on",
    "and",
    "or",
    "with",
    "by",
    "be",
    "can",
    "could",
    "would",
    "should",
    "from",
    "this",
    "that",
    "it",
    "we",
    "you",
}


@dataclass(frozen=True, slots=True)
class ResearchRequest:
    """A research question plus trusted identity supplied by the host."""

    question: str
    tenant_id: str
    actor_id: str
    role: str
    session_id: str
    turn_id: str
    department: str | None = None


@dataclass(frozen=True, slots=True)
class ResearchConfig:
    """Hard limits for one research turn."""

    max_question_chars: int = 4_000
    max_queries: int = 3
    max_sources: int = 6
    max_evidence_chars: int = 6_000
    max_elapsed_seconds: float = 8.0
    max_query_chars: int = 300

    def __post_init__(self) -> None:
        for name in (
            "max_question_chars",
            "max_queries",
            "max_sources",
            "max_evidence_chars",
            "max_query_chars",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        if self.max_queries > 4:
            raise ValueError("max_queries cannot exceed 4")
        if not 1 <= self.max_sources <= 20:
            raise ValueError("max_sources must be between 1 and 20")
        if not 1 <= self.max_evidence_chars <= 20_000:
            raise ValueError("max_evidence_chars must be between 1 and 20000")
        if not 1 <= self.max_query_chars <= 512:
            raise ValueError("max_query_chars must be between 1 and 512")
        if (
            isinstance(self.max_elapsed_seconds, bool)
            or not isinstance(self.max_elapsed_seconds, (int, float))
            or not math.isfinite(self.max_elapsed_seconds)
            or self.max_elapsed_seconds <= 0
        ):
            raise ValueError("max_elapsed_seconds must be finite and positive")


@dataclass(frozen=True, slots=True)
class EvidenceItem:
    """One retrieved evidence passage with provenance preserved."""

    source_id: str
    chunk_id: str
    title: str
    source_uri: str
    excerpt: str
    score: float
    metadata: dict[str, str]


@dataclass(frozen=True, slots=True)
class ResearchReport:
    """Machine-readable evidence report; not a model-generated conclusion."""

    status: str
    question: str
    planned_queries: tuple[str, ...]
    evidence: tuple[EvidenceItem, ...]
    limitations: tuple[str, ...]
    elapsed_ms: float

    @property
    def source_ids(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(item.source_id for item in self.evidence))

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "question": self.question,
            "planned_queries": list(self.planned_queries),
            "evidence": [asdict(item) for item in self.evidence],
            "source_ids": list(self.source_ids),
            "limitations": list(self.limitations),
            "elapsed_ms": round(self.elapsed_ms, 3),
            "answer_policy": (
                "Evidence ledger only. Source membership is not proof of entailment; "
                "a reviewer or explicitly enabled synthesis agent must assess each claim."
            ),
        }


def plan_research_queries(question: str, *, max_queries: int = 3) -> list[str]:
    """Create deterministic query variants without using an LLM."""
    if (
        isinstance(max_queries, bool)
        or not isinstance(max_queries, int)
        or not 1 <= max_queries <= 4
    ):
        raise ValueError("max_queries must be between 1 and 4")
    if not isinstance(question, str):
        raise TypeError("question must be text")
    normalized = " ".join(question.split())
    if not normalized:
        return []

    def lexical_terms(value: str) -> str:
        tokens = [
            token
            for token in dict.fromkeys(_TOKEN_RE.findall(value.casefold()))
            if token not in _QUERY_STOPWORDS
        ]
        return " ".join(tokens)[:300]

    queries = [lexical_terms(normalized)]
    # Expand only when the user explicitly supplies multiple clauses. Adding
    # generic token fragments can broaden FTS OR queries and reduce precision.
    clauses = re.split(r"\s+(?:and|also)\s+|;", normalized, flags=re.IGNORECASE)
    for clause in clauses:
        cleaned = lexical_terms(clause)
        if cleaned and cleaned != queries[0]:
            queries.append(cleaned)
    return list(dict.fromkeys(query for query in queries if query))[:max_queries]


def validate_citation_source_ids(
    citation_ids: list[str], report: ResearchReport
) -> tuple[str, ...]:
    """Check citation provenance membership; this does not prove entailment."""
    if not isinstance(citation_ids, list) or len(citation_ids) > 20:
        raise ValueError("citation_ids must be a list containing at most 20 entries")
    if not all(isinstance(item, str) and item for item in citation_ids):
        raise ValueError("citation identifiers must be non-empty strings")
    allowed = set(report.source_ids)
    unknown = [item for item in citation_ids if item not in allowed]
    if unknown:
        raise ValueError(f"unknown citation source IDs: {', '.join(unknown[:3])}")
    return tuple(citation_ids)


def validate_answer_citations(answer: str, reports: list[ResearchReport]) -> tuple[str, ...]:
    """Reject source IDs absent from the evidence returned during this answer."""
    if not isinstance(answer, str):
        raise TypeError("answer must be text")
    cited = re.findall(r"\[source_id:\s*([^\]]+)\]", answer)
    allowed = {source_id for report in reports for source_id in report.source_ids}
    unknown = [source_id.strip() for source_id in cited if source_id.strip() not in allowed]
    if unknown:
        raise ValueError(f"answer contains unknown citation source IDs: {', '.join(unknown[:3])}")
    return tuple(dict.fromkeys(source_id.strip() for source_id in cited))


class ResearchCancelled(RuntimeError):
    """The host cancelled a research turn."""


class ResearchDeadlineExceeded(TimeoutError):
    """A research turn exceeded its host-configured time budget."""


class ResearchAssistant:
    """Tenant-scoped, bounded evidence retrieval with host-enforced tool policy."""

    def __init__(
        self,
        store: SQLiteFTSRetriever,
        *,
        config: ResearchConfig | None = None,
        audit_log: AuditLog | None = None,
        event_sink: EventSink | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.store = store
        self.config = config or ResearchConfig()
        self.audit_log = audit_log or AuditLog()
        self.event_sink = event_sink or MemoryEventSink()
        self._clock = clock
        self._telemetry_failures = 0

    @property
    def telemetry_failures(self) -> int:
        return self._telemetry_failures

    def _emit(self, event: dict[str, Any]) -> None:
        try:
            self.event_sink.write(event)
        except Exception:
            # Telemetry must not change the result of the research operation.
            self._telemetry_failures += 1

    def run(
        self,
        request: ResearchRequest,
        *,
        cancel_event: threading.Event | None = None,
    ) -> ResearchReport:
        """Run a deterministic evidence search; cancellation is cooperative."""
        started = self._clock()
        question = validate_user_input(request.question, max_chars=self.config.max_question_chars)
        if not isinstance(request.tenant_id, str) or not request.tenant_id.strip():
            raise ValueError("tenant_id must be supplied by the trusted host")
        context = SecurityContext(
            actor_id=request.actor_id,
            tenant_id=request.tenant_id,
            role=request.role,
            session_id=request.session_id,
            turn_id=request.turn_id,
        )
        queries = plan_research_queries(question, max_queries=self.config.max_queries)
        if not queries:
            raise ValueError("question did not produce a usable search query")

        def validate_query(arguments: dict[str, Any]) -> None:
            query = arguments["query"]
            if not isinstance(query, str) or not query.strip():
                raise ValueError("query must be non-empty text")
            if len(query) > self.config.max_query_chars:
                raise ValueError("query exceeds configured limit")

        def retrieve(arguments: dict[str, Any], trusted: SecurityContext) -> list[dict[str, Any]]:
            filters = {"department": request.department} if request.department else None
            chunks = self.store.search(
                arguments["query"],
                tenant_id=trusted.tenant_id,
                limit=self.config.max_sources,
                metadata_filters=filters,
            )
            return [
                {
                    "source_id": chunk.source_id,
                    "chunk_id": chunk.chunk_id,
                    "title": chunk.title,
                    "source_uri": chunk.source_uri,
                    "excerpt": chunk.text,
                    "score": chunk.score,
                    "metadata": chunk.metadata,
                }
                for chunk in chunks
            ]

        executor = SecureToolExecutor(
            [
                ToolSpec(
                    name="retrieve_evidence",
                    handler=retrieve,
                    allowed_roles=frozenset({"researcher", "reviewer"}),
                    required_args=frozenset({"query"}),
                    allowed_args=frozenset({"query"}),
                    argument_types={"query": str},
                    argument_validator=validate_query,
                )
            ],
            config=GuardrailConfig(
                max_input_chars=self.config.max_question_chars,
                max_untrusted_content_chars=self.config.max_evidence_chars,
                max_tool_argument_bytes=1_024,
                max_tool_output_bytes=max(16_000, self.config.max_sources * 4_096),
                max_tool_calls_per_turn=self.config.max_queries,
                max_loop_iterations=self.config.max_queries,
            ),
            audit_log=self.audit_log,
        )

        found: dict[str, EvidenceItem] = {}
        used_chars = 0
        limitations: list[str] = []
        try:
            for query in queries:
                if cancel_event is not None and cancel_event.is_set():
                    raise ResearchCancelled("research was cancelled by the host")
                if self._clock() - started >= self.config.max_elapsed_seconds:
                    raise ResearchDeadlineExceeded("research time budget exceeded")
                executor.record_loop_iteration(context=context)
                try:
                    raw_items = executor.invoke(
                        "retrieve_evidence", {"query": query}, context=context
                    )
                except TimeoutError as exc:
                    raise ResearchDeadlineExceeded("evidence retrieval tool timed out") from exc
                if self._clock() - started >= self.config.max_elapsed_seconds:
                    raise ResearchDeadlineExceeded("research time budget exceeded")
                if cancel_event is not None and cancel_event.is_set():
                    raise ResearchCancelled("research was cancelled by the host")
                for raw in raw_items:
                    if raw["chunk_id"] in found:
                        continue
                    remaining = self.config.max_evidence_chars - used_chars
                    if remaining <= 0 or len(found) >= self.config.max_sources:
                        limitations.append("Evidence output was truncated by configured limits.")
                        break
                    excerpt = str(raw["excerpt"])[:remaining]
                    wrapped = wrap_untrusted_content(
                        excerpt, max_chars=self.config.max_evidence_chars
                    )
                    item = EvidenceItem(
                        source_id=str(raw["source_id"]),
                        chunk_id=str(raw["chunk_id"]),
                        title=str(raw["title"]),
                        source_uri=str(raw["source_uri"]),
                        excerpt=wrapped,
                        score=float(raw["score"]),
                        metadata=dict(raw["metadata"]),
                    )
                    found[item.chunk_id] = item
                    used_chars += len(excerpt)
                if (
                    len(found) >= self.config.max_sources
                    or used_chars >= self.config.max_evidence_chars
                ):
                    break
                if cancel_event is not None and cancel_event.is_set():
                    raise ResearchCancelled("research was cancelled by the host")
            if not found:
                limitations.append("No matching evidence was found in the selected tenant corpus.")
            limitations.append(
                "Lexical ranking is not calibrated confidence; source membership does not prove "
                "claim entailment or factual correctness."
            )
            status = "evidence_found" if found else "insufficient_evidence"
            report = ResearchReport(
                status=status,
                question=question,
                planned_queries=tuple(queries),
                evidence=tuple(found.values()),
                limitations=tuple(dict.fromkeys(limitations)),
                elapsed_ms=(self._clock() - started) * 1000,
            )
            self._emit(
                {
                    "event": "research_completed",
                    "status": status,
                    "query_count": len(queries),
                    "evidence_count": len(found),
                    "elapsed_ms": round(report.elapsed_ms, 3),
                }
            )
            return report
        except BaseException as exc:
            self._emit(
                {
                    "event": "research_failed",
                    "error_type": type(exc).__name__,
                    "query_count": len(queries),
                }
            )
            raise


class ApprovedReportExporter:
    """Optional file export whose write is gated by one-time human approval."""

    def __init__(
        self,
        output_dir: str | Path,
        *,
        approvals: ApprovalManager,
        audit_log: AuditLog,
    ) -> None:
        self.output_dir = Path(output_dir).resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.approvals = approvals
        self._executor = SecureToolExecutor(
            [
                ToolSpec(
                    name="export_report",
                    handler=self._write_report,
                    allowed_roles=frozenset({"researcher", "reviewer"}),
                    required_args=frozenset({"report_id", "report_json"}),
                    allowed_args=frozenset({"report_id", "report_json"}),
                    argument_types={"report_id": str, "report_json": str},
                    argument_validator=self._validate_export,
                    side_effect=True,
                    requires_approval=True,
                )
            ],
            approvals=approvals,
            audit_log=audit_log,
        )

    @staticmethod
    def _validate_export(arguments: dict[str, Any]) -> None:
        if not _REPORT_ID_RE.fullmatch(arguments["report_id"]):
            raise ValueError("report_id must be a safe filename identifier")
        if len(arguments["report_json"].encode("utf-8")) > 128_000:
            raise ValueError("report exceeds the 128 KB export limit")
        json.loads(arguments["report_json"])

    def _write_report(self, arguments: dict[str, Any], _context: SecurityContext) -> dict[str, str]:
        destination = (self.output_dir / f"{arguments['report_id']}.json").resolve()
        if destination.parent != self.output_dir:
            raise ValueError("export path escaped the configured output directory")
        temporary = destination.with_suffix(".json.tmp")
        temporary.write_text(arguments["report_json"] + "\n", encoding="utf-8")
        temporary.replace(destination)
        return {"status": "exported", "path": str(destination)}

    def request(self, report_id: str, report: ResearchReport, *, context: SecurityContext) -> Any:
        arguments = {
            "report_id": report_id,
            "report_json": json.dumps(report.to_dict(), sort_keys=True),
        }
        self._validate_export(arguments)
        return self.approvals.request(
            context=context, tool_name="export_report", arguments=arguments
        )

    def approve(self, approval_id: str, *, context: SecurityContext, approved_by: str) -> None:
        self.approvals.approve(approval_id, context=context, approved_by=approved_by)

    def deny(self, approval_id: str, *, context: SecurityContext) -> None:
        self.approvals.deny(approval_id, context=context)

    def export(
        self,
        report_id: str,
        report: ResearchReport,
        *,
        context: SecurityContext,
        approval_id: str,
    ) -> dict[str, str]:
        arguments = {
            "report_id": report_id,
            "report_json": json.dumps(report.to_dict(), sort_keys=True),
        }
        approved_context = SecurityContext(
            actor_id=context.actor_id,
            tenant_id=context.tenant_id,
            role=context.role,
            session_id=context.session_id,
            turn_id=context.turn_id,
            approval_id=approval_id,
        )
        return self._executor.invoke("export_report", arguments, context=approved_context)
