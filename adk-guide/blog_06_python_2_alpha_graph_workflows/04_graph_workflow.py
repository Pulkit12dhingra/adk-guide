"""A real ADK 2.x graph with parallel fan-out and an explicit JoinNode.

The original example used SequentialAgent and ParallelAgent, which are
legacy template agents rather than a general DAG. This migrated example
uses a Workflow graph, three independent branches and a join stage.

Run offline from the adk-guide directory:
    uv run python blog_06_python_2_alpha_graph_workflows/04_graph_workflow.py
"""

import asyncio

from examples.workflows.workflow_patterns import build_fan_out_fan_in_workflow, run_workflow

root_agent = build_fan_out_fan_in_workflow()


async def main() -> None:
    prompt = "ADK 2.x graph workflows support branching, joins and conditional routing."
    result, _ = await run_workflow(root_agent, prompt)
    print(result)


if __name__ == "__main__":
    asyncio.run(main())
