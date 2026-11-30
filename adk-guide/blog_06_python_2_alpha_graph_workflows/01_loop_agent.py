"""Looping workflow migrated from the deprecated LoopAgent template.

The current graph expresses repetition as a conditional cycle. The quality
gate routes back to refinement at most twice, so this sample is bounded.

Run offline from the adk-guide directory:
    uv run python blog_06_python_2_alpha_graph_workflows/01_loop_agent.py
"""

import asyncio

from examples.workflows.workflow_patterns import build_bounded_loop_workflow, run_workflow

root_agent = build_bounded_loop_workflow()


async def main() -> None:
    result, _ = await run_workflow(root_agent, "Explain why workflow graph validation matters.")
    print(result)


if __name__ == "__main__":
    asyncio.run(main())
