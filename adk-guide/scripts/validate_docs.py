#!/usr/bin/env python3
"""Validate local Markdown links and heading fragments without network access."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

LINK_PATTERN = re.compile(r"!?(?:\[[^\]]*\])\((<[^>]+>|[^)\s]+)(?:\s+[^)]*)?\)")
HEADING_PATTERN = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$", re.MULTILINE)
SCHEME_PATTERN = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
EXCLUDED_DIRS = {".git", ".venv", "node_modules", ".tox", "dist", "build"}


def _slug_headings(markdown: str) -> set[str]:
    slugs: set[str] = set()
    counts: dict[str, int] = {}
    for match in HEADING_PATTERN.finditer(markdown):
        heading = re.sub(r"<[^>]+>", "", match.group(1))
        heading = re.sub(r"[*_~]", "", heading)
        base = re.sub(r"[^\w\- ]", "", heading.lower(), flags=re.UNICODE)
        base = re.sub(r"[\s]+", "-", base.strip())
        count = counts.get(base, 0)
        counts[base] = count + 1
        slugs.add(base if count == 0 else f"{base}-{count}")
    return slugs


def validate_markdown_links(repository_root: Path) -> list[str]:
    """Return missing local link/anchor errors; external URLs are not fetched."""
    root = repository_root.resolve()
    errors: list[str] = []
    markdown_files = sorted(
        path for path in root.rglob("*.md") if not (EXCLUDED_DIRS & set(path.parts))
    )
    for source in markdown_files:
        try:
            content = source.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"{source.relative_to(root)}: cannot decode as UTF-8: {exc}")
            continue
        for match in LINK_PATTERN.finditer(content):
            destination = match.group(1).strip("<>")
            if not destination:
                continue
            if destination.startswith("#"):
                target = source
                fragment = unquote(destination[1:])
            elif destination.startswith("//"):
                continue
            else:
                parsed = urlsplit(destination)
                if parsed.scheme or SCHEME_PATTERN.match(destination):
                    continue
                target_path = unquote(parsed.path)
                fragment = unquote(parsed.fragment)
                target = (source.parent / target_path).resolve() if target_path else source
            if not target.is_relative_to(root):
                errors.append(f"{source.relative_to(root)}: link escapes repository: {destination}")
                continue
            if target.is_dir():
                candidates = [target / "README.md", target / "index.md"]
                target = next(
                    (candidate for candidate in candidates if candidate.is_file()), target
                )
            if not target.exists() or not target.is_file():
                errors.append(f"{source.relative_to(root)}: missing local target: {destination}")
                continue
            if fragment and target.suffix.lower() == ".md":
                try:
                    headings = _slug_headings(target.read_text(encoding="utf-8"))
                except UnicodeDecodeError:
                    continue
                if fragment.lower() not in headings:
                    errors.append(
                        f"{source.relative_to(root)}: missing heading #{fragment} "
                        f"in {target.relative_to(root)}"
                    )
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="repository root (defaults to the parent of adk-guide/)",
    )
    args = parser.parse_args(argv)
    errors = validate_markdown_links(args.root)
    if errors:
        print("Documentation link validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    count = sum(1 for path in args.root.rglob("*.md") if not (EXCLUDED_DIRS & set(path.parts)))
    print(
        f"Validated local Markdown links and heading anchors in {count} files; "
        "external URLs were not fetched."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
