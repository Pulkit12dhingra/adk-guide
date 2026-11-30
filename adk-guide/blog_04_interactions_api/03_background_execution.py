"""Submit, poll and cancel a long-running Interactions API request.

Background execution requires a stored interaction. The polling loop has a
hard timeout and requests cancellation rather than waiting indefinitely.

Run after configuring GOOGLE_API_KEY or Vertex AI environment variables:
    uv run python blog_04_interactions_api/03_background_execution.py
"""

import asyncio
import os

from google import genai

from examples.integrations.interactions_api import (
    DEFAULT_MODEL,
    cancel_interaction,
    interaction_text,
    poll_interaction,
    start_background_interaction,
)


async def main() -> None:
    if (
        not os.getenv("GOOGLE_API_KEY")
        and os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() != "true"
    ):
        raise SystemExit("Set GOOGLE_API_KEY or configure Vertex AI authentication before running.")
    client = genai.Client()
    interaction_id: str | None = None
    try:
        interaction_id = await start_background_interaction(
            client,
            "Compare Google ADK, LangChain and CrewAI for production multi-agent systems. "
            "Cover architecture, deployment, state, evaluation and operational trade-offs.",
            model=DEFAULT_MODEL,
        )
        print(f"Background interaction started: {interaction_id}")
        result = await poll_interaction(
            client,
            interaction_id,
            timeout_seconds=600,
            poll_interval=5,
        )
        print(interaction_text(result))
    except TimeoutError:
        if interaction_id:
            await cancel_interaction(client, interaction_id)
        raise
    finally:
        await client.aio.aclose()


if __name__ == "__main__":
    asyncio.run(main())
