"""Optional local protocol tests for MCP 2.x and A2A 1.x integrations."""

import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("mcp")
pytest.importorskip("a2a")

from google.adk.agents import Agent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.sessions import InMemorySessionService
from google.adk.tools.tool_context import ToolContext
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from starlette.testclient import TestClient

from examples.integrations.a2a.client_agent import remote_calculator
from examples.integrations.a2a.client_agent import root_agent as a2a_client_agent
from examples.integrations.a2a.server_agent import a2a_app, add_numbers
from examples.integrations.a2a.server_agent import root_agent as a2a_server_agent
from examples.integrations.mcp import filesystem_server
from examples.integrations.mcp.client_agent import (
    PROJECT_ROOT,
    SERVER_SCRIPT,
    build_filesystem_agent,
    build_remote_mcp_toolset,
)


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "README.md").write_text("Local MCP workspace fixture.\n", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("ADK and MCP protocol example.\n", encoding="utf-8")
    monkeypatch.setattr(filesystem_server, "WORKSPACE_ROOT", tmp_path.resolve())
    return tmp_path


def test_filesystem_server_lists_only_workspace_entries(workspace: Path) -> None:
    assert filesystem_server.list_files(".") == ["README.md", "notes.txt"]


def test_filesystem_server_reads_bounded_utf8_text(workspace: Path) -> None:
    assert filesystem_server.read_text_file("README.md") == "Local MCP workspace fixture.\n"
    assert filesystem_server.read_text_file("README.md", max_chars=5) == "Local"


def test_filesystem_server_rejects_traversal_and_absolute_paths(workspace: Path) -> None:
    with pytest.raises(ValueError, match="escapes"):
        filesystem_server.resolve_workspace_path("../outside.txt")
    with pytest.raises(ValueError, match="Absolute paths"):
        filesystem_server.resolve_workspace_path(str(workspace / "README.md"))


def test_filesystem_server_rejects_oversized_or_invalid_limits(workspace: Path) -> None:
    with pytest.raises(ValueError, match="max_entries"):
        filesystem_server.list_files(".", max_entries=0)
    with pytest.raises(ValueError, match="max_chars"):
        filesystem_server.read_text_file("README.md", max_chars=0)


@pytest.mark.asyncio
async def test_mcp_toolset_connects_over_stdio_and_discovers_allowlisted_tools(
    workspace: Path,
) -> None:
    agent, toolset = build_filesystem_agent(workspace)
    try:
        tools = await toolset.get_tools()
        assert {tool.name for tool in tools} == {"list_files", "read_text_file"}
        session_service = InMemorySessionService()
        session = await session_service.create_session(app_name="mcp_test", user_id="tester")
        tool_context = ToolContext(
            InvocationContext(
                session_service=session_service,
                invocation_id="mcp-tool-test",
                session=session,
                agent=agent,
            )
        )
        list_tool = next(tool for tool in tools if tool.name == "list_files")
        read_tool = next(tool for tool in tools if tool.name == "read_text_file")
        listing = await list_tool.run_async(args={"relative_path": "."}, tool_context=tool_context)
        contents = await read_tool.run_async(
            args={"relative_path": "README.md"}, tool_context=tool_context
        )
        assert "README.md" in str(listing)
        assert "Local MCP workspace fixture" in str(contents)
    finally:
        await toolset.close()


def test_mcp_agent_uses_toolset_and_remote_factory_requires_https(workspace: Path) -> None:
    agent, toolset = build_filesystem_agent(workspace)
    assert isinstance(agent, Agent)
    assert toolset in agent.tools
    with pytest.raises(ValueError, match="HTTPS"):
        build_remote_mcp_toolset("http://remote.example/mcp")
    remote_toolset = build_remote_mcp_toolset("https://remote.example/mcp")
    assert remote_toolset is not None


def test_a2a_server_publishes_a_v1_agent_card() -> None:
    with TestClient(a2a_app) as client:
        response = client.get("/.well-known/agent-card.json")
    assert response.status_code == 200
    card = response.json()
    assert card["name"] == "remote_calculator"
    assert card["supportedInterfaces"][0]["protocolVersion"] == "1.0"
    assert any(skill["name"] == "add_numbers" for skill in card["skills"])


def test_a2a_client_uses_remote_agent_as_a_sub_agent() -> None:
    assert isinstance(a2a_server_agent, Agent)
    assert isinstance(a2a_client_agent, Agent)
    assert remote_calculator in a2a_client_agent.sub_agents
    assert remote_calculator.name == "remote_calculator"
    assert remote_calculator.mode == "task"


@pytest.mark.asyncio
async def test_mcp_stdio_client_invokes_read_only_tools(workspace: Path) -> None:
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER_SCRIPT)],
        cwd=str(PROJECT_ROOT),
        env={**os.environ, "MCP_WORKSPACE": str(workspace)},
    )
    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            listed = await session.call_tool("list_files", {"relative_path": "."})
            assert not listed.is_error
            assert "README.md" in str(listed.content)
            read = await session.call_tool("read_text_file", {"relative_path": "README.md"})
            assert not read.is_error
            assert "Local MCP workspace fixture." in str(read.content)
            denied = await session.call_tool("read_text_file", {"relative_path": "../outside.txt"})
            assert denied.is_error


def test_filesystem_server_rejects_symlinks_that_escape_workspace(
    workspace: Path, tmp_path: Path
) -> None:
    outside = tmp_path.parent / f"{tmp_path.name}-outside.txt"
    outside.write_text("not in workspace", encoding="utf-8")
    (workspace / "outside-link.txt").symlink_to(outside)
    with pytest.raises(ValueError, match="escapes"):
        filesystem_server.resolve_workspace_path("outside-link.txt")


def test_a2a_calculator_tool_returns_structured_result() -> None:
    assert add_numbers(125.5, 74.5) == {"left": 125.5, "right": 74.5, "sum": 200.0}
