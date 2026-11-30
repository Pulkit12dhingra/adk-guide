"""Blog 02, migrated to ADK 2.x graph fan-out/fan-in orchestration.

Independent specialist agents run in parallel. A JoinNode waits for all
branches before the synthesis agent receives the combined outputs.

Run from the adk-guide project directory after setting model credentials:
    uv run python blog_02_python_v1_java_google_io/02_parallel_agent_research.py
"""

import asyncio
import os
from typing import Any

from google.adk import Workflow
from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import START, JoinNode
from google.genai import types

MODEL = os.getenv("ADK_MODEL", "gemini-2.5-flash")
APP_NAME = "parallel_research_workflow"

fact_researcher = Agent(
    name="fact_researcher",
    model=MODEL,
    mode="single_turn",
    instruction="Research factual background and return key facts with uncertainty noted.",
    description="Researches factual background.",
)

risk_analyst = Agent(
    name="risk_analyst",
    model=MODEL,
    mode="single_turn",
    instruction="Identify limitations, risks and counterarguments for the topic.",
    description="Identifies limitations and counterarguments.",
)

practitioner_analyst = Agent(
    name="practitioner_analyst",
    model=MODEL,
    mode="single_turn",
    instruction="Identify practical use cases, implementation considerations and trade-offs.",
    description="Researches practical implementation considerations.",
)

join = JoinNode(name="research_join", description="Waits for all three research branches.")


def prepare_synthesis(node_input: dict[str, Any]) -> str:
    """Pass the joined branch outputs as one explicit synthesis input."""
    return (
        "Synthesize the following independent research inputs into a balanced report. "
        "Distinguish established facts from analysis and note any gaps.\n\n"
        f"FACTS:\n{node_input.get('fact_researcher', '')}\n\n"
        f"RISKS:\n{node_input.get('risk_analyst', '')}\n\n"
        f"PRACTICAL CONSIDERATIONS:\n{node_input.get('practitioner_analyst', '')}"
    )


synthesiser = Agent(
    name="research_synthesiser",
    model=MODEL,
    mode="single_turn",
    instruction=(
        "Synthesize the research input provided to you. Distinguish established facts "
        "from analysis, note uncertainty and produce a balanced report."
    ),
    description="Synthesizes all parallel research outputs into one balanced report.",
)

root_agent = Workflow(
    name="parallel_research_graph",
    description="Three independent research branches joined before synthesis.",
    edges=[
        (
            START,
            (fact_researcher, risk_analyst, practitioner_analyst),
            join,
            prepare_synthesis,
            synthesiser,
        )
    ],
    max_concurrency=3,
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
    prompt = "Assess whether a small team should adopt agentic AI for internal research workflows."
    async for event in runner.run_async(
        user_id="user_01",
        session_id=session.id,
        new_message=types.Content(role="user", parts=[types.Part(text=prompt)]),
    ):
        if event.output is not None:
            print(f"[{event.node_info.path}] {event.output}\n")


if __name__ == "__main__":
    asyncio.run(main())
