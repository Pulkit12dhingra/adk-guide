#!/usr/bin/env python3
"""Validate the example catalogue without executing example code."""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Any

LANGUAGES = {"python", "go", "typescript", "java"}
STATUSES = {"ready-for-behavioural-tests", "needs-migration", "optional", "partial", "blocked"}
VALIDATION_MODES = {"python_compile", "deferred"}
ENV_PATTERNS = (
    re.compile(r"os\.getenv\(\s*['\"]([A-Z][A-Z0-9_]*)['\"]"),
    re.compile(r"os\.environ(?:\.get)?\(\s*['\"]([A-Z][A-Z0-9_]*)['\"]"),
    re.compile(r"os\.environ\[\s*['\"]([A-Z][A-Z0-9_]*)['\"]\s*\]"),
    re.compile(r"process\.env\.([A-Z][A-Z0-9_]*)"),
    re.compile(r"process\.env\[\s*['\"]([A-Z][A-Z0-9_]*)['\"]\s*\]"),
    re.compile(r"os\.Getenv\(\s*['\"]([A-Z][A-Z0-9_]*)['\"]\s*\)"),
    re.compile(r"System\.getenv\(\s*['\"]([A-Z][A-Z0-9_]*)['\"]\s*\)"),
)
ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")


def _load_dotenv_names(path: Path) -> set[str]:
    names: set[str] = set()
    if not path.exists():
        return names
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            names.add(stripped.split("=", 1)[0].strip())
    return names


def _used_environment_variables(path: Path) -> set[str]:
    if path.suffix not in {".py", ".ts", ".go", ".java"}:
        return set()
    source = path.read_text(encoding="utf-8")
    return {name for pattern in ENV_PATTERNS for name in pattern.findall(source)}


def validate_manifest(project_root: Path, manifest_path: Path) -> list[str]:
    """Return actionable validation errors; never import or execute sample files."""
    errors: list[str] = []
    try:
        data: Any = json.loads(manifest_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return [f"Manifest not found: {manifest_path}"]
    except json.JSONDecodeError as exc:
        return [
            f"Invalid JSON in {manifest_path}: line {exc.lineno}, column {exc.colno}: {exc.msg}"
        ]

    if not isinstance(data, dict) or data.get("schema_version") != 1:
        return ["Manifest must be a JSON object with schema_version: 1"]
    entries = data.get("examples")
    if not isinstance(entries, list) or not entries:
        return ["Manifest field 'examples' must be a non-empty array"]

    dotenv_names = _load_dotenv_names(project_root / ".env.example")
    seen_ids: set[str] = set()
    for index, entry in enumerate(entries):
        prefix = f"examples[{index}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix}: expected an object")
            continue

        example_id = entry.get("id")
        if not isinstance(example_id, str) or not example_id.strip():
            errors.append(f"{prefix}: 'id' must be a non-empty string")
        elif example_id in seen_ids:
            errors.append(f"{prefix} ({example_id}): duplicate id")
        else:
            seen_ids.add(example_id)

        language = entry.get("language")
        if language not in LANGUAGES:
            errors.append(
                f"{prefix} ({example_id}): invalid language {language!r}; "
                f"expected one of {sorted(LANGUAGES)}"
            )

        status = entry.get("status")
        if status not in STATUSES:
            errors.append(f"{prefix} ({example_id}): invalid status {status!r}")

        mode = entry.get("validation")
        if mode not in VALIDATION_MODES:
            errors.append(f"{prefix} ({example_id}): invalid validation mode {mode!r}")

        relative_path = entry.get("path")
        if not isinstance(relative_path, str) or not relative_path.strip():
            errors.append(f"{prefix} ({example_id}): 'path' must be a non-empty string")
            continue
        target = (project_root / relative_path).resolve()
        if not target.is_relative_to(project_root.resolve()):
            errors.append(f"{prefix} ({example_id}): path escapes project root: {relative_path}")
            continue
        if not target.is_file():
            errors.append(f"{prefix} ({example_id}): example file does not exist: {relative_path}")
            continue

        prerequisites = entry.get("prerequisites")
        if not isinstance(prerequisites, list) or not all(
            isinstance(item, str) for item in prerequisites
        ):
            errors.append(f"{prefix} ({example_id}): 'prerequisites' must be an array of strings")

        environment = entry.get("environment")
        if not isinstance(environment, list) or not all(
            isinstance(item, str) and ENV_NAME.fullmatch(item) for item in environment
        ):
            errors.append(
                f"{prefix} ({example_id}): 'environment' must contain valid "
                "environment variable names"
            )
            environment = []
        else:
            missing_dotenv = set(environment) - dotenv_names
            if missing_dotenv:
                errors.append(
                    f"{prefix} ({example_id}): variables missing from .env.example: "
                    f"{sorted(missing_dotenv)}"
                )

        used_environment = _used_environment_variables(target)
        undeclared = used_environment - set(environment)
        if undeclared:
            errors.append(
                f"{prefix} ({example_id}): environment variables not declared in manifest: "
                f"{sorted(undeclared)}"
            )

        run_command = entry.get("run")
        if status == "blocked":
            if run_command is not None:
                errors.append(f"{prefix} ({example_id}): blocked examples must set 'run' to null")
        elif not isinstance(run_command, str) or not run_command.strip():
            errors.append(
                f"{prefix} ({example_id}): runnable examples need a non-empty 'run' command"
            )

        if mode == "python_compile":
            if language != "python" or target.suffix != ".py":
                errors.append(f"{prefix} ({example_id}): python_compile requires a Python .py file")
            else:
                try:
                    ast.parse(target.read_text(encoding="utf-8"), filename=relative_path)
                except (SyntaxError, UnicodeDecodeError) as exc:
                    errors.append(
                        f"{prefix} ({example_id}): Python syntax validation failed: {exc}"
                    )

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("examples/manifest.json"))
    args = parser.parse_args(argv)
    project_root = Path(__file__).resolve().parents[1]
    manifest_path = args.manifest if args.manifest.is_absolute() else project_root / args.manifest
    errors = validate_manifest(project_root, manifest_path)
    if errors:
        print("Example validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    python_count = sum(entry["validation"] == "python_compile" for entry in data["examples"])
    print(
        f"Validated {len(data['examples'])} examples; "
        f"{python_count} Python files syntax-checked. No examples were executed."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
