"""Small synthetic ADK agent loaded by the containerized API server."""

from __future__ import annotations

import os

from google.adk.agents import Agent
from google.adk.tools import FunctionTool


def lookup_status(service: str) -> dict[str, str]:
    """Look up a synthetic service status.

    Args:
        service: Service name to look up.
    """
    fixture = {
        "catalog": {"service": "catalog", "status": "operational"},
        "payments": {"service": "payments", "status": "degraded"},
    }
    return fixture.get(service.casefold(), {"service": service, "status": "unknown"})


root_agent = Agent(
    name="deployment_health_agent",
    model=os.getenv("ADK_MODEL", "gemini-2.5-flash"),
    description="Answers questions about synthetic service status fixtures.",
    instruction=(
        "Use the service status lookup tool. The data is synthetic; "
        "do not invent live operational status."
    ),
    tools=[FunctionTool(lookup_status)],
)
