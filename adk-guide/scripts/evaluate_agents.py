#!/usr/bin/env python3
"""Run deterministic ADK evaluation fixtures or compare machine-readable reports."""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path
from typing import Any

from evaluation.runner import (
    compare_results,
    load_dataset,
    run_live_evaluation,
    run_mock_evaluation,
    validate_live_eval_opt_in,
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "evaluation" / "datasets" / "adk_core_v1.json"
DEFAULT_THRESHOLDS = ROOT / "evaluation" / "thresholds.json"
DEFAULT_RESULTS = ROOT / "evaluation" / "results"


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Unable to read JSON file {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"JSON file must contain an object: {path}")
    return data


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def _load_adapter(specification: str, args: argparse.Namespace) -> Any:
    if ":" not in specification:
        raise ValueError("--adapter must use module.path:factory_name syntax")
    module_name, factory_name = specification.split(":", 1)
    if not module_name or not factory_name:
        raise ValueError("--adapter must use module.path:factory_name syntax")
    module = importlib.import_module(module_name)
    factory = getattr(module, factory_name, None)
    if not callable(factory):
        raise ValueError(f"Adapter factory is not callable: {specification}")
    return factory(args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    mock = commands.add_parser("mock", help="run deterministic, credential-free fixture evaluation")
    mock.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    mock.add_argument("--output", type=Path, default=DEFAULT_RESULTS / "latest_mock.json")

    compare = commands.add_parser("compare", help="compare baseline and candidate reports")
    compare.add_argument("baseline", type=Path)
    compare.add_argument("candidate", type=Path)
    compare.add_argument("--thresholds", type=Path, default=DEFAULT_THRESHOLDS)
    compare.add_argument("--output", type=Path, default=DEFAULT_RESULTS / "latest_comparison.json")

    live = commands.add_parser(
        "live", help="run an explicitly budgeted, caller-supplied live adapter"
    )
    live.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    live.add_argument("--model", required=True)
    live.add_argument("--budget-usd", required=True, type=float)
    live.add_argument("--max-cases", required=True, type=int)
    live.add_argument("--allow-live", action="store_true")
    live.add_argument("--confirm-cost", action="store_true")
    live.add_argument("--adapter", required=True, help="Python factory as module.path:factory_name")
    live.add_argument("--output", type=Path, default=DEFAULT_RESULTS / "latest_live.json")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "mock":
            report = run_mock_evaluation(load_dataset(args.dataset))
            _write_json(args.output, report)
            print(
                json.dumps(
                    {
                        "passed": report["passed"],
                        "metrics": report["metrics"],
                        "output": str(args.output),
                    },
                    indent=2,
                )
            )
            return 0 if report["passed"] else 1

        if args.command == "compare":
            result = compare_results(
                _read_json(args.baseline),
                _read_json(args.candidate),
                _read_json(args.thresholds),
            )
            _write_json(args.output, result)
            print(json.dumps({**result, "output": str(args.output)}, indent=2))
            return 0 if result["passed"] else 1

        validate_live_eval_opt_in(
            allow_live=args.allow_live,
            model=args.model,
            budget_usd=args.budget_usd,
            max_cases=args.max_cases,
            confirm_cost=args.confirm_cost,
        )
        dataset = load_dataset(args.dataset)
        adapter = _load_adapter(args.adapter, args)
        report = run_live_evaluation(
            dataset,
            adapter,
            model=args.model,
            budget_usd=args.budget_usd,
            max_cases=args.max_cases,
            allow_live=args.allow_live,
            confirm_cost=args.confirm_cost,
        )
        _write_json(args.output, report)
        print(
            json.dumps(
                {
                    "passed": report["passed"],
                    "estimated_cost_usd": report["estimated_cost_usd"],
                    "output": str(args.output),
                },
                indent=2,
            )
        )
        return 0 if report["passed"] else 1
    except (ValueError, PermissionError, RuntimeError, ImportError, AttributeError) as exc:
        print(f"Evaluation failed: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
