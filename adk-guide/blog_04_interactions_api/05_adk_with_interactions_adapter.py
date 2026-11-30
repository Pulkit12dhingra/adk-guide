"""Expose Interactions API calls as ordinary ADK FunctionTools.

The previous example depended on a private, unavailable
`interactions-api-transport` package. This version uses the public Google Gen
AI SDK directly inside async ADK tools. It does not pretend the private
transport is an A2A implementation.

Run after configuring GOOGLE_API_KEY or Vertex AI environment variables:
    uv run python blog_04_interactions_api/05_adk_with_interactions_transport.py
"""

import asyncio
import os

from google import genai
from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import FunctionTool
from google.genai import types

from examples.integrations.interactions_api import (
    DEFAULT_DEEP_RESEARCH_AGENT,
    DEFAULT_MODEL,
    cancel_interaction,
    create_text_interaction,
    interaction_text,
    poll_interaction,
    start_background_interaction,
)


def build_research_agent(client: genai.Client) -> Agent:
    """Create an ADK agent whose tools delegate to public Interactions API calls."""

    async def quick_lookup(query: str) -> dict[str, str]:
        """Answer a focused question using a single-turn Interactions request."""
        response = await create_text_interaction(
            client,
            query,
            model=DEFAULT_MODEL,
            store=False,
        )
        return {"answer": interaction_text(response)}

    async def deep_research(question: str) -> dict[str, str]:
        """Run the managed Deep Research agent and return its completed report."""
        interaction_id = await start_background_interaction(
            client,
            question,
            agent=DEFAULT_DEEP_RESEARCH_AGENT,
        )
        try:
            result = await poll_interaction(
                client,
                interaction_id,
                timeout_seconds=1800,
                poll_interval=10,
            )
        except TimeoutError:
            await cancel_interaction(client, interaction_id)
            raise
        return {"interaction_id": interaction_id, "report": interaction_text(result)}

    return Agent(
        name="interactions_research_coordinator",
        model=os.getenv("ADK_MODEL", DEFAULT_MODEL),
        instruction=(
            "You coordinate research. Use quick_lookup for focused factual questions. "
            "Use deep_research for complex, multi-source research that needs a detailed "
            "report. Clearly distinguish retrieved information from your own synthesis."
        ),
        description=(
            "An ADK coordinator that delegates research through the public Interactions API."
        ),
        tools=[FunctionTool(quick_lookup), FunctionTool(deep_research)],
    )


async def main() -> None:
    if (
        not os.getenv("GOOGLE_API_KEY")
        and os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() != "true"
    ):
        raise SystemExit("Set GOOGLE_API_KEY or configure Vertex AI authentication before running.")
    client = genai.Client()
    try:
        agent = build_research_agent(client)
        session_service = InMemorySessionService()
        session = await session_service.create_session(
            app_name="interactions_research_app",
            user_id="user_01",
        )
        runner = Runner(
            agent=agent,
            app_name="interactions_research_app",
            session_service=session_service,
        )
        request = (
            "Research production practices for multi-agent systems and recommend "
            "three concrete implementation priorities."
        )
        async for event in runner.run_async(
            user_id="user_01",
            session_id=session.id,
            new_message=types.Content(role="user", parts=[types.Part(text=request)]),
        ):
            if event.is_final_response() and event.content and event.content.parts:
                print("".join(part.text or "" for part in event.content.parts))
    finally:
        await client.aio.aclose()


if __name__ == "__main__":
    asyncio.run(main())
