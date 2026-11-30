"""Small in-memory tenant-scoped knowledge base used by security examples."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


class TenantKnowledgeBase:
    """Return documents only from the tenant ID supplied by trusted host context."""

    def __init__(self, documents: Mapping[str, list[dict[str, Any]]]) -> None:
        self._documents = {
            tenant_id: [dict(document) for document in tenant_documents]
            for tenant_id, tenant_documents in documents.items()
        }

    def search(self, query: str, *, tenant_id: str, limit: int = 5) -> list[dict[str, str]]:
        if not isinstance(query, str) or not query.strip():
            return []
        if not isinstance(tenant_id, str) or not tenant_id:
            return []
        if not 1 <= limit <= 10:
            raise ValueError("limit must be between 1 and 10")
        terms = {term.casefold() for term in query.split() if term}
        ranked: list[tuple[int, dict[str, str]]] = []
        for document in self._documents.get(tenant_id, []):
            content = str(document.get("content", ""))
            title = str(document.get("title", ""))
            haystack = f"{title} {content}".casefold()
            score = sum(1 for term in terms if term in haystack)
            if score:
                ranked.append(
                    (
                        score,
                        {
                            "document_id": str(document.get("document_id", "")),
                            "title": title,
                            "content": content,
                        },
                    )
                )
        ranked.sort(key=lambda item: (-item[0], item[1]["document_id"]))
        return [document for _, document in ranked[:limit]]
