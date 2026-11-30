"""Credential-free graph workflow patterns for Google ADK 2.x.

Run with:
    uv run python examples/workflows/workflow_patterns.py

These examples use pure Python nodes, so they demonstrate the real ADK Workflow
runtime without requiring a model key, remote tool or external service.
"""

import asyncio
from typing import Any

from google.adk import Context
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import DEFAULT_ROUTE, START, JoinNode, Workflow
from google.genai import types

APP_NAME = "adk_workflow_patterns"
USER_ID = "workflow-example-user"


# ---------------------------------------------------------------------------
# Sequential workflow
# ---------------------------------------------------------------------------
def normalize_request(node_input: str) -> str:
    """Normalize a user request before planning."""
    return " ".join(node_input.split())


def create_plan(node_input: str) -> dict[str, Any]:
    """Turn the normalized request into a small deterministic plan."""
    return {
        "request": node_input,
        "steps": ["understand requirements", "identify dependencies", "deliver result"],
    }


def render_plan(node_input: dict[str, Any]) -> str:
    """Render a plan as a readable final result."""
    steps = " -> ".join(node_input["steps"])
    return f"Plan for: {node_input['request']}\nSteps: {steps}"


def build_sequential_workflow() -> Workflow:
    """Build a sequential graph using the current Workflow API."""
    return Workflow(
        name="sequential_plan_workflow",
        edges=[(START, normalize_request, create_plan, render_plan)],
    )


# ---------------------------------------------------------------------------
# Parallel fan-out / fan-in workflow
# ---------------------------------------------------------------------------
def count_words(node_input: str) -> int:
    """Count words in the input text."""
    return len(node_input.split())


def extract_keywords(node_input: str) -> list[str]:
    """Extract unique non-trivial words in their original order."""
    ignored = {"the", "and", "for", "with", "from", "that", "this"}
    return list(
        dict.fromkeys(
            word.strip(".,!?;:").lower()
            for word in node_input.split()
            if len(word.strip(".,!?;:")) > 3 and word.strip(".,!?;:").lower() not in ignored
        )
    )


def uppercase_text(node_input: str) -> str:
    """Create an uppercase representation of the input."""
    return node_input.upper()


def combine_analysis(node_input: dict[str, Any]) -> dict[str, Any]:
    """Combine the outputs of parallel branches into one result."""
    return {
        "word_count": node_input["count_words"],
        "keywords": node_input["extract_keywords"],
        "uppercase": node_input["uppercase_text"],
    }


def render_analysis(node_input: dict[str, Any]) -> str:
    """Render the aggregated fan-in result."""
    keywords = ", ".join(node_input["keywords"])
    return (
        f"Words: {node_input['word_count']}\n"
        f"Keywords: {keywords}\n"
        f"Uppercase: {node_input['uppercase']}"
    )


def build_fan_out_fan_in_workflow() -> Workflow:
    """Build three parallel branches and an explicit JoinNode."""
    join = JoinNode(name="analysis_join", description="Waits for all analysis branches.")
    return Workflow(
        name="parallel_analysis_workflow",
        edges=[
            (
                START,
                (count_words, extract_keywords, uppercase_text),
                join,
                combine_analysis,
                render_analysis,
            )
        ],
        max_concurrency=3,
    )


# ---------------------------------------------------------------------------
# Conditional routing workflow
# ---------------------------------------------------------------------------
def classify_priority(ctx: Context, node_input: str) -> str:
    """Set a workflow route based on a simple deterministic priority rule."""
    text = node_input.casefold()
    if any(term in text for term in ("urgent", "outage", "cannot access", "security incident")):
        ctx.route = "urgent"
        return "Request classified as urgent."
    ctx.route = "standard"
    return "Request classified as standard."


def escalate_urgent(node_input: str) -> str:
    """Return the urgent handling path without taking external action."""
    return f"URGENT REVIEW REQUIRED: {node_input}"


def handle_standard(node_input: str) -> str:
    """Return the standard handling path."""
    return f"STANDARD QUEUE: {node_input}"


def handle_unclassified(node_input: str) -> str:
    """Fallback for any future route values not explicitly mapped."""
    return f"MANUAL TRIAGE: {node_input}"


def build_conditional_workflow() -> Workflow:
    """Build explicit conditional routes and a default fallback."""
    return Workflow(
        name="priority_routing_workflow",
        edges=[
            (
                START,
                classify_priority,
                {
                    "urgent": escalate_urgent,
                    "standard": handle_standard,
                    DEFAULT_ROUTE: handle_unclassified,
                },
            )
        ],
    )


# ---------------------------------------------------------------------------
# Bounded conditional loop workflow
# ---------------------------------------------------------------------------
def start_draft(node_input: str) -> dict[str, Any]:
    """Create the initial draft and explicit iteration counter."""
    return {"text": " ".join(node_input.split()), "iterations": 0}


def refine_draft(node_input: dict[str, Any]) -> dict[str, Any]:
    """Apply one deterministic refinement pass."""
    return {
        "text": f"{node_input['text']} [refined]",
        "iterations": node_input["iterations"] + 1,
    }


def quality_gate(ctx: Context, node_input: dict[str, Any]) -> dict[str, Any]:
    """Route to another refinement pass or finish after a strict bound."""
    ctx.route = "revise" if node_input["iterations"] < 2 else "complete"
    return node_input


def finalise_draft(node_input: dict[str, Any]) -> str:
    """Produce the final draft with its number of refinement passes."""
    return f"{node_input['text']}\nRefinement passes: {node_input['iterations']}"


def build_bounded_loop_workflow() -> Workflow:
    """Build a conditional cycle that is guaranteed to terminate after two passes."""
    return Workflow(
        name="bounded_refinement_workflow",
        edges=[
            (
                START,
                start_draft,
                quality_gate,
                {"revise": refine_draft, "complete": finalise_draft},
            ),
            (refine_draft, quality_gate),
        ],
    )


async def run_workflow(workflow: Workflow, prompt: str) -> tuple[str, list[str]]:
    """Run a workflow and return its final node output and executed node paths."""
    session_service = InMemorySessionService()
    session = await session_service.create_session(app_name=APP_NAME, user_id=USER_ID)
    runner = Runner(node=workflow, app_name=APP_NAME, session_service=session_service)
    outputs: list[str] = []
    async for event in runner.run_async(
        user_id=USER_ID,
        session_id=session.id,
        new_message=types.Content(role="user", parts=[types.Part(text=prompt)]),
    ):
        if event.output is not None:
            outputs.append(str(event.output))
    return (outputs[-1] if outputs else "", outputs)


async def main() -> None:
    examples = [
        ("Sequential", build_sequential_workflow(), "Build a reliable release plan"),
        (
            "Fan-out / fan-in",
            build_fan_out_fan_in_workflow(),
            "Google ADK graph workflows support parallel analysis and explicit joins",
        ),
        (
            "Conditional routing",
            build_conditional_workflow(),
            "Urgent security incident: account access is unavailable",
        ),
        ("Bounded loop", build_bounded_loop_workflow(), "A concise explanation of workflow graphs"),
    ]
    for title, workflow, prompt in examples:
        result, _ = await run_workflow(workflow, prompt)
        print(f"=== {title} ===\n{result}\n")


if __name__ == "__main__":
    asyncio.run(main())
