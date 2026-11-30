"""End-to-end offline tests for the ADK Workflow graph runtime."""

import pytest
from google.adk.workflow import START, Workflow
from pydantic import ValidationError

from examples.workflows.workflow_patterns import (
    build_bounded_loop_workflow,
    build_conditional_workflow,
    build_fan_out_fan_in_workflow,
    build_sequential_workflow,
    run_workflow,
)


@pytest.mark.asyncio
async def test_sequential_workflow_passes_output_between_nodes() -> None:
    result, outputs = await run_workflow(build_sequential_workflow(), "  Build   a release plan  ")
    assert result.startswith("Plan for: Build a release plan")
    assert "understand requirements -> identify dependencies -> deliver result" in result
    assert len(outputs) == 3


@pytest.mark.asyncio
async def test_fan_out_fan_in_waits_for_all_branches_and_joins_outputs() -> None:
    result, outputs = await run_workflow(
        build_fan_out_fan_in_workflow(),
        "Google ADK workflows run parallel branches and join results",
    )
    assert "Words: 9" in result
    assert "Keywords: google, workflows, parallel, branches, join, results" in result
    assert "GOOGLE ADK WORKFLOWS" in result
    assert len(outputs) == 6  # three workers, join aggregation, combiner, final report


@pytest.mark.asyncio
async def test_conditional_workflow_selects_urgent_route() -> None:
    result, outputs = await run_workflow(
        build_conditional_workflow(), "Urgent: the production service is down"
    )
    assert result.startswith("URGENT REVIEW REQUIRED:")
    assert len(outputs) == 2


@pytest.mark.asyncio
async def test_conditional_workflow_selects_standard_route() -> None:
    result, outputs = await run_workflow(
        build_conditional_workflow(), "Please update my profile details"
    )
    assert result.startswith("STANDARD QUEUE:")
    assert len(outputs) == 2


@pytest.mark.asyncio
async def test_conditional_loop_terminates_after_configured_refinements() -> None:
    result, outputs = await run_workflow(build_bounded_loop_workflow(), "A short workflow example")
    assert "[refined] [refined]" in result
    assert "Refinement passes: 2" in result
    assert len(outputs) == 7  # initial draft, three gates, two refinements, final output


def test_workflow_graphs_are_constructed_without_legacy_template_agents() -> None:
    workflows = [
        build_sequential_workflow(),
        build_fan_out_fan_in_workflow(),
        build_conditional_workflow(),
        build_bounded_loop_workflow(),
    ]
    assert all(isinstance(workflow, Workflow) for workflow in workflows)
    assert all(workflow.graph is not None for workflow in workflows)


def test_graph_validator_rejects_unreachable_nodes() -> None:
    def reachable(node_input: str) -> str:
        return node_input

    def unreachable(node_input: str) -> str:
        return node_input

    def terminal(node_input: str) -> str:
        return node_input

    with pytest.raises(ValidationError):
        Workflow(
            name="invalid_unreachable_graph",
            edges=[(START, reachable), (unreachable, terminal)],
        )
