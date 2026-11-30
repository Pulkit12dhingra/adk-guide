"""Blog 01 MCP example, updated for MCP Python SDK 2.x and ADK 2.x.

This entry point delegates to the current read-only filesystem MCP example.
See examples/integrations/mcp/ for the server, client, remote HTTP factory and
security constraints.

Run from the adk-guide project directory:
    uv sync --locked --group dev --extra mcp
    MCP_WORKSPACE=./workspace PYTHONPATH=. uv run python \
        blog_01_initial_launch_multi_agent/05_mcp_tool_agent.py
"""

import asyncio

from examples.integrations.mcp.client_agent import main

if __name__ == "__main__":
    asyncio.run(main())
