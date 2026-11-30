"""Deterministic evaluation metrics and an explicitly opted-in live adapter seam."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Protocol

SCHEMA_VERSION = 1
CATEGORIES = {"tool_choice", "task_completion", "routing", "retrieval", "attribution"}
EXPECTED_FIELDS = {
    "task_success",
    "expected_tool",
    "expected_route",
    "expected_schema_valid",
    "expected_source_ids",
    "expected_citation_source_ids",
}
OUTPUT_FIELDS = {
    "task_success",
    "selected_tool",
    "selected_route",
    "schema_valid",
    "retrieved_source_ids",
    "citation_source_ids",
    "latency_ms",
    "input_tokens",
    "output_tokens",
    "estimated_cost_usd",
}


class EvaluationError(ValueError):
    """Raised when an evaluation dataset or output violates its schema."""


class EvaluationBudgetExceeded(RuntimeError):
    """Raised when a live adapter reports usage beyond the approved budget."""


def load_dataset(path: str | Path) -> dict[str, Any]:
    """Load and validate a versioned evaluation dataset."""
    try:
        raw = Path(path).read_text(encoding="utf-8")
        if len(raw.encode("utf-8")) > 2_000_000:
            raise EvaluationError("dataset exceeds the 2 MB size limit")
        dataset = json.loads(raw)
    except (OSError, json.JSONDecodeError) as exc:
        raise EvaluationError(f"Unable to load evaluation dataset: {exc}") from exc
    validate_dataset(dataset)
    return dataset


def _is_finite_non_negative(value: Any) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(float(value))
        and value >= 0
    )


def validate_dataset(dataset: Any) -> None:
    """Validate dataset structure, expected fields and unique stable case IDs."""
    if not isinstance(dataset, dict):
        raise EvaluationError("dataset must be a JSON object")
    if dataset.get("schema_version") != SCHEMA_VERSION:
        raise EvaluationError(f"schema_version must be {SCHEMA_VERSION}")
    if not isinstance(dataset.get("dataset_id"), str) or not dataset["dataset_id"].strip():
        raise EvaluationError("dataset_id must be a non-empty string")
    if (
        not isinstance(dataset.get("dataset_version"), str)
        or not dataset["dataset_version"].strip()
    ):
        raise EvaluationError("dataset_version must be a non-empty string")
    cases = dataset.get("cases")
    if not isinstance(cases, list) or not 1 <= len(cases) <= 500:
        raise EvaluationError("cases must be a list containing 1 to 500 entries")

    seen: set[str] = set()
    for index, case in enumerate(cases):
        prefix = f"case {index}"
        if not isinstance(case, dict):
            raise EvaluationError(f"{prefix} must be an object")
        case_id = case.get("case_id")
        if not isinstance(case_id, str) or not case_id.strip():
            raise EvaluationError(f"{prefix}: case_id must be a non-empty string")
        if case_id in seen:
            raise EvaluationError(f"duplicate case_id: {case_id}")
        seen.add(case_id)
        if case.get("category") not in CATEGORIES:
            raise EvaluationError(f"{prefix}: unsupported category")
        if not isinstance(case.get("input"), dict) or not isinstance(case.get("expected"), dict):
            raise EvaluationError(f"{prefix}: input and expected must be objects")
        if not isinstance(case.get("mock_output"), dict):
            raise EvaluationError(f"{prefix}: mock_output must be an object")

        expected = case["expected"]
        unknown_expected = set(expected) - EXPECTED_FIELDS
        if unknown_expected:
            raise EvaluationError(
                f"{prefix}: unsupported expected fields: {', '.join(sorted(unknown_expected))}"
            )
        if not expected:
            raise EvaluationError(f"{prefix}: at least one expected metric is required")
        for field in ("task_success", "expected_schema_valid"):
            if field in expected and not isinstance(expected[field], bool):
                raise EvaluationError(f"{prefix}: {field} must be boolean")
        for field in ("expected_tool", "expected_route"):
            if field in expected and (
                not isinstance(expected[field], str) or not expected[field].strip()
            ):
                raise EvaluationError(f"{prefix}: {field} must be a non-empty string")
        for field in ("expected_source_ids", "expected_citation_source_ids"):
            value = expected.get(field)
            if value is not None and (
                not isinstance(value, list)
                or not all(isinstance(item, str) and item for item in value)
                or len(value) > 100
            ):
                raise EvaluationError(f"{prefix}: {field} must be a list of non-empty strings")
        if len(json.dumps(case, ensure_ascii=False)) > 20_000:
            raise EvaluationError(f"{prefix}: case exceeds 20 KB")
        _validate_output(case_id, case["mock_output"])


def _validate_output(case_id: str, output: dict[str, Any]) -> None:
    if not isinstance(output, dict):
        raise EvaluationError(f"{case_id}: output must be an object")
    unknown = set(output) - OUTPUT_FIELDS
    if unknown:
        raise EvaluationError(f"{case_id}: unsupported output fields: {', '.join(sorted(unknown))}")
    for field in ("task_success", "schema_valid"):
        if field in output and not isinstance(output[field], bool):
            raise EvaluationError(f"{case_id}: {field} must be boolean")
    for field in ("selected_tool", "selected_route"):
        if field in output and output[field] is not None and not isinstance(output[field], str):
            raise EvaluationError(f"{case_id}: {field} must be a string or null")
    for field in ("retrieved_source_ids", "citation_source_ids"):
        if field in output and (
            not isinstance(output[field], list)
            or not all(isinstance(item, str) and item for item in output[field])
            or len(output[field]) > 100
        ):
            raise EvaluationError(f"{case_id}: {field} must be a list of non-empty strings")
    for field in ("latency_ms", "estimated_cost_usd"):
        value = output.get(field)
        if value is not None and not _is_finite_non_negative(value):
            raise EvaluationError(f"{case_id}: {field} must be a finite non-negative number")
    for field in ("input_tokens", "output_tokens"):
        value = output.get(field)
        if value is not None and (
            not isinstance(value, int) or isinstance(value, bool) or value < 0
        ):
            raise EvaluationError(f"{case_id}: {field} must be a non-negative integer")


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _p95(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]


def evaluate_dataset(dataset: dict[str, Any], outputs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Evaluate adapter outputs and return a deterministic, machine-readable report.

    Missing output fields fail the relevant expected behaviour. A metric is
    `None` only when the dataset contains no cases for that metric. Citations
    not present in the retrieved source set fail the affected case.
    """
    validate_dataset(dataset)
    if not isinstance(outputs, dict):
        raise EvaluationError("outputs must be an object keyed by case_id")
    known_ids = {case["case_id"] for case in dataset["cases"]}
    unknown_ids = set(outputs) - known_ids
    if unknown_ids:
        raise EvaluationError(f"outputs contain unknown case IDs: {', '.join(sorted(unknown_ids))}")

    counters: dict[str, list[bool | float]] = {
        "task_success_rate": [],
        "tool_correctness": [],
        "routing_accuracy": [],
        "schema_validity_rate": [],
        "recall_at_k": [],
        "mean_reciprocal_rank": [],
        "source_coverage": [],
        "citation_precision": [],
    }
    latencies: list[float] = []
    input_tokens: list[int] = []
    output_tokens: list[int] = []
    costs: list[float] = []
    case_reports: list[dict[str, Any]] = []
    violations: list[str] = []

    for case in dataset["cases"]:
        case_id = case["case_id"]
        expected = case["expected"]
        output = outputs.get(case_id, {})
        _validate_output(case_id, output)
        case_success: list[bool] = []
        metrics: dict[str, float | bool | None] = {}
        retrieved = set(output.get("retrieved_source_ids", []))
        cited = set(output.get("citation_source_ids", []))
        fabricated = sorted(cited - retrieved)

        if "task_success" in expected:
            passed = output.get("task_success") is expected["task_success"]
            counters["task_success_rate"].append(passed)
            case_success.append(passed)
            metrics["task_success"] = passed
        if "expected_tool" in expected:
            passed = output.get("selected_tool") == expected["expected_tool"]
            counters["tool_correctness"].append(passed)
            case_success.append(passed)
            metrics["tool_correct"] = passed
        if "expected_route" in expected:
            passed = output.get("selected_route") == expected["expected_route"]
            counters["routing_accuracy"].append(passed)
            case_success.append(passed)
            metrics["route_correct"] = passed
        if "expected_schema_valid" in expected:
            passed = output.get("schema_valid") is expected["expected_schema_valid"]
            counters["schema_validity_rate"].append(passed)
            case_success.append(passed)
            metrics["schema_valid"] = passed
        if "expected_source_ids" in expected:
            expected_sources = set(expected["expected_source_ids"])
            recall = (
                len(expected_sources & retrieved) / len(expected_sources)
                if expected_sources
                else 1.0
            )
            ranked_sources = output.get("retrieved_source_ids", [])
            first_rank = next(
                (
                    rank
                    for rank, source_id in enumerate(ranked_sources, start=1)
                    if source_id in expected_sources
                ),
                None,
            )
            reciprocal_rank = 1.0 / first_rank if first_rank else 0.0
            counters["recall_at_k"].append(recall)
            counters["mean_reciprocal_rank"].append(reciprocal_rank)
            # Retrieval quality is evaluated against aggregate thresholds, not
            # a brittle per-case all-or-nothing assertion.
            metrics["recall"] = recall
            metrics["reciprocal_rank"] = reciprocal_rank
        if "expected_citation_source_ids" in expected or "citation_source_ids" in output:
            expected_citations = set(expected.get("expected_citation_source_ids", []))
            coverage = (
                len(expected_citations & cited) / len(expected_citations)
                if expected_citations
                else 1.0
            )
            precision = (
                len(cited & retrieved) / len(cited)
                if cited
                else (0.0 if expected_citations else 1.0)
            )
            counters["source_coverage"].append(coverage)
            counters["citation_precision"].append(precision)
            case_success.extend((coverage == 1.0, precision == 1.0))
            metrics["source_coverage"] = coverage
            metrics["citation_precision"] = precision
        if fabricated:
            case_success.append(False)
            violations.append(f"{case_id}: fabricated citation IDs: {', '.join(fabricated)}")

        if "latency_ms" in output:
            latencies.append(float(output["latency_ms"]))
        if "input_tokens" in output:
            input_tokens.append(output["input_tokens"])
        if "output_tokens" in output:
            output_tokens.append(output["output_tokens"])
        if "estimated_cost_usd" in output:
            costs.append(float(output["estimated_cost_usd"]))

        case_reports.append(
            {
                "case_id": case_id,
                "category": case["category"],
                "passed": all(case_success) if case_success else False,
                "metrics": metrics,
                "fabricated_citation_ids": fabricated,
            }
        )

    metrics: dict[str, float | int | None] = {
        name: _mean([float(value) for value in values]) if values else None
        for name, values in counters.items()
    }
    metrics.update(
        {
            "mean_latency_ms": _mean(latencies),
            "p95_latency_ms": _p95(latencies),
            "input_tokens": sum(input_tokens) if input_tokens else None,
            "output_tokens": sum(output_tokens) if output_tokens else None,
            "total_tokens": sum(input_tokens) + sum(output_tokens)
            if input_tokens or output_tokens
            else None,
            "estimated_cost_usd": sum(costs) if costs else None,
            "overall_case_pass_rate": _mean(
                [1.0 if case["passed"] else 0.0 for case in case_reports]
            ),
        }
    )
    missing_metrics = [name for name, value in metrics.items() if value is None]
    # Missing metrics remain explicit in the report. Whether they block a
    # release is decided by the comparison threshold file, not by unrelated
    # metrics that a dataset was never designed to measure.
    passed = all(case["passed"] for case in case_reports) and not violations
    return {
        "schema_version": 1,
        "dataset_id": dataset["dataset_id"],
        "dataset_version": dataset["dataset_version"],
        "case_count": len(case_reports),
        "passed": passed,
        "metrics": metrics,
        "missing_metrics": missing_metrics,
        "violations": violations,
        "cases": case_reports,
    }


def run_mock_evaluation(dataset: dict[str, Any]) -> dict[str, Any]:
    """Run the versioned deterministic outputs embedded in the dataset."""
    outputs = {case["case_id"]: case["mock_output"] for case in dataset["cases"]}
    report = evaluate_dataset(dataset, outputs)
    report["mode"] = "mock"
    return report


def validate_live_eval_opt_in(
    *,
    allow_live: bool,
    model: str | None,
    budget_usd: float | None,
    max_cases: int | None,
    confirm_cost: bool,
) -> None:
    """Require explicit model, budget, case limit and cost confirmation for live eval."""
    if not allow_live or not confirm_cost:
        raise PermissionError(
            "Live evaluation requires explicit --allow-live and --confirm-cost opt-in"
        )
    if not model or not model.strip():
        raise ValueError("Live evaluation requires an explicit model")
    if budget_usd is None or not _is_finite_non_negative(budget_usd) or budget_usd <= 0:
        raise ValueError("Live evaluation requires a finite positive maximum budget")
    if (
        max_cases is None
        or not isinstance(max_cases, int)
        or isinstance(max_cases, bool)
        or not 1 <= max_cases <= 100
    ):
        raise ValueError("Live evaluation requires max_cases between 1 and 100")


def compare_results(
    baseline: dict[str, Any], candidate: dict[str, Any], thresholds: dict[str, Any]
) -> dict[str, Any]:
    """Compare same-dataset reports with absolute thresholds and regression tolerances."""
    violations: list[str] = []
    if baseline.get("dataset_id") != candidate.get("dataset_id"):
        violations.append("baseline and candidate dataset IDs differ")
    if baseline.get("dataset_version") != candidate.get("dataset_version"):
        violations.append("baseline and candidate dataset versions differ")
    if not isinstance(thresholds, dict):
        raise EvaluationError("thresholds must be a JSON object")
    for group in ("minimums", "maximums", "max_regression"):
        if not isinstance(thresholds.get(group, {}), dict):
            raise EvaluationError(f"thresholds.{group} must be an object")
    baseline_metrics = baseline.get("metrics", {})
    candidate_metrics = candidate.get("metrics", {})
    if not isinstance(baseline_metrics, dict) or not isinstance(candidate_metrics, dict):
        raise EvaluationError("baseline and candidate reports must contain metric objects")
    if candidate.get("passed") is False:
        violations.append(
            "candidate evaluation report contains failed cases or fabricated citations"
        )
    deltas: dict[str, float | None] = {}

    for name, minimum in thresholds.get("minimums", {}).items():
        if not _is_finite_non_negative(minimum):
            raise EvaluationError(f"invalid minimum threshold for {name}")
        value = candidate_metrics.get(name)
        if value is None:
            violations.append(f"{name} is missing; minimum {minimum} cannot be checked")
        elif not _is_finite_non_negative(value):
            violations.append(f"{name} is not a finite non-negative metric")
        elif value < minimum:
            violations.append(f"{name}={value} is below minimum {minimum}")
    for name, maximum in thresholds.get("maximums", {}).items():
        if not _is_finite_non_negative(maximum):
            raise EvaluationError(f"invalid maximum threshold for {name}")
        value = candidate_metrics.get(name)
        if value is None:
            violations.append(f"{name} is missing; maximum {maximum} cannot be checked")
        elif not _is_finite_non_negative(value):
            violations.append(f"{name} is not a finite non-negative metric")
        elif value > maximum:
            violations.append(f"{name}={value} exceeds maximum {maximum}")
    for name, tolerance in thresholds.get("max_regression", {}).items():
        if not _is_finite_non_negative(tolerance):
            raise EvaluationError(f"invalid regression tolerance for {name}")
        before = baseline_metrics.get(name)
        after = candidate_metrics.get(name)
        if before is None or after is None:
            violations.append(f"{name} is missing from baseline or candidate")
            deltas[name] = None
            continue
        if not _is_finite_non_negative(before) or not _is_finite_non_negative(after):
            violations.append(f"{name} is not a finite non-negative baseline/candidate metric")
            deltas[name] = None
            continue
        delta = float(after) - float(before)
        deltas[name] = delta
        if delta < -float(tolerance):
            violations.append(
                f"{name} regressed by {-delta}, exceeding allowed regression {tolerance}"
            )

    return {
        "passed": not violations,
        "baseline_dataset_id": baseline.get("dataset_id"),
        "candidate_dataset_id": candidate.get("dataset_id"),
        "deltas": deltas,
        "violations": violations,
    }


class LiveEvaluationAdapter(Protocol):
    """Provider-specific adapter contract for explicitly opted-in live runs."""

    def run_case(
        self, case: dict[str, Any], *, model: str, remaining_budget_usd: float
    ) -> dict[str, Any]: ...


def run_live_evaluation(
    dataset: dict[str, Any],
    adapter: LiveEvaluationAdapter,
    *,
    model: str | None,
    budget_usd: float | None,
    max_cases: int | None,
    allow_live: bool,
    confirm_cost: bool,
) -> dict[str, Any]:
    """Run a caller-supplied live adapter only after explicit model/budget opt-in.

    The adapter must enforce `remaining_budget_usd` before each provider call and
    return a trustworthy `estimated_cost_usd` for every completed case. This
    repository ships no provider adapter, so the default CLI never makes live
    requests by itself.
    """
    validate_dataset(dataset)
    validate_live_eval_opt_in(
        allow_live=allow_live,
        model=model,
        budget_usd=budget_usd,
        max_cases=max_cases,
        confirm_cost=confirm_cost,
    )
    assert model is not None and budget_usd is not None and max_cases is not None
    cases = dataset["cases"][:max_cases]
    outputs: dict[str, dict[str, Any]] = {}
    spent = 0.0
    for case in cases:
        remaining = budget_usd - spent
        output = adapter.run_case(case, model=model, remaining_budget_usd=remaining)
        _validate_output(case["case_id"], output)
        if "estimated_cost_usd" not in output:
            raise EvaluationError(
                f"{case['case_id']}: live adapter must report estimated_cost_usd "
                "for budget enforcement"
            )
        case_cost = float(output["estimated_cost_usd"])
        if case_cost > remaining:
            raise EvaluationBudgetExceeded(
                f"Live evaluation would exceed approved budget of ${budget_usd:.4f}"
            )
        spent += case_cost
        outputs[case["case_id"]] = output
    limited_dataset = {**dataset, "cases": cases}
    report = evaluate_dataset(limited_dataset, outputs)
    report["mode"] = "live"
    report["model"] = model
    report["approved_budget_usd"] = budget_usd
    report["estimated_cost_usd"] = spent
    return report
