"""Construction tests for migrated model-backed graph examples."""

import importlib.util
from pathlib import Path

from google.adk import Workflow
from google.adk.tools import FunctionTool

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _load_example(relative_path: str):
    path = PROJECT_ROOT / relative_path
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_blog02_sequential_example_uses_a_workflow_graph() -> None:
    module = _load_example("blog_02_python_v1_java_google_io/01_sequential_agent_pipeline.py")
    assert isinstance(module.root_agent, Workflow)
    assert module.root_agent.name == "sequential_research_workflow"
    assert module.researcher.mode == "single_turn"
    assert module.summariser.mode == "single_turn"
    assert module.report_writer.mode == "single_turn"


def test_blog02_parallel_example_uses_parallel_branches_and_a_join() -> None:
    module = _load_example("blog_02_python_v1_java_google_io/02_parallel_agent_research.py")
    assert isinstance(module.root_agent, Workflow)
    assert module.root_agent.name == "parallel_research_graph"
    assert module.root_agent.max_concurrency == 3
    assert module.join.name == "research_join"
    assert module.synthesiser.mode == "single_turn"


def test_blog06_sensitive_tool_requires_confirmation() -> None:
    module = _load_example("blog_06_python_2_alpha_graph_workflows/03_human_in_the_loop.py")
    assert isinstance(module.confirmed_delete_tool, FunctionTool)
    assert module.confirmed_delete_tool._require_confirmation is True
    assert module.confirmed_delete_tool in module.root_agent.tools


def test_blog02_session_state_pipeline_uses_workflow_graph():
    module = _load_example("blog_02_python_v1_java_google_io/04_agent_with_session_state.py")
    assert isinstance(module.onboarding_pipeline, Workflow)
    assert module.onboarding_pipeline.name == "onboarding_pipeline"
    assert all(
        agent.mode == "single_turn"
        for agent in (
            module.profile_builder,
            module.plan_creator,
            module.resource_curator,
            module.final_summary,
        )
    )
