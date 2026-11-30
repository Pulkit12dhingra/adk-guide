"""Conditional routing migrated to the ADK 2.x Workflow graph API.

A deterministic router writes its route to Context.route. The graph selects
an urgent or standard handling node and keeps a default fallback.

Run offline from the adk-guide directory:
    uv run python blog_06_python_2_alpha_graph_workflows/02_conditional_routing.py
"""

import asyncio

from examples.workflows.workflow_patterns import build_conditional_workflow, run_workflow

root_agent = build_conditional_workflow()


async def main() -> None:
    for prompt in (
        "Urgent security incident: production access is unavailable.",
        "Please update my profile details.",
    ):
        result, _ = await run_workflow(root_agent, prompt)
        print(f"Request: {prompt}\n{result}\n")


if __name__ == "__main__":
    asyncio.run(main())
