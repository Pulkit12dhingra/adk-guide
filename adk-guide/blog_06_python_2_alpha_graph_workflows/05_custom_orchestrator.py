"""Replace the legacy custom BaseAgent orchestrator with a Workflow graph.

The old example overrode _run_async_impl() to dispatch work itself. For this
use case, a graph router is simpler, inspectable and validated before it runs.
The current ADK custom-agent extension point remains available for genuinely
new agent lifecycle behaviour, not merely for conditional routing.

Run offline from the adk-guide directory:
    uv run python blog_06_python_2_alpha_graph_workflows/05_custom_orchestrator.py
"""

import asyncio

from examples.workflows.workflow_patterns import build_conditional_workflow, run_workflow

root_agent = build_conditional_workflow()


async def main() -> None:
    for prompt in (
        "Urgent outage: users cannot access the service.",
        "Please explain how a workflow graph works.",
    ):
        result, _ = await run_workflow(root_agent, prompt)
        print(f"Input: {prompt}\n{result}\n")


if __name__ == "__main__":
    asyncio.run(main())
