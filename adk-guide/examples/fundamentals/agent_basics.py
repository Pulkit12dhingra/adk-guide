"""A minimal Google ADK 2.x agent with a credential-free import path.

Run with:
    uv run python examples/01_fundamentals/agent_basics.py

Set GOOGLE_API_KEY in the environment before running. Importing this module
constructs the agent but never makes a model request.
"""

import asyncio
import os

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

MODEL = os.getenv("ADK_MODEL", "gemini-2.5-flash")
APP_NAME = "adk_agent_basics"

root_agent = Agent(
    name="helpful_assistant",
    model=MODEL,
    instruction=(
        "You are a helpful, precise assistant. Answer the user's question directly. "
        "If information is uncertain, say so rather than inventing details."
    ),
    description="A minimal single-agent example using the current ADK Agent API.",
)


async def run_prompt(prompt: str) -> str:
    """Run one prompt and return the final text response."""
    session_service = InMemorySessionService()
    session = await session_service.create_session(
        app_name=APP_NAME,
        user_id="example-user",
    )
    runner = Runner(
        agent=root_agent,
        app_name=APP_NAME,
        session_service=session_service,
    )
    message = types.Content(role="user", parts=[types.Part(text=prompt)])
    final_text = ""
    async for event in runner.run_async(
        user_id="example-user",
        session_id=session.id,
        new_message=message,
    ):
        if event.is_final_response() and event.content and event.content.parts:
            final_text = "".join(part.text or "" for part in event.content.parts)
    return final_text


async def main() -> None:
    if (
        not os.getenv("GOOGLE_API_KEY")
        and os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() != "true"
    ):
        raise SystemExit("Set GOOGLE_API_KEY or configure Vertex AI authentication before running.")
    print(await run_prompt("Explain what an AI agent is in two sentences."))


if __name__ == "__main__":
    asyncio.run(main())
