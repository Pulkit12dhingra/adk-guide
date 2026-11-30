"""Ingest the bundled synthetic RAG corpus into a local SQLite FTS5 store.

No model credentials, external APIs, embedding model or hosted vector store
are required:
    uv run python -m examples.rag.ingest_fixtures
"""

import argparse
import json
from pathlib import Path

from examples.rag.local_rag import SourceDocument, SQLiteFTSRetriever

FIXTURE_PATH = Path(__file__).with_name("fixtures") / "documents.json"
DEFAULT_DATABASE = Path("data/rag.sqlite")


def load_fixture_documents() -> list[SourceDocument]:
    """Load the version-controlled synthetic source corpus."""
    raw_documents = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    return [SourceDocument(**item) for item in raw_documents]


def ingest_fixtures(database_path: str | Path = DEFAULT_DATABASE) -> dict[str, int]:
    """Ingest all fixtures idempotently and return tenant/document counts."""
    documents = load_fixture_documents()
    chunk_count = 0
    with SQLiteFTSRetriever(database_path) as store:
        for document in documents:
            chunk_count += len(store.ingest(document))
        tenant_counts = {
            tenant_id: store.document_count(tenant_id=tenant_id)
            for tenant_id in sorted({doc.tenant_id for doc in documents})
        }
    return {"documents": len(documents), "chunks": chunk_count, **tenant_counts}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DATABASE)
    args = parser.parse_args()
    print(json.dumps(ingest_fixtures(args.db), indent=2))
    print(f"SQLite database: {args.db}")


if __name__ == "__main__":
    main()
