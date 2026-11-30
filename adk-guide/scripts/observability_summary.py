#!/usr/bin/env python3
"""Summarize local ADK OpenTelemetry spans without printing span attributes."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from examples.observability.tracing import load_session_summary, verify_trace_database


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("data/observability/traces.sqlite"))
    parser.add_argument("--session-id", required=True)
    args = parser.parse_args()
    if not verify_trace_database(args.db):
        parser.error(f"Trace database is missing or unreadable: {args.db}")
    print(json.dumps(load_session_summary(args.db, args.session_id), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
