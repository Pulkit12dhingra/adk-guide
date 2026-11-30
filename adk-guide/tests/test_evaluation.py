"""Tests for deterministic evaluation, thresholds and explicit live opt-in."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from evaluation.runner import (
    EvaluationBudgetExceeded,
    EvaluationError,
    compare_results,
    evaluate_dataset,
    load_dataset,
    run_live_evaluation,
    run_mock_evaluation,
    validate_dataset,
    validate_live_eval_opt_in,
)
from scripts.evaluate_agents import main

ROOT = Path(__file__).resolve().parents[1]
DATASET_PATH = ROOT / "evaluation" / "datasets" / "adk_core_v1.json"
THRESHOLDS_PATH = ROOT / "evaluation" / "thresholds.json"


class FakeLiveAdapter:
    def __init__(self, *, cost: float | None = None, omit_cost: bool = False):
        self.cost = cost
        self.omit_cost = omit_cost
        self.calls: list[tuple[str, float]] = []

    def run_case(
        self, case: dict[str, Any], *, model: str, remaining_budget_usd: float
    ) -> dict[str, Any]:
        self.calls.append((model, remaining_budget_usd))
        output = copy.deepcopy(case["mock_output"])
        if self.omit_cost:
            output.pop("estimated_cost_usd", None)
        elif self.cost is not None:
            output["estimated_cost_usd"] = self.cost
        return output


def test_versioned_dataset_schema_and_deterministic_mock_run() -> None:
    dataset = load_dataset(DATASET_PATH)
    first = run_mock_evaluation(dataset)
    second = run_mock_evaluation(dataset)
    assert first == second
    assert first["mode"] == "mock"
    assert first["passed"] is True
    assert first["case_count"] == 5
    assert first["metrics"]["tool_correctness"] == 1.0
    assert first["metrics"]["routing_accuracy"] == 1.0
    assert first["metrics"]["recall_at_k"] == 1.0
    assert first["metrics"]["mean_reciprocal_rank"] == 1.0
    assert first["metrics"]["overall_case_pass_rate"] == 1.0
    assert first["metrics"]["source_coverage"] == 1.0
    assert first["metrics"]["estimated_cost_usd"] == pytest.approx(0.0016)


def test_dataset_rejects_duplicate_ids_and_unknown_expected_fields() -> None:
    dataset = load_dataset(DATASET_PATH)
    duplicate = copy.deepcopy(dataset)
    duplicate["cases"].append(copy.deepcopy(duplicate["cases"][0]))
    with pytest.raises(EvaluationError, match="duplicate case_id"):
        validate_dataset(duplicate)

    invalid = copy.deepcopy(dataset)
    invalid["cases"][0]["expected"]["mystery_metric"] = True
    with pytest.raises(EvaluationError, match="unsupported expected fields"):
        validate_dataset(invalid)


def test_dataset_rejects_invalid_version_category_and_schema() -> None:
    dataset = load_dataset(DATASET_PATH)
    invalid = copy.deepcopy(dataset)
    invalid["schema_version"] = 99
    with pytest.raises(EvaluationError, match="schema_version"):
        validate_dataset(invalid)
    invalid = copy.deepcopy(dataset)
    invalid["cases"][0]["category"] = "unknown"
    with pytest.raises(EvaluationError, match="unsupported category"):
        validate_dataset(invalid)


def test_missing_metrics_are_explicit_and_not_fabricated_as_zero() -> None:
    dataset = {
        "schema_version": 1,
        "dataset_id": "task-only",
        "dataset_version": "1.0.0",
        "cases": [
            {
                "case_id": "only-task",
                "category": "task_completion",
                "input": {"prompt": "complete task"},
                "expected": {"task_success": True},
                "mock_output": {"task_success": True},
            }
        ],
    }
    report = evaluate_dataset(dataset, {"only-task": {"task_success": True}})
    assert report["passed"] is True
    assert report["metrics"]["mean_latency_ms"] is None
    assert report["metrics"]["total_tokens"] is None
    assert "mean_latency_ms" in report["missing_metrics"]


def test_missing_output_fields_fail_expected_metrics() -> None:
    dataset = load_dataset(DATASET_PATH)
    report = evaluate_dataset(dataset, {})
    assert report["passed"] is False
    assert report["cases"][0]["passed"] is False
    assert report["metrics"]["tool_correctness"] == 0.0


def test_unknown_output_case_ids_and_invalid_metric_types_are_rejected() -> None:
    dataset = load_dataset(DATASET_PATH)
    with pytest.raises(EvaluationError, match="unknown case IDs"):
        evaluate_dataset(dataset, {"not-a-case": {}})
    outputs = {case["case_id"]: copy.deepcopy(case["mock_output"]) for case in dataset["cases"]}
    outputs["tool-choice-search-docs"]["latency_ms"] = float("nan")
    with pytest.raises(EvaluationError, match="finite non-negative"):
        evaluate_dataset(dataset, outputs)


def test_fabricated_citation_ids_fail_the_case() -> None:
    dataset = {
        "schema_version": 1,
        "dataset_id": "citation-test",
        "dataset_version": "1.0.0",
        "cases": [
            {
                "case_id": "fabricated-citation",
                "category": "attribution",
                "input": {"query": "approval policy"},
                "expected": {
                    "task_success": True,
                    "expected_source_ids": ["tenant-a/policy"],
                    "expected_citation_source_ids": ["tenant-a/policy"],
                },
                "mock_output": {
                    "task_success": True,
                    "retrieved_source_ids": ["tenant-a/policy"],
                    "citation_source_ids": ["tenant-a/fabricated"],
                },
            }
        ],
    }
    report = evaluate_dataset(dataset, {"fabricated-citation": dataset["cases"][0]["mock_output"]})
    assert report["passed"] is False
    assert report["cases"][0]["fabricated_citation_ids"] == ["tenant-a/fabricated"]
    assert any("fabricated citation IDs" in item for item in report["violations"])


def test_threshold_comparison_detects_regression_and_missing_metrics() -> None:
    baseline = run_mock_evaluation(load_dataset(DATASET_PATH))
    candidate = copy.deepcopy(baseline)
    candidate["metrics"]["recall_at_k"] = 0.2
    thresholds = json.loads(THRESHOLDS_PATH.read_text(encoding="utf-8"))
    comparison = compare_results(baseline, candidate, thresholds)
    assert comparison["passed"] is False
    assert any("below minimum" in item or "regressed" in item for item in comparison["violations"])

    candidate = copy.deepcopy(baseline)
    candidate["metrics"]["tool_correctness"] = None
    comparison = compare_results(baseline, candidate, thresholds)
    assert comparison["passed"] is False
    assert any("tool_correctness is missing" in item for item in comparison["violations"])


def test_threshold_comparison_rejects_dataset_version_mismatch() -> None:
    baseline = run_mock_evaluation(load_dataset(DATASET_PATH))
    candidate = copy.deepcopy(baseline)
    candidate["dataset_version"] = "2.0.0"
    thresholds = json.loads(THRESHOLDS_PATH.read_text(encoding="utf-8"))
    comparison = compare_results(baseline, candidate, thresholds)
    assert comparison["passed"] is False
    assert any("dataset versions differ" in item for item in comparison["violations"])


def test_live_evaluation_requires_explicit_opt_in_before_adapter_call() -> None:
    dataset = load_dataset(DATASET_PATH)
    adapter = FakeLiveAdapter()
    with pytest.raises(PermissionError, match="explicit"):
        run_live_evaluation(
            dataset,
            adapter,
            model="gemini-2.5-flash",
            budget_usd=0.10,
            max_cases=1,
            allow_live=False,
            confirm_cost=False,
        )
    assert adapter.calls == []


def test_live_opt_in_requires_model_budget_and_case_limit() -> None:
    with pytest.raises(ValueError, match="model"):
        validate_live_eval_opt_in(
            allow_live=True, model=None, budget_usd=0.1, max_cases=1, confirm_cost=True
        )
    with pytest.raises(ValueError, match="budget"):
        validate_live_eval_opt_in(
            allow_live=True, model="model-x", budget_usd=0, max_cases=1, confirm_cost=True
        )
    with pytest.raises(ValueError, match="max_cases"):
        validate_live_eval_opt_in(
            allow_live=True, model="model-x", budget_usd=0.1, max_cases=101, confirm_cost=True
        )


def test_live_adapter_receives_remaining_budget_and_is_case_limited() -> None:
    dataset = load_dataset(DATASET_PATH)
    adapter = FakeLiveAdapter()
    report = run_live_evaluation(
        dataset,
        adapter,
        model="explicit-test-model",
        budget_usd=0.01,
        max_cases=2,
        allow_live=True,
        confirm_cost=True,
    )
    assert report["mode"] == "live"
    assert report["model"] == "explicit-test-model"
    assert report["case_count"] == 2
    assert len(adapter.calls) == 2
    assert adapter.calls[0][1] == pytest.approx(0.01)
    assert adapter.calls[1][1] < adapter.calls[0][1]


def test_live_adapter_must_report_cost_and_cannot_exceed_budget() -> None:
    dataset = load_dataset(DATASET_PATH)
    missing_cost = FakeLiveAdapter(omit_cost=True)
    with pytest.raises(EvaluationError, match="must report estimated_cost_usd"):
        run_live_evaluation(
            dataset,
            missing_cost,
            model="model-x",
            budget_usd=0.01,
            max_cases=1,
            allow_live=True,
            confirm_cost=True,
        )
    over_budget = FakeLiveAdapter(cost=0.5)
    with pytest.raises(EvaluationBudgetExceeded, match="approved budget"):
        run_live_evaluation(
            dataset,
            over_budget,
            model="model-x",
            budget_usd=0.01,
            max_cases=1,
            allow_live=True,
            confirm_cost=True,
        )


def test_cli_mock_writes_machine_readable_result(tmp_path: Path) -> None:
    output = tmp_path / "nested" / "mock.json"
    exit_code = main(["mock", "--output", str(output)])
    assert exit_code == 0
    result = json.loads(output.read_text(encoding="utf-8"))
    assert result["mode"] == "mock"
    assert result["dataset_id"] == "adk-core-regression"


def test_cli_live_guard_runs_before_adapter_import(tmp_path: Path) -> None:
    output = tmp_path / "should-not-exist.json"
    exit_code = main(
        [
            "live",
            "--model",
            "model-x",
            "--budget-usd",
            "0.1",
            "--max-cases",
            "1",
            "--adapter",
            "module_that_does_not_exist:create_adapter",
            "--output",
            str(output),
        ]
    )
    assert exit_code == 2
    assert not output.exists()


def test_committed_baseline_matches_versioned_mock_dataset() -> None:
    baseline_path = ROOT / "evaluation" / "baselines" / "adk_core_v1.json"
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    assert baseline == run_mock_evaluation(load_dataset(DATASET_PATH))


def test_cli_compare_writes_machine_readable_comparison(tmp_path: Path) -> None:
    baseline = ROOT / "evaluation" / "baselines" / "adk_core_v1.json"
    candidate = tmp_path / "candidate.json"
    candidate.write_text(baseline.read_text(encoding="utf-8"), encoding="utf-8")
    output = tmp_path / "comparison.json"
    exit_code = main(
        [
            "compare",
            str(baseline),
            str(candidate),
            "--output",
            str(output),
        ]
    )
    assert exit_code == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["passed"] is True


def test_evaluation_report_with_fabricated_citations_cannot_pass_threshold_comparison(
    tmp_path: Path,
) -> None:
    dataset = {
        "schema_version": 1,
        "dataset_id": "fabricated-citation-regression",
        "dataset_version": "1.0.0",
        "cases": [
            {
                "case_id": "citation-check",
                "category": "attribution",
                "input": {"query": "policy"},
                "expected": {
                    "task_success": True,
                    "expected_citation_source_ids": ["tenant-a/policy"],
                },
                "mock_output": {
                    "task_success": True,
                    "retrieved_source_ids": ["tenant-a/policy"],
                    "citation_source_ids": ["tenant-a/fake"],
                },
            }
        ],
    }
    report = evaluate_dataset(dataset, {"citation-check": dataset["cases"][0]["mock_output"]})
    assert report["passed"] is False
    baseline = run_mock_evaluation(load_dataset(DATASET_PATH))
    comparison = compare_results(baseline, report, json.loads(THRESHOLDS_PATH.read_text()))
    assert comparison["passed"] is False


def test_threshold_comparison_rejects_non_finite_metrics_and_malformed_thresholds() -> None:
    baseline = run_mock_evaluation(load_dataset(DATASET_PATH))
    candidate = copy.deepcopy(baseline)
    candidate["metrics"]["recall_at_k"] = float("nan")
    thresholds = json.loads(THRESHOLDS_PATH.read_text(encoding="utf-8"))
    comparison = compare_results(baseline, candidate, thresholds)
    assert comparison["passed"] is False
    assert any("not a finite" in item for item in comparison["violations"])

    malformed = {**thresholds, "minimums": ["not", "an", "object"]}
    with pytest.raises(EvaluationError, match="thresholds.minimums"):
        compare_results(baseline, baseline, malformed)
