"""Use a Pydantic schema to constrain an ADK agent's response shape.

Run with:
    uv run python examples/03_structured_output/structured_output_agent.py
"""

import asyncio
import os
from typing import Literal

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from pydantic import BaseModel, Field


class SupportTriage(BaseModel):
    """Stable machine-readable output for a customer-support triage step."""

    category: Literal["billing", "technical", "account", "other"]
    priority: Literal["low", "normal", "high", "urgent"]
    summary: str = Field(min_length=1, max_length=240)
    needs_human_review: bool
    suggested_next_step: str = Field(min_length=1, max_length=240)


root_agent = Agent(
    name="support_triage",
    model=os.getenv("ADK_MODEL", "gemini-2.5-flash"),
    instruction=(
        "Classify the customer's support message. Choose the closest category and "
        "priority. Mark needs_human_review true for urgent, ambiguous, or potentially "
        "sensitive requests. Do not claim to have taken any action."
    ),
    description="Returns a validated support triage record rather than free-form prose.",
    output_schema=SupportTriage,
)


async def main() -> None:
    if (
        not os.getenv("GOOGLE_API_KEY")
        and os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() != "true"
    ):
        raise SystemExit("Set GOOGLE_API_KEY or configure Vertex AI authentication before running.")
    session_service = InMemorySessionService()
    session = await session_service.create_session(
        app_name="structured_output_example",
        user_id="example-user",
    )
    runner = Runner(
        agent=root_agent,
        app_name="structured_output_example",
        session_service=session_service,
    )
    message = types.Content(
        role="user",
        parts=[types.Part(text="I was charged twice and support has not replied for a week.")],
    )
    async for event in runner.run_async(
        user_id="example-user",
        session_id=session.id,
        new_message=message,
    ):
        if event.is_final_response() and event.content and event.content.parts:
            for part in event.content.parts:
                if part.text:
                    print(part.text)


if __name__ == "__main__":
    asyncio.run(main())
