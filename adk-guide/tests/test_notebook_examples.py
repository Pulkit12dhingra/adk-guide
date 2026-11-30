"""Structural checks for committed, clean notebook examples."""

import json
from pathlib import Path


def test_grounded_rag_notebook_is_valid_json_and_has_no_saved_outputs() -> None:
    notebook_path = Path(__file__).resolve().parents[1] / "notebook_examples/07_grounded_rag.ipynb"
    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    assert notebook["nbformat"] == 4
    assert notebook["nbformat_minor"] >= 4
    cells = notebook["cells"]
    assert len(cells) >= 10
    code_cells = [cell for cell in cells if cell["cell_type"] == "code"]
    assert code_cells
    assert all(cell["execution_count"] is None for cell in code_cells)
    assert all(cell["outputs"] == [] for cell in code_cells)
    assert any("SQLiteFTSRetriever" in "".join(cell["source"]) for cell in code_cells)
