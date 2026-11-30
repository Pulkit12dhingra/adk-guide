"""Run the offline research/evidence assistant against the synthetic corpus."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from examples.rag.ingest_fixtures import DEFAULT_DATABASE, ingest_fixtures
from examples.rag.local_rag import SQLiteFTSRetriever
from examples.reference_project.research import ResearchAssistant, ResearchRequest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--tenant", default="acme")
    parser.add_argument("--actor", default="demo-researcher")
    parser.add_argument("--role", default="researcher")
    parser.add_argument("--session", default="reference-session")
    parser.add_argument("--turn", default="reference-turn")
    parser.add_argument("--department")
    parser.add_argument("--question", required=True)
    args = parser.parse_args()

    ingest_fixtures(args.db)
    with SQLiteFTSRetriever(args.db) as store:
        assistant = ResearchAssistant(store)
        report = assistant.run(
            ResearchRequest(
                question=args.question,
                tenant_id=args.tenant,
                actor_id=args.actor,
                role=args.role,
                session_id=args.session,
                turn_id=args.turn,
                department=args.department,
            )
        )
    print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
