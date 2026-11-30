"""Tests for the example manifest validator."""

import json
from pathlib import Path

from scripts.validate_examples import validate_manifest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = PROJECT_ROOT / "examples" / "manifest.json"


def _write_fixture_project(tmp_path: Path, source: str = "print('safe')\n") -> Path:
    (tmp_path / ".env.example").write_text("GOOGLE_API_KEY=\n", encoding="utf-8")
    (tmp_path / "sample.py").write_text(source, encoding="utf-8")
    manifest = {
        "schema_version": 1,
        "examples": [
            {
                "id": "sample",
                "path": "sample.py",
                "language": "python",
                "status": "ready-for-behavioural-tests",
                "prerequisites": ["Python >=3.11"],
                "environment": ["GOOGLE_API_KEY"],
                "run": "python sample.py",
                "validation": "python_compile",
            }
        ],
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_repository_example_manifest_is_valid() -> None:
    assert validate_manifest(PROJECT_ROOT, MANIFEST_PATH) == []


def test_validator_parses_but_never_executes_example_code(tmp_path: Path) -> None:
    manifest = _write_fixture_project(tmp_path, "raise RuntimeError('must not execute')\n")
    assert validate_manifest(tmp_path, manifest) == []


def test_missing_example_path_is_reported(tmp_path: Path) -> None:
    manifest = _write_fixture_project(tmp_path)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["examples"][0]["path"] = "missing.py"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    errors = validate_manifest(tmp_path, manifest)
    assert any("example file does not exist" in error for error in errors)


def test_duplicate_example_ids_are_rejected(tmp_path: Path) -> None:
    manifest = _write_fixture_project(tmp_path)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["examples"].append(dict(data["examples"][0]))
    manifest.write_text(json.dumps(data), encoding="utf-8")
    assert any("duplicate id" in error for error in validate_manifest(tmp_path, manifest))


def test_invalid_language_is_rejected(tmp_path: Path) -> None:
    manifest = _write_fixture_project(tmp_path)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["examples"][0]["language"] = "brainfuck"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    assert any("invalid language" in error for error in validate_manifest(tmp_path, manifest))


def test_undeclared_environment_variable_is_rejected(tmp_path: Path) -> None:
    source = 'import os\nprint(os.environ["UNDECLARED_TOKEN"])\n'
    manifest = _write_fixture_project(tmp_path, source)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["examples"][0]["environment"] = []
    manifest.write_text(json.dumps(data), encoding="utf-8")
    errors = validate_manifest(tmp_path, manifest)
    assert any("environment variables not declared" in error for error in errors)


def test_path_traversal_is_rejected(tmp_path: Path) -> None:
    manifest = _write_fixture_project(tmp_path)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["examples"][0]["path"] = "../outside.py"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    errors = validate_manifest(tmp_path, manifest)
    assert any("path escapes project root" in error for error in errors)


def test_invalid_python_syntax_is_reported(tmp_path: Path) -> None:
    manifest = _write_fixture_project(tmp_path, "def broken(:\n    pass\n")
    errors = validate_manifest(tmp_path, manifest)
    assert any("Python syntax validation failed" in error for error in errors)


def test_declared_environment_variables_must_exist_in_env_example(tmp_path: Path) -> None:
    manifest = _write_fixture_project(tmp_path)
    (tmp_path / ".env.example").write_text("# no variables declared\n", encoding="utf-8")
    errors = validate_manifest(tmp_path, manifest)
    assert any("variables missing from .env.example" in error for error in errors)


def test_blocked_example_cannot_claim_a_run_command(tmp_path: Path) -> None:
    manifest = _write_fixture_project(tmp_path)
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["examples"][0]["status"] = "blocked"
    manifest.write_text(json.dumps(data), encoding="utf-8")
    errors = validate_manifest(tmp_path, manifest)
    assert any("blocked examples must set 'run' to null" in error for error in errors)
