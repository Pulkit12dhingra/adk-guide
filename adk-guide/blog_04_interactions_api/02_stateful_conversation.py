"""Continue a server-stored Interactions API conversation.

The server retains the prior interaction when `previous_interaction_id` is
provided. Each new request must still specify its own model/configuration.

Run after configuring GOOGLE_API_KEY or Vertex AI environment variables:
    uv run python blog_04_interactions_api/02_stateful_conversation.py
"""

import asyncio
import os

from google import genai

from examples.integrations.interactions_api import (
    DEFAULT_MODEL,
    create_text_interaction,
    interaction_text,
)


async def run_conversation(client: genai.Client) -> list[str]:
    """Run a short stateful exchange and return the assistant responses."""
    prompts = [
        "I'm learning Google ADK. My name is Alex and I use Python.",
        "What language do I use, and what framework am I learning?",
        "Suggest one small project that would help me practise it.",
    ]
    previous_id: str | None = None
    responses: list[str] = []
    for prompt in prompts:
        response = await create_text_interaction(
            client,
            prompt,
            model=DEFAULT_MODEL,
            previous_interaction_id=previous_id,
            store=True,
        )
        if not response.id:
            raise RuntimeError("Stored interaction response did not include an ID")
        previous_id = response.id
        responses.append(interaction_text(response))
    return responses


async def main() -> None:
    if (
        not os.getenv("GOOGLE_API_KEY")
        and os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() != "true"
    ):
        raise SystemExit("Set GOOGLE_API_KEY or configure Vertex AI authentication before running.")
    client = genai.Client()
    try:
        for index, response in enumerate(await run_conversation(client), 1):
            print(f"Turn {index}:\n{response}\n")
    finally:
        await client.aio.aclose()


if __name__ == "__main__":
    asyncio.run(main())
