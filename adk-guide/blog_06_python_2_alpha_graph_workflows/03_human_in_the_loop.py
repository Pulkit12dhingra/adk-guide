"""End-to-end ADK tool confirmation with a host-owned approval decision.

This local CLI demonstrates the ADK pause/resume protocol. The reviewer ID
entered here is illustrative, not authenticated. A production host must derive
the reviewer principal from authenticated middleware and protect the approval
transport. The tool itself is a harmless fixture and does not access a database.

Run from the adk-guide directory after setting model credentials:
    uv run python blog_06_python_2_alpha_graph_workflows/03_human_in_the_loop.py
"""

import asyncio
import json
import os

from google.adk import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import FunctionTool
from google.genai import types

from examples.workflows.human_approval import (
    ApprovalDecision,
    ApprovalRequest,
    run_with_approval,
)


def delete_record(record_id: str) -> dict[str, str]:
    """Delete a demo record after an independent host reviewer approves it.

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
    description="Demonstrates ADK's host-resolved tool confirmation lifecycle.",
    tools=[confirmed_delete_tool],
)


def review_in_terminal(request: ApprovalRequest) -> ApprovalDecision:
    """Collect a local demonstration decision from a distinct reviewer ID."""
    print("\nApproval required")
    print(f"Tool: {request.tool_name}")
    print(f"Arguments: {json.dumps(request.arguments, sort_keys=True)}")
    print(f"Reason: {request.hint}")
    reviewer_id = input("Reviewer ID (must differ from requester): ").strip()
    answer = input("Approve this exact action? Type 'yes' to approve: ").strip().lower()
    return ApprovalDecision(
        reviewer_id=reviewer_id,
        approved=answer == "yes",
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
        user_id="requesting-user",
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
    try:
        events = await run_with_approval(
            runner,
            user_id=session.user_id,
            session_id=session.id,
            message=message,
            reviewer=review_in_terminal,
        )
        for event in events:
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if part.text:
                        print(part.text)
    finally:
        await runner.close()


if __name__ == "__main__":
    asyncio.run(main())
