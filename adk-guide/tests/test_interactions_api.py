"""Offline tests for the Google Gen AI Interactions API helper layer."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest
from google.adk.agents import Agent

from examples.integrations.interactions_api import (
    InteractionFailedError,
    cancel_interaction,
    create_text_interaction,
    delete_interaction,
    interaction_status,
    interaction_text,
    poll_interaction,
    start_background_interaction,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class FakeInteractions:
    def __init__(self, *, created=None, statuses=None):
        self.created = created or SimpleNamespace(
            id="interaction-123", status="completed", output_text="hello"
        )
        self.statuses = list(statuses or [])
        self.create_calls = []
        self.get_calls = []
        self.cancel_calls = []
        self.delete_calls = []

    async def create(self, **kwargs):
        self.create_calls.append(kwargs)
        return self.created

    async def get(self, *, id):
        self.get_calls.append(id)
        if not self.statuses:
            raise AssertionError("No fake interaction status remains")
        return self.statuses.pop(0)

    async def cancel(self, *, id):
        self.cancel_calls.append(id)
        return {"cancelled": id}

    async def delete(self, *, id):
        self.delete_calls.append(id)
        return {"deleted": id}


class FakeClient:
    def __init__(self, interactions: FakeInteractions):
        self.aio = SimpleNamespace(interactions=interactions)


def _load_example(relative_path: str):
    path = PROJECT_ROOT / relative_path
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.asyncio
async def test_create_text_interaction_uses_current_model_input_contract() -> None:
    interactions = FakeInteractions()
    response = await create_text_interaction(FakeClient(interactions), "Hello ADK")
    assert response.id == "interaction-123"
    assert interactions.create_calls == [
        {"model": "gemini-2.5-flash", "input": "Hello ADK", "store": True}
    ]


@pytest.mark.asyncio
async def test_create_text_interaction_continues_server_side_conversation() -> None:
    interactions = FakeInteractions()
    await create_text_interaction(
        FakeClient(interactions),
        "What framework am I learning?",
        previous_interaction_id="previous-456",
    )
    assert interactions.create_calls[0]["previous_interaction_id"] == "previous-456"


@pytest.mark.asyncio
async def test_stateless_interaction_cannot_chain_previous_id() -> None:
    with pytest.raises(ValueError, match="requires server-side storage"):
        await create_text_interaction(
            FakeClient(FakeInteractions()),
            "Continue",
            previous_interaction_id="previous-456",
            store=False,
        )


@pytest.mark.asyncio
async def test_empty_prompt_is_rejected_before_api_call() -> None:
    interactions = FakeInteractions()
    with pytest.raises(ValueError, match="prompt must not be empty"):
        await create_text_interaction(FakeClient(interactions), "  ")
    assert interactions.create_calls == []


@pytest.mark.asyncio
async def test_start_background_model_interaction_returns_id() -> None:
    interactions = FakeInteractions()
    result = await start_background_interaction(
        FakeClient(interactions), "Compare agent frameworks", model="gemini-2.5-pro"
    )
    assert result == "interaction-123"
    assert interactions.create_calls[0] == {
        "input": "Compare agent frameworks",
        "background": True,
        "store": True,
        "model": "gemini-2.5-pro",
    }


@pytest.mark.asyncio
async def test_start_background_agent_interaction_uses_agent_parameter() -> None:
    interactions = FakeInteractions()
    await start_background_interaction(
        FakeClient(interactions), "Research agent safety", agent="deep-research-preview-04-2026"
    )
    assert interactions.create_calls[0]["agent"] == "deep-research-preview-04-2026"
    assert "model" not in interactions.create_calls[0]


@pytest.mark.asyncio
async def test_background_interaction_requires_exactly_one_target() -> None:
    client = FakeClient(FakeInteractions())
    with pytest.raises(ValueError, match="exactly one"):
        await start_background_interaction(client, "Question")
    with pytest.raises(ValueError, match="exactly one"):
        await start_background_interaction(
            client, "Question", model="gemini-2.5-flash", agent="research"
        )


@pytest.mark.asyncio
async def test_poll_interaction_waits_for_completion() -> None:
    interactions = FakeInteractions(
        statuses=[
            SimpleNamespace(status="in_progress", errors=None),
            SimpleNamespace(status="completed", output_text="Final report"),
        ]
    )
    result = await poll_interaction(
        FakeClient(interactions), "interaction-123", timeout_seconds=2, poll_interval=0
    )
    assert result.output_text == "Final report"
    assert interactions.get_calls == ["interaction-123", "interaction-123"]


@pytest.mark.asyncio
async def test_poll_interaction_raises_for_terminal_failure() -> None:
    interactions = FakeInteractions(
        statuses=[SimpleNamespace(status="failed", errors=["provider error"])]
    )
    with pytest.raises(InteractionFailedError, match="failed"):
        await poll_interaction(FakeClient(interactions), "interaction-123", poll_interval=0)


@pytest.mark.asyncio
async def test_poll_interaction_has_a_hard_timeout() -> None:
    interactions = FakeInteractions(statuses=[SimpleNamespace(status="in_progress", errors=None)])
    with pytest.raises(TimeoutError):
        await poll_interaction(
            FakeClient(interactions), "interaction-123", timeout_seconds=1e-12, poll_interval=0
        )


@pytest.mark.asyncio
async def test_cancel_and_delete_use_interaction_ids() -> None:
    interactions = FakeInteractions()
    client = FakeClient(interactions)
    await cancel_interaction(client, "interaction-123")
    await delete_interaction(client, "interaction-456")
    assert interactions.cancel_calls == ["interaction-123"]
    assert interactions.delete_calls == ["interaction-456"]


def test_interaction_response_helpers() -> None:
    assert interaction_status(SimpleNamespace(status="IN_PROGRESS")) == "in_progress"
    assert interaction_text(SimpleNamespace(output_text="hello")) == "hello"
    assert interaction_text(SimpleNamespace()) == ""


def test_blog04_deep_research_example_uses_current_managed_agent() -> None:
    module = _load_example("blog_04_interactions_api/04_deep_research_agent.py")
    assert module.deep_research is not None


def test_blog04_adk_adapter_uses_function_tools_not_private_transport() -> None:
    module = _load_example("blog_04_interactions_api/05_adk_with_interactions_adapter.py")
    agent = module.build_research_agent(FakeClient(FakeInteractions()))
    assert isinstance(agent, Agent)
    assert {tool.name for tool in agent.tools} == {"quick_lookup", "deep_research"}


@pytest.mark.asyncio
async def test_poll_interaction_does_not_silently_wait_on_required_action() -> None:
    interactions = FakeInteractions(
        statuses=[SimpleNamespace(status="requires_action", errors=None)]
    )
    with pytest.raises(InteractionFailedError, match="requires an action"):
        await poll_interaction(FakeClient(interactions), "interaction-123", poll_interval=0)


def test_blog04_basic_stateful_and_background_examples_import_without_credentials() -> None:
    basic = _load_example("blog_04_interactions_api/01_basic_interactions_api.py")
    stateful = _load_example("blog_04_interactions_api/02_stateful_conversation.py")
    background = _load_example("blog_04_interactions_api/03_background_execution.py")
    assert callable(basic.basic_interaction)
    assert callable(stateful.run_conversation)
    assert callable(background.main)


@pytest.mark.asyncio
async def test_stateless_single_turn_request_disables_storage() -> None:
    interactions = FakeInteractions()
    await create_text_interaction(FakeClient(interactions), "One-off lookup", store=False)
    assert interactions.create_calls[0]["store"] is False


@pytest.mark.asyncio
async def test_background_interaction_requires_response_id() -> None:
    interactions = FakeInteractions(created=SimpleNamespace(status="in_progress"))
    with pytest.raises(RuntimeError, match="did not return an interaction ID"):
        await start_background_interaction(
            FakeClient(interactions), "Research this", agent="deep-research-preview-04-2026"
        )
