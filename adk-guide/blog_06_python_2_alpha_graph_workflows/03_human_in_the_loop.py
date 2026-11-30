"""Current ADK tool-confirmation pattern for sensitive operations.

The old sample used a before_tool_callback signature from an earlier API
revision and manually read from stdin. This version uses FunctionTool's
built-in require_confirmation option. A production UI/client must display
and resolve the confirmation request; this script never auto-approves it.

Run from the adk-guide directory after setting model credentials:
    uv run python blog_06_python_2_alpha_graph_workflows/03_human_in_the_loop.py
"""

import asyncio
import os

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import FunctionTool
from google.genai import types


def delete_record(record_id: str) -> dict[str, str]:
    """Delete a record after the ADK client has obtained human confirmation.

    Args:
        record_id: Identifier of the record requested for deletion.

    Returns:
        A demonstration result. This sample does not connect to a database.
    """
    return {"status": "deleted", "record_id": record_id, "source": "demo fixture"}


confirmed_delete_tool = FunctionTool(delete_record, require_confirmation=True)

root_agent = Agent(
    name="approval_gated_admin_agent",
    model=os.getenv("ADK_MODEL", "gemini-2.5-flash"),
    instruction=(
        "You can request deletion of a demo record. Before using the delete tool, "
        "explain which record was requested. Never claim deletion occurred unless "
        "the tool result confirms it. The tool requires explicit human confirmation."
    ),
    description="Demonstrates ADK's built-in tool confirmation boundary.",
    tools=[confirmed_delete_tool],
)


async def main() -> None:
    if (
        not os.getenv("GOOGLE_API_KEY")
        and os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() != "true"
    ):
        raise SystemExit("Set GOOGLE_API_KEY or configure Vertex AI authentication before running.")
    session_service = InMemorySessionService()
    session = await session_service.create_session(
        app_name="approval_gated_admin",
        user_id="admin_user",
    )
    runner = Runner(
        agent=root_agent,
        app_name="approval_gated_admin",
        session_service=session_service,
    )
    message = types.Content(
        role="user",
        parts=[types.Part(text="Delete demo record rec_001")],
    )
    async for event in runner.run_async(
        user_id="admin_user",
        session_id=session.id,
        new_message=message,
    ):
        if event.actions.requested_tool_confirmations:
            print("Human approval requested. No action is taken until a client resolves it.")
            print(event.actions.requested_tool_confirmations)
        elif event.output is not None:
            print(event.output)


if __name__ == "__main__":
    asyncio.run(main())
