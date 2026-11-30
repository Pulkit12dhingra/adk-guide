"""Structural checks for committed, clean notebook examples."""

import json
from pathlib import Path


def test_committed_notebooks_are_valid_and_have_no_saved_outputs() -> None:
    notebook_dir = Path(__file__).resolve().parents[1] / "notebook_examples"
    paths = sorted(notebook_dir.glob("*.ipynb"))
    assert paths
    for notebook_path in paths:
        notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
        assert notebook["nbformat"] == 4
        assert notebook["nbformat_minor"] >= 4
        cells = notebook["cells"]
        assert cells
        code_cells = [cell for cell in cells if cell["cell_type"] == "code"]
        assert code_cells
        assert all(cell["execution_count"] is None for cell in code_cells)
        assert all(cell["outputs"] == [] for cell in code_cells)
