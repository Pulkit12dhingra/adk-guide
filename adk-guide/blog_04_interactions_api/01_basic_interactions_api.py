"""Basic single-turn request using the supported Google Gen AI SDK.

Run after configuring GOOGLE_API_KEY or Vertex AI environment variables:
    uv run python blog_04_interactions_api/01_basic_interactions_api.py
"""

import asyncio
import os

from google import genai

from examples.integrations.interactions_api import (
    DEFAULT_MODEL,
    create_text_interaction,
    interaction_text,
)


def require_provider_configuration() -> None:
    if (
        not os.getenv("GOOGLE_API_KEY")
        and os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() != "true"
    ):
        raise SystemExit("Set GOOGLE_API_KEY or configure Vertex AI authentication before running.")


async def basic_interaction(prompt: str, client: genai.Client):
    """Create one stored interaction and return the SDK response object."""
    return await create_text_interaction(client, prompt, model=DEFAULT_MODEL)


async def main() -> None:
    require_provider_configuration()
    client = genai.Client()
    try:
        response = await basic_interaction(
            (
                "Explain the difference between an AI agent and a conventional chatbot "
                "in two paragraphs."
            ),
            client,
        )
        print(f"Interaction ID: {response.id}")
        print(f"Status: {response.status}")
        print("\n=== Response ===")
        print(interaction_text(response))
    finally:
        await client.aio.aclose()


if __name__ == "__main__":
    asyncio.run(main())
