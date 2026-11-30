"""Run a model-backed ADK agent with local traces and metadata-only metrics."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path

from google.adk.agents import Agent
from google.adk.agents.run_config import RunConfig
from google.adk.plugins import BasePlugin
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.telemetry.context import ContentCapturingMode, TelemetryConfig
from google.adk.tools import FunctionTool
from google.genai import types

from examples.observability.plugin import JsonlEventSink, ModelPricing, ObservabilityPlugin
from examples.observability.tracing import install_sqlite_tracing, load_session_summary

MODEL = os.getenv("ADK_MODEL", "gemini-2.5-flash")
APP_NAME = "adk_observability_demo"
DATA_DIR = Path(os.getenv("ADK_OBSERVABILITY_DIR", "data/observability"))


def lookup_inventory(product: str) -> dict[str, str]:
    """Look up a synthetic inventory fixture.

    Args:
        product: Product name to look up.
    """
    fixtures = {
        "headphones": {"product": "headphones", "availability": "in_stock", "quantity": "12"},
        "keyboard": {"product": "keyboard", "availability": "low_stock", "quantity": "3"},
    }
    return fixtures.get(product.casefold(), {"product": product, "availability": "unknown"})


def build_agent(model: str = MODEL) -> Agent:
    """Construct the synthetic inventory agent without starting a model call."""
    return Agent(
        name="inventory_observability_agent",
        model=model,
        description="Answers questions about synthetic inventory fixtures.",
        instruction=(
            "Use the inventory lookup tool for product availability. "
            "The fixture is synthetic. Do not invent inventory quantities."
        ),
        tools=[FunctionTool(lookup_inventory)],
    )


def _pricing_from_environment() -> dict[str, ModelPricing]:
    input_rate = os.getenv("MODEL_INPUT_USD_PER_MILLION")
    output_rate = os.getenv("MODEL_OUTPUT_USD_PER_MILLION")
    if not input_rate or not output_rate:
        return {}
    return {
        MODEL: ModelPricing(
            input_usd_per_million=float(input_rate),
            output_usd_per_million=float(output_rate),
        )
    }


async def main() -> None:
    if (
        not os.getenv("GOOGLE_API_KEY")
        and os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() != "true"
    ):
        raise SystemExit("Set GOOGLE_API_KEY or configure Vertex AI authentication before running.")

    # Explicitly disable prompt/response capture in both ADK and GenAI OTel paths.
    os.environ["ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS"] = "false"
    os.environ["OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT"] = "NO_CONTENT"

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    provider, trace_exporter = install_sqlite_tracing(DATA_DIR / "traces.sqlite")
    sink = JsonlEventSink(DATA_DIR / "events.jsonl")
    plugin: BasePlugin = ObservabilityPlugin(sink, pricing=_pricing_from_environment())

    agent = build_agent()
    session_service = InMemorySessionService()
    session = await session_service.create_session(app_name=APP_NAME, user_id="observability-demo")
    runner = Runner(
        agent=agent,
        app_name=APP_NAME,
        session_service=session_service,
        plugins=[plugin],
    )
    run_config = RunConfig(
        telemetry=TelemetryConfig(capture_message_content=ContentCapturingMode.NO_CONTENT)
    )
    message = types.Content(
        role="user",
        parts=[types.Part(text="Check availability of headphones and keyboard.")],
    )
    try:
        async for event in runner.run_async(
            user_id="observability-demo",
            session_id=session.id,
            new_message=message,
            run_config=run_config,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                print("".join(part.text or "" for part in event.content.parts))
        provider.force_flush()
        print(load_session_summary(DATA_DIR / "traces.sqlite", session.id))
        print(f"Structured metadata events: {DATA_DIR / 'events.jsonl'}")
        print(f"Trace exporter failures: {trace_exporter.failures}")
    finally:
        provider.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
