"""Use the managed Deep Research agent through the current Interactions API.

Deep Research is a managed agent, not a Gemini model name. The request runs in
background mode and is polled with a bounded timeout.

Access to preview agent IDs can vary by account and region.

Run after configuring GOOGLE_API_KEY or Vertex AI environment variables:
    uv run python blog_04_interactions_api/04_deep_research_agent.py
"""

import asyncio
import os

from google import genai

from examples.integrations.interactions_api import (
    DEFAULT_DEEP_RESEARCH_AGENT,
    cancel_interaction,
    interaction_text,
    poll_interaction,
    start_background_interaction,
)


async def deep_research(client: genai.Client, question: str) -> str:
    """Run the managed Deep Research agent and return its final report."""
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
        return interaction_text(result)
    except TimeoutError:
        await cancel_interaction(client, interaction_id)
        raise


async def main() -> None:
    if (
        not os.getenv("GOOGLE_API_KEY")
        and os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() != "true"
    ):
        raise SystemExit("Set GOOGLE_API_KEY or configure Vertex AI authentication before running.")
    client = genai.Client()
    try:
        report = await deep_research(
            client,
            "What are practical production deployment patterns for Google ADK agents? "
            "Compare reliability, evaluation, observability, security and cost trade-offs.",
        )
        print(report)
    finally:
        await client.aio.aclose()


if __name__ == "__main__":
    asyncio.run(main())
