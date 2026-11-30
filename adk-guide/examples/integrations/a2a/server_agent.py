"""Expose an ADK agent as an A2A 1.x-compatible server.

Run locally after configuring a model key or Vertex AI credentials:
    uv sync --locked --group dev --extra a2a
    uv run python examples/integrations/a2a/server_agent.py

The demo binds only to localhost. Production deployments need TLS, an
explicit authentication scheme, durable task storage and operational limits.
"""

import os

import uvicorn
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.agents import Agent
from google.adk.tools import FunctionTool


def add_numbers(left: float, right: float) -> dict[str, float]:
    """Add two numbers and return the result as structured data."""
    return {"left": left, "right": right, "sum": left + right}


root_agent = Agent(
    name="remote_calculator",
    model=os.getenv("ADK_MODEL", "gemini-2.5-flash"),
    instruction=(
        "You are a calculator agent. Use the add_numbers tool for addition. "
        "Return the numeric result and do not invent tool outputs."
    ),
    description="A small calculator agent exposed through the A2A protocol.",
    tools=[FunctionTool(add_numbers)],
)

a2a_app = to_a2a(
    root_agent,
    host="127.0.0.1",
    port=8001,
)


if __name__ == "__main__":
    uvicorn.run(a2a_app, host="127.0.0.1", port=8001, log_level="info")
