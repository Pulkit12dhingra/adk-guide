"""Deterministic local RAG store backed by SQLite FTS5.

This is a lexical retrieval reference implementation, not a vector database.
It uses only the Python standard library and keeps tenant filters mandatory.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from html import escape as html_escape
from pathlib import Path
from typing import Any, Protocol

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")
_FILTER_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


@dataclass(frozen=True, slots=True)
class SourceDocument:
    """One source document to ingest."""

    tenant_id: str
    document_id: str
    title: str
    text: str
    source_uri: str
    metadata: dict[str, str]
    updated_at: str | None = None


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """A ranked chunk with stable source and chunk identifiers."""

    chunk_id: str
    tenant_id: str
    document_id: str
    title: str
    source_uri: str
    text: str
    metadata: dict[str, str]
    updated_at: str
    score: float

    @property
    def source_id(self) -> str:
        """Stable citation identifier for the parent source document."""
        return f"{self.tenant_id}/{self.document_id}"


@dataclass(frozen=True, slots=True)
class RetrievalAssessment:
    """A conservative retrieval assessment, not a calibrated confidence score."""

    status: str
    reason: str
    top_score: float | None


class Retriever(Protocol):
    """Minimal retrieval interface for swapping local and hosted backends."""

    def search(
        self,
        query: str,
        *,
        tenant_id: str,
        limit: int = 5,
        metadata_filters: dict[str, str] | None = None,
    ) -> list[RetrievedChunk]: ...


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _stable_hash(*parts: str) -> str:
    digest = hashlib.sha256("\0".join(parts).encode("utf-8")).hexdigest()
    return digest[:24]


def chunk_text(text: str, *, chunk_size: int = 700, overlap: int = 100) -> list[str]:
    """Split text into deterministic character windows with bounded overlap.

    Prefer the last paragraph/sentence boundary in the latter half of each
    window. Character chunking avoids tokenizer/model dependencies and is
    deterministic across machines, though it is not token-aware.
    """
    if chunk_size < 100:
        raise ValueError("chunk_size must be at least 100 characters")
    if overlap < 0 or overlap >= chunk_size // 2:
        raise ValueError("overlap must be non-negative and smaller than half the chunk_size")
    normalized = "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").split("\n")).strip()
    if not normalized:
        return []

    chunks: list[str] = []
    start = 0
    text_length = len(normalized)
    while start < text_length:
        hard_end = min(start + chunk_size, text_length)
        end = hard_end
        if hard_end < text_length:
            boundary_floor = start + chunk_size // 2
            candidates = [
                normalized.rfind("\n\n", boundary_floor, hard_end),
                normalized.rfind(". ", boundary_floor, hard_end),
                normalized.rfind("? ", boundary_floor, hard_end),
                normalized.rfind("! ", boundary_floor, hard_end),
            ]
            boundary = max(candidates)
            if boundary > boundary_floor:
                end = boundary + (
                    2 if normalized[boundary : boundary + 2] in {". ", "? ", "! "} else 0
                )
        piece = normalized[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= text_length:
            break
        next_start = max(start + 1, end - overlap)
        start = next_start
    return chunks


def _query_expression(query: str) -> str:
    tokens = _TOKEN_RE.findall(query.casefold())
    if not tokens:
        return ""
    # Quote each token and use OR to avoid requiring every query term.
    # FTS operators supplied by a user can never become query syntax.
    return " OR ".join(f'"{token}"' for token in dict.fromkeys(tokens))


class SQLiteFTSRetriever:
    """Local SQLite FTS5 retriever with deterministic ingestion and tenant isolation."""

    def __init__(
        self,
        database_path: str | Path = ":memory:",
        *,
        chunk_size: int = 700,
        overlap: int = 100,
    ) -> None:
        if chunk_size < 100 or overlap < 0 or overlap >= chunk_size // 2:
            raise ValueError("Invalid chunk_size/overlap configuration")
        self.database_path = str(database_path)
        self.chunk_size = chunk_size
        self.overlap = overlap
        if self.database_path != ":memory:":
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(self.database_path)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._initialize_schema()

    def _initialize_schema(self) -> None:
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS rag_documents (
                tenant_id TEXT NOT NULL,
                document_id TEXT NOT NULL,
                title TEXT NOT NULL,
                source_uri TEXT NOT NULL,
                metadata_json TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (tenant_id, document_id)
            );

            CREATE TABLE IF NOT EXISTS rag_chunks (
                chunk_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                document_id TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                title TEXT NOT NULL,
                source_uri TEXT NOT NULL,
                text TEXT NOT NULL,
                metadata_json TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE (tenant_id, document_id, chunk_index),
                FOREIGN KEY (tenant_id, document_id)
                    REFERENCES rag_documents (tenant_id, document_id)
                    ON DELETE CASCADE
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS rag_chunks_fts USING fts5(
                chunk_id UNINDEXED,
                tenant_id UNINDEXED,
                document_id UNINDEXED,
                title,
                text,
                tokenize='unicode61'
            );
            """
        )
        self._connection.commit()

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> SQLiteFTSRetriever:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def ingest(self, document: SourceDocument) -> list[str]:
        """Insert or replace one document; identical re-ingestion is a no-op.

        Returns the stable chunk IDs for this document. Replacing a document
        removes stale FTS rows before inserting its new chunks.
        """
        if not _IDENTIFIER_RE.fullmatch(document.tenant_id) or not _IDENTIFIER_RE.fullmatch(
            document.document_id
        ):
            raise ValueError("tenant_id and document_id must use safe identifier characters")
        if (
            not document.title.strip()
            or len(document.title) > 256
            or not document.source_uri.strip()
        ):
            raise ValueError("title must be 1-256 characters and source_uri must not be empty")
        if not isinstance(document.text, str) or len(document.text.encode("utf-8")) > 2_000_000:
            raise ValueError("source document must be text no larger than 2 MB")
        if (
            not isinstance(document.metadata, dict)
            or len(document.metadata) > 32
            or any(
                not isinstance(key, str)
                or not isinstance(value, str)
                or not _FILTER_KEY_RE.fullmatch(key)
                or len(value) > 256
                for key, value in document.metadata.items()
            )
        ):
            raise ValueError("metadata must contain at most 32 safe keys and short string values")

        metadata_json = json.dumps(document.metadata, sort_keys=True, separators=(",", ":"))
        content_hash = _stable_hash(
            document.title, document.text, document.source_uri, metadata_json
        )
        existing = self._connection.execute(
            "SELECT content_hash, updated_at FROM rag_documents "
            "WHERE tenant_id = ? AND document_id = ?",
            (document.tenant_id, document.document_id),
        ).fetchone()
        updated_at = document.updated_at or _utc_now()
        if existing and existing["content_hash"] == content_hash:
            chunk_ids = [
                row["chunk_id"]
                for row in self._connection.execute(
                    "SELECT chunk_id FROM rag_chunks WHERE tenant_id = ? AND document_id = ? "
                    "ORDER BY chunk_index",
                    (document.tenant_id, document.document_id),
                )
            ]
            if document.updated_at and document.updated_at != existing["updated_at"]:
                with self._connection:
                    self._connection.execute(
                        "UPDATE rag_documents SET updated_at = ? "
                        "WHERE tenant_id = ? AND document_id = ?",
                        (updated_at, document.tenant_id, document.document_id),
                    )
                    self._connection.execute(
                        "UPDATE rag_chunks SET updated_at = ? "
                        "WHERE tenant_id = ? AND document_id = ?",
                        (updated_at, document.tenant_id, document.document_id),
                    )
            return chunk_ids
        chunks = chunk_text(document.text, chunk_size=self.chunk_size, overlap=self.overlap)
        new_rows = [
            (
                _stable_hash(
                    document.tenant_id,
                    document.document_id,
                    content_hash,
                    str(index),
                    chunk,
                ),
                document.tenant_id,
                document.document_id,
                index,
                document.title,
                document.source_uri,
                chunk,
                metadata_json,
                updated_at,
            )
            for index, chunk in enumerate(chunks)
        ]

        with self._connection:
            old_ids = [
                row["chunk_id"]
                for row in self._connection.execute(
                    "SELECT chunk_id FROM rag_chunks WHERE tenant_id = ? AND document_id = ?",
                    (document.tenant_id, document.document_id),
                )
            ]
            for chunk_id in old_ids:
                self._connection.execute(
                    "DELETE FROM rag_chunks_fts WHERE chunk_id = ?", (chunk_id,)
                )
            self._connection.execute(
                "DELETE FROM rag_documents WHERE tenant_id = ? AND document_id = ?",
                (document.tenant_id, document.document_id),
            )
            self._connection.execute(
                "INSERT INTO rag_documents VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    document.tenant_id,
                    document.document_id,
                    document.title,
                    document.source_uri,
                    metadata_json,
                    content_hash,
                    updated_at,
                ),
            )
            self._connection.executemany(
                "INSERT INTO rag_chunks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", new_rows
            )
            self._connection.executemany(
                "INSERT INTO rag_chunks_fts (chunk_id, tenant_id, document_id, title, text) "
                "VALUES (?, ?, ?, ?, ?)",
                [(row[0], row[1], row[2], row[4], row[6]) for row in new_rows],
            )
        return [row[0] for row in new_rows]

    def delete_document(self, *, tenant_id: str, document_id: str) -> bool:
        """Delete one tenant-owned document and all its indexed chunks."""
        if not tenant_id.strip() or not document_id.strip():
            raise ValueError("tenant_id and document_id must not be empty")
        with self._connection:
            old_ids = [
                row["chunk_id"]
                for row in self._connection.execute(
                    "SELECT chunk_id FROM rag_chunks WHERE tenant_id = ? AND document_id = ?",
                    (tenant_id, document_id),
                )
            ]
            for chunk_id in old_ids:
                self._connection.execute(
                    "DELETE FROM rag_chunks_fts WHERE chunk_id = ?", (chunk_id,)
                )
            cursor = self._connection.execute(
                "DELETE FROM rag_documents WHERE tenant_id = ? AND document_id = ?",
                (tenant_id, document_id),
            )
        return cursor.rowcount > 0

    def search(
        self,
        query: str,
        *,
        tenant_id: str,
        limit: int = 5,
        metadata_filters: dict[str, str] | None = None,
        updated_after: str | None = None,
    ) -> list[RetrievedChunk]:
        """Search lexical chunks with mandatory tenant and optional metadata filters."""
        if not tenant_id.strip():
            raise ValueError("tenant_id must not be empty")
        if not 1 <= limit <= 20:
            raise ValueError("limit must be between 1 and 20")
        if not isinstance(query, str) or len(query) > 512:
            raise ValueError("query must be text no longer than 512 characters")
        expression = _query_expression(query)
        if not expression:
            return []
        filters = metadata_filters or {}
        if len(filters) > 8 or any(
            not isinstance(key, str)
            or not isinstance(value, str)
            or not _FILTER_KEY_RE.fullmatch(key)
            or len(value) > 256
            for key, value in filters.items()
        ):
            raise ValueError("metadata filters must contain at most 8 safe keys and short values")

        conditions = ["f.tenant_id = ?"]
        params: list[Any] = [expression, tenant_id]
        for key, value in sorted(filters.items()):
            conditions.append("json_extract(c.metadata_json, ?) = ?")
            params.extend((f"$.{key}", value))
        if updated_after is not None:
            conditions.append("c.updated_at >= ?")
            params.append(updated_after)
        params.append(limit)

        sql = f"""
            SELECT c.*, bm25(rag_chunks_fts, 0.0, 0.0, 0.0, 1.0, 2.0) AS rank
            FROM rag_chunks_fts AS f
            JOIN rag_chunks AS c ON c.chunk_id = f.chunk_id
            WHERE rag_chunks_fts MATCH ? AND {" AND ".join(conditions)}
            ORDER BY rank ASC, c.document_id ASC, c.chunk_index ASC
            LIMIT ?
        """
        rows = self._connection.execute(sql, params).fetchall()
        return [
            RetrievedChunk(
                chunk_id=row["chunk_id"],
                tenant_id=row["tenant_id"],
                document_id=row["document_id"],
                title=row["title"],
                source_uri=row["source_uri"],
                text=row["text"],
                metadata=json.loads(row["metadata_json"]),
                updated_at=row["updated_at"],
                score=max(0.0, -float(row["rank"])),
            )
            for row in rows
        ]

    def document_count(self, *, tenant_id: str) -> int:
        row = self._connection.execute(
            "SELECT COUNT(*) AS count FROM rag_documents WHERE tenant_id = ?", (tenant_id,)
        ).fetchone()
        return int(row["count"])


def assess_retrieval(
    results: list[RetrievedChunk], *, min_score: float | None = None
) -> RetrievalAssessment:
    """Qualify empty or below-threshold retrieval without claiming calibrated confidence.

    SQLite FTS5 BM25 is a lexical ranking signal. If a caller supplies
    `min_score`, it must be calibrated on a representative evaluation set.
    """
    if min_score is not None and min_score < 0:
        raise ValueError("min_score must be non-negative")
    if not results:
        return RetrievalAssessment("no_evidence", "No matching chunks were retrieved.", None)
    top_score = max(result.score for result in results)
    if min_score is not None and top_score < min_score:
        return RetrievalAssessment(
            "low_confidence",
            "The top lexical score is below the caller's evaluation-set threshold.",
            top_score,
        )
    return RetrievalAssessment(
        "candidate_evidence",
        "Lexical matches were found; source relevance and entailment still require review.",
        top_score,
    )


def assemble_context(results: list[RetrievedChunk], *, max_chars: int = 8_000) -> str:
    """Build a bounded context that marks retrieved passages as untrusted data."""
    if not 1 <= max_chars <= 20_000:
        raise ValueError("max_chars must be between 1 and 20000")
    sections: list[str] = []
    used = 0
    for result in results:
        # Escape all source-controlled strings so document text cannot inject a
        # closing delimiter or forge another structured source block.
        source_id = html_escape(result.source_id, quote=True)
        chunk_id = html_escape(result.chunk_id, quote=True)
        title = html_escape(result.title, quote=False)
        source_uri = html_escape(result.source_uri, quote=False)
        content = html_escape(result.text, quote=False)
        section = (
            f'<UNTRUSTED_SOURCE source_id="{source_id}" chunk_id="{chunk_id}">\n'
            f"title: {title}\n"
            f"source: {source_uri}\n"
            f"content: {content}\n"
            "</UNTRUSTED_SOURCE>\n"
        )
        if used + len(section) > max_chars:
            break
        sections.append(section)
        used += len(section)
    return "\n".join(sections)


def validate_citation_ids(citation_ids: list[str], retrieved: list[RetrievedChunk]) -> list[str]:
    """Reject citation identifiers not present in this retrieval result set.

    This verifies provenance membership only. It does not prove that a source
    entails, supports or factually validates a generated claim.
    """
    allowed = {result.source_id for result in retrieved}
    if len(citation_ids) > 20:
        raise ValueError("At most 20 citations may be validated")
    unknown = [citation for citation in citation_ids if citation not in allowed]
    if unknown:
        raise ValueError(f"Unknown citation IDs: {', '.join(unknown[:3])}")
    return citation_ids


def retrieved_as_dict(result: RetrievedChunk) -> dict[str, Any]:
    """Convert a result into a JSON-serializable object for ADK tool output."""
    return {"source_id": result.source_id, **asdict(result)}


def main() -> None:
    """Run a local fixture-ingestion and retrieval demonstration."""
    import argparse
    import json

    from examples.rag.ingest_fixtures import ingest_fixtures

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/rag.sqlite")
    parser.add_argument("--tenant", default="acme")
    parser.add_argument("--query", default="security review production deployment")
    args = parser.parse_args()

    ingestion = ingest_fixtures(args.db)
    with SQLiteFTSRetriever(args.db) as store:
        results = store.search(args.query, tenant_id=args.tenant, limit=5)
        assessment = assess_retrieval(results)
        print(json.dumps({"ingestion": ingestion, "assessment": assessment.status}, indent=2))
        print(assemble_context(results))


if __name__ == "__main__":
    main()
