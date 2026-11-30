"""Credential-gated ADK Runner example with deadline and cooperative cancellation."""

from __future__ import annotations

import asyncio
import os

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import FunctionTool
from google.genai import types

from examples.resilience.runner import RunnerDeadlineExceeded, run_with_deadline

MODEL = os.getenv("ADK_MODEL", "gemini-2.5-flash")
APP_NAME = "resilience_deadline_demo"


def lookup_reference(topic: str) -> dict[str, str]:
    """Look up a synthetic reference note.

    Args:
        topic: Reference topic.
    """
    notes = {
        "retries": "Retry transient failures only, with bounded attempts and a deadline.",
        "cancellation": "Cancellation must be propagated and awaited during cleanup.",
    }
    return {"topic": topic, "note": notes.get(topic.casefold(), "No fixture available.")}


async def main() -> None:
    if (
        not os.getenv("GOOGLE_API_KEY")
        and os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() != "true"
    ):
        raise SystemExit("Set GOOGLE_API_KEY or configure Vertex AI authentication before running.")

    agent = Agent(
        name="resilience_reference_agent",
        model=MODEL,
        instruction="Answer using the synthetic reference lookup tool. Do not invent sources.",
        tools=[FunctionTool(lookup_reference)],
    )
    session_service = InMemorySessionService()
    session = await session_service.create_session(app_name=APP_NAME, user_id="resilience-demo")
    runner = Runner(agent=agent, app_name=APP_NAME, session_service=session_service)
    message = types.Content(
        role="user", parts=[types.Part(text="Explain retries and cancellation.")]
    )
    try:
        events = await run_with_deadline(
            runner,
            timeout_seconds=float(os.getenv("ADK_RUN_TIMEOUT_SECONDS", "20")),
            cleanup_timeout_seconds=2,
            user_id="resilience-demo",
            session_id=session.id,
            new_message=message,
        )
        for event in events:
            if event.is_final_response() and event.content and event.content.parts:
                print("".join(part.text or "" for part in event.content.parts))
    except RunnerDeadlineExceeded:
        print("Invocation exceeded the deadline; abort was signalled and cleanup was awaited.")


if __name__ == "__main__":
    asyncio.run(main())
