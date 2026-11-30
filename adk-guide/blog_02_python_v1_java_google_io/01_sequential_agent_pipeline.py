"""Blog 02, migrated to the current ADK 2.x Workflow graph API.

The original example used SequentialAgent. Template workflow agents are
being retired in Python ADK 2.x; new projects should express the same ordered
pipeline with Workflow edges. The specialist agents run in single-turn mode.

Run from the adk-guide project directory after setting model credentials:
    uv run python blog_02_python_v1_java_google_io/01_sequential_agent_pipeline.py
"""

import asyncio
import os

from google.adk import Workflow
from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import START
from google.genai import types

MODEL = os.getenv("ADK_MODEL", "gemini-2.5-flash")
APP_NAME = "sequential_research_pipeline"

researcher = Agent(
    name="researcher",
    model=MODEL,
    mode="single_turn",
    instruction="Research the user's topic and return concise factual notes. Flag uncertainty.",
    description="Collects research notes for the requested topic.",
    output_key="research_notes",
)

summariser = Agent(
    name="summariser",
    model=MODEL,
    mode="single_turn",
    instruction="Summarise the research notes in {research_notes} into five clear points.",
    description="Condenses the research notes into five key points.",
    output_key="summary",
)

report_writer = Agent(
    name="report_writer",
    model=MODEL,
    mode="single_turn",
    instruction=(
        "Turn the summary in {summary} into a short structured report with a title and conclusion."
    ),
    description="Writes the final report from the summary.",
)

root_agent = Workflow(
    name="sequential_research_workflow",
    description="A sequential research, summary and report-writing graph.",
    edges=[(START, researcher, summariser, report_writer)],
)


async def main() -> None:
    if (
        not os.getenv("GOOGLE_API_KEY")
        and os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "false").lower() != "true"
    ):
        raise SystemExit("Set GOOGLE_API_KEY or configure Vertex AI authentication before running.")
    session_service = InMemorySessionService()
    session = await session_service.create_session(app_name=APP_NAME, user_id="user_01")
    runner = Runner(node=root_agent, app_name=APP_NAME, session_service=session_service)
    prompt = "Research the benefits and limitations of retrieval-augmented generation."
    async for event in runner.run_async(
        user_id="user_01",
        session_id=session.id,
        new_message=types.Content(role="user", parts=[types.Part(text=prompt)]),
    ):
        if event.output is not None:
            print(f"[{event.node_info.path}] {event.output}\n")


if __name__ == "__main__":
    asyncio.run(main())
