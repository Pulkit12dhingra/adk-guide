"""Tests for repository Markdown navigation validation."""

from pathlib import Path

from scripts.validate_docs import validate_markdown_links

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def test_repository_markdown_links_and_anchors_are_valid() -> None:
    assert validate_markdown_links(REPOSITORY_ROOT) == []


def test_missing_local_link_is_reported(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("[missing](docs/not-here.md)\n", encoding="utf-8")
    errors = validate_markdown_links(tmp_path)
    assert any("missing local target" in error for error in errors)


def test_missing_heading_anchor_is_reported(tmp_path: Path) -> None:
    (tmp_path / "target.md").write_text("# Existing heading\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("[missing anchor](target.md#not-there)\n", encoding="utf-8")
    errors = validate_markdown_links(tmp_path)
    assert any("missing heading #not-there" in error for error in errors)


def test_external_links_are_not_fetched_or_flagged(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("[external](https://example.com/docs)\n", encoding="utf-8")
    assert validate_markdown_links(tmp_path) == []
