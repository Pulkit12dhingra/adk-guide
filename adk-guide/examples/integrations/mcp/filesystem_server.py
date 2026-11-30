"""Read-only local filesystem MCP server using the MCP Python SDK 2.x.

Run with:
    MCP_WORKSPACE=./workspace uv run --extra mcp python \
        examples/integrations/mcp/filesystem_server.py

The server exposes only list_files and read_text_file, both constrained to the
configured workspace root. It never writes or deletes files.
"""

import os
from pathlib import Path

from mcp.server.mcpserver import MCPServer

WORKSPACE_ROOT = Path(os.getenv("MCP_WORKSPACE", "./workspace")).resolve()
MAX_FILE_BYTES = 1_000_000
MAX_OUTPUT_CHARS = 8_000

server = MCPServer(
    name="adk-guide-readonly-filesystem",
    title="Read-only workspace filesystem",
    description="Lists and reads text files inside one configured workspace directory.",
    version="1.0.0",
    instructions=(
        "Only access files inside the configured workspace root. This server is read-only."
    ),
)


def resolve_workspace_path(relative_path: str) -> Path:
    """Resolve a relative path and reject absolute paths and traversal."""
    candidate_input = Path(relative_path)
    if candidate_input.is_absolute():
        raise ValueError("Absolute paths are not allowed")
    candidate = (WORKSPACE_ROOT / candidate_input).resolve()
    if candidate != WORKSPACE_ROOT and WORKSPACE_ROOT not in candidate.parents:
        raise ValueError("Path escapes the configured workspace")
    return candidate


@server.tool()
def list_files(relative_path: str = ".", max_entries: int = 50) -> list[str]:
    """List file and directory names in a workspace subdirectory.

    Args:
        relative_path: Relative directory path inside the configured workspace.
        max_entries: Maximum number of names to return, from 1 through 100.

    Returns:
        Sorted relative names. The tool never follows paths outside the workspace.
    """
    if not 1 <= max_entries <= 100:
        raise ValueError("max_entries must be between 1 and 100")
    directory = resolve_workspace_path(relative_path)
    if not directory.is_dir():
        raise ValueError("The requested workspace path is not a directory")
    names = sorted(item.name for item in directory.iterdir())
    return names[:max_entries]


@server.tool()
def read_text_file(relative_path: str, max_chars: int = 4_000) -> str:
    """Read a bounded UTF-8 text file from the configured workspace.

    Args:
        relative_path: Relative file path inside the configured workspace.
        max_chars: Maximum number of characters returned, from 1 through 8000.

    Returns:
        Text contents, truncated at the requested maximum.
    """
    if not 1 <= max_chars <= MAX_OUTPUT_CHARS:
        raise ValueError(f"max_chars must be between 1 and {MAX_OUTPUT_CHARS}")
    file_path = resolve_workspace_path(relative_path)
    if not file_path.is_file():
        raise ValueError("The requested workspace path is not a file")
    if file_path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError("File exceeds the 1 MB read limit")
    try:
        content = file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("Only UTF-8 text files are supported") from exc
    return content[:max_chars]


if __name__ == "__main__":
    server.run(transport="stdio")
