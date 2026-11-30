"""Run the credential-free end-to-end reference-project evaluation."""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path
from typing import Any

from evaluation.runner import compare_results, evaluate_dataset, load_dataset
from examples.rag.ingest_fixtures import load_fixture_documents
from examples.rag.local_rag import SQLiteFTSRetriever
from examples.reference_project.research import (
    ResearchAssistant,
    ResearchRequest,
    validate_citation_source_ids,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "evaluation" / "datasets" / "reference_project_v1.json"
DEFAULT_OUTPUT = ROOT / "evaluation" / "results" / "reference_project_latest.json"
DEFAULT_BASELINE = ROOT / "evaluation" / "baselines" / "reference_project_v1.json"
DEFAULT_THRESHOLDS = ROOT / "evaluation" / "thresholds_reference_project.json"


def run_reference_project_evaluation(dataset: dict[str, Any] | None = None) -> dict[str, Any]:
    """Execute each evaluation case against the real offline research pipeline."""
    selected = dataset or load_dataset(DEFAULT_DATASET)
    outputs: dict[str, dict[str, Any]] = {}
    with tempfile.TemporaryDirectory(prefix="adk-reference-eval-") as temporary_dir:
        database_path = Path(temporary_dir) / "fixtures.sqlite"
        with SQLiteFTSRetriever(database_path) as store:
            for document in load_fixture_documents():
                store.ingest(document)
            assistant = ResearchAssistant(store)
            for case in selected["cases"]:
                inputs = case["input"]
                report = assistant.run(
                    ResearchRequest(
                        question=inputs["question"],
                        tenant_id=inputs["tenant_id"],
                        actor_id="evaluation-runner",
                        role=inputs.get("role", "researcher"),
                        session_id=f"evaluation-{case['case_id']}",
                        turn_id=f"turn-{case['case_id']}",
                        department=inputs.get("department"),
                    )
                )
                output: dict[str, Any] = {
                    "task_success": report.status in {"evidence_found", "insufficient_evidence"},
                    "retrieved_source_ids": list(report.source_ids),
                }
                if case["category"] == "attribution":
                    # The deterministic path validates provenance membership only.
                    citations = validate_citation_source_ids(list(report.source_ids), report)
                    output["schema_valid"] = True
                    output["citation_source_ids"] = list(citations)
                outputs[case["case_id"]] = output

    report = evaluate_dataset(selected, outputs)
    report["mode"] = "offline_reference_project"
    report["limitations"] = [
        (
            "This evaluates deterministic retrieval and source-ID membership, "
            "not generated claim entailment."
        ),
        "The corpus is synthetic and lexical SQLite FTS5 scores are not calibrated confidence.",
        "No live model call, external service or paid infrastructure is used.",
    ]
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--thresholds", type=Path, default=DEFAULT_THRESHOLDS)
    args = parser.parse_args()
    dataset = load_dataset(args.dataset)
    report = run_reference_project_evaluation(dataset)
    if args.baseline.exists():
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        thresholds = json.loads(args.thresholds.read_text(encoding="utf-8"))
        comparison = compare_results(baseline, report, thresholds)
        report["comparison"] = comparison
        report["passed"] = report["passed"] and comparison["passed"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + ".tmp")
    temporary.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(args.output)
    print(
        json.dumps(
            {
                "passed": report["passed"],
                "case_count": report["case_count"],
                "metrics": report["metrics"],
                "comparison": report.get("comparison"),
                "output": str(args.output),
            },
            indent=2,
        )
    )
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
