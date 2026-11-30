"""Consume a remote ADK agent through the current A2A client integration.

Start the local A2A server in another terminal first:
    uv run python examples/integrations/a2a/server_agent.py

Then run this client after configuring model credentials:
    uv run python examples/integrations/a2a/client_agent.py
"""

import asyncio
import os

from google.adk.agents import Agent
from google.adk.agents.remote_a2a_agent import AGENT_CARD_WELL_KNOWN_PATH, RemoteA2aAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

AGENT_CARD_URL = os.getenv(
    "A2A_AGENT_CARD_URL",
    f"http://127.0.0.1:8001{AGENT_CARD_WELL_KNOWN_PATH}",
)

remote_calculator = RemoteA2aAgent(
    name="remote_calculator",
    description="Delegates arithmetic tasks to the remote calculator agent.",
    agent_card=AGENT_CARD_URL,
    use_legacy=False,
    timeout=60,
    mode="task",
)

root_agent = Agent(
    name="a2a_coordinator",
    model=os.getenv("ADK_MODEL", "gemini-2.5-flash"),
    instruction=(
        "You coordinate work with a remote calculator agent. Delegate arithmetic "
        "requests to remote_calculator and clearly report the returned result."
    ),
    description="An ADK coordinator that calls a remote A2A agent.",
    sub_agents=[remote_calculator],
)


async def main() -> None:
    if (
        not os.getenv("GOOGLE_API_KEY")
        and os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() != "true"
    ):
        raise SystemExit("Set GOOGLE_API_KEY or configure Vertex AI authentication before running.")
    session_service = InMemorySessionService()
    session = await session_service.create_session(
        app_name="a2a_client_example",
        user_id="example-user",
    )
    runner = Runner(
        agent=root_agent,
        app_name="a2a_client_example",
        session_service=session_service,
    )
    request = types.Content(
        role="user",
        parts=[types.Part(text="Ask the remote calculator to add 125.5 and 74.5.")],
    )
    async for event in runner.run_async(
        user_id="example-user",
        session_id=session.id,
        new_message=request,
    ):
        if event.is_final_response() and event.content and event.content.parts:
            print("".join(part.text or "" for part in event.content.parts))


if __name__ == "__main__":
    asyncio.run(main())
