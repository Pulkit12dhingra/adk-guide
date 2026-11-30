"""Offline tests for the host-side ADK tool-confirmation lifecycle."""

from collections.abc import AsyncGenerator
from typing import Any

import pytest
from google.adk import Agent
from google.adk.events import Event
from google.adk.models import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import FunctionTool
from google.genai import types

from examples.workflows.human_approval import (
    ApprovalDecision,
    ApprovalRequest,
    ConfirmationProtocolError,
    confirmation_response,
    pending_confirmations,
    run_with_approval,
)


def confirmation_event(
    *,
    invocation_id: str = "invocation-1",
    confirmation_id: str = "confirmation-1",
    tool_name: str = "delete_record",
    arguments: dict[str, Any] | None = None,
) -> Event:
    """Build a minimal ADK event carrying one pending confirmation interrupt."""
    return Event(
        invocation_id=invocation_id,
        author="approval_agent",
        long_running_tool_ids={confirmation_id},
        content=types.Content(
            role="model",
            parts=[
                types.Part(
                    function_call=types.FunctionCall(
                        id=confirmation_id,
                        name="adk_request_confirmation",
                        args={
                            "originalFunctionCall": {
                                "id": "tool-call-1",
                                "name": tool_name,
                                "args": arguments or {"record_id": "rec_001"},
                            },
                            "toolConfirmation": {
                                "hint": "Approve deletion?",
                                "confirmed": False,
                            },
                        },
                    )
                )
            ],
        ),
    )


def test_pending_confirmation_uses_synthetic_call_id_and_original_tool_details() -> None:
    request = pending_confirmations([confirmation_event()])[0]
    assert request == ApprovalRequest(
        invocation_id="invocation-1",
        confirmation_call_id="confirmation-1",
        tool_name="delete_record",
        arguments={"record_id": "rec_001"},
        hint="Approve deletion?",
    )


def test_confirmation_response_targets_adk_confirmation_call_and_preserves_payload() -> None:
    request = pending_confirmations([confirmation_event()])[0]
    message = confirmation_response(
        request,
        ApprovalDecision(
            reviewer_id="independent-reviewer", approved=True, payload={"ticket": "CHG-42"}
        ),
        actor_id="requesting-user",
    )
    response = message.parts[0].function_response
    assert response is not None
    assert response.id == "confirmation-1"
    assert response.name == "adk_request_confirmation"
    assert response.response == {"confirmed": True, "payload": {"ticket": "CHG-42"}}


def test_non_json_confirmation_payload_is_rejected() -> None:
    request = pending_confirmations([confirmation_event()])[0]
    with pytest.raises(ConfirmationProtocolError, match="JSON serializable"):
        confirmation_response(
            request,
            ApprovalDecision(
                reviewer_id="independent-reviewer",
                approved=True,
                payload={"not_json": object()},
            ),
            actor_id="requesting-user",
        )


def test_initiating_actor_cannot_approve_own_action() -> None:
    request = pending_confirmations([confirmation_event()])[0]
    with pytest.raises(ConfirmationProtocolError, match="cannot approve their own"):
        confirmation_response(
            request,
            ApprovalDecision(reviewer_id="requesting-user", approved=True),
            actor_id="requesting-user",
        )


def test_multiple_pending_confirmations_are_extracted_for_fail_closed_handling() -> None:
    requests = pending_confirmations(
        [
            confirmation_event(),
            confirmation_event(
                invocation_id="invocation-1",
                confirmation_id="confirmation-2",
                arguments={"record_id": "rec_002"},
            ),
        ]
    )
    assert [request.confirmation_call_id for request in requests] == [
        "confirmation-1",
        "confirmation-2",
    ]


def test_unknown_long_running_interrupt_fails_closed() -> None:
    from google.adk.events import Event

    event = Event(
        invocation_id="invocation-1",
        author="approval_agent",
        long_running_tool_ids={"input-1"},
        content=types.Content(
            role="model",
            parts=[
                types.Part(
                    function_call=types.FunctionCall(
                        id="input-1",
                        name="adk_request_input",
                        args={"message": "Need input"},
                    )
                )
            ],
        ),
    )
    with pytest.raises(ConfirmationProtocolError, match="unsupported long-running"):
        pending_confirmations([event])


def test_malformed_confirmation_fails_closed() -> None:
    from google.adk.events import Event

    event = Event(
        invocation_id="invocation-1",
        author="approval_agent",
        long_running_tool_ids={"confirmation-1"},
        content=types.Content(
            role="model",
            parts=[
                types.Part(
                    function_call=types.FunctionCall(
                        id="confirmation-1",
                        name="adk_request_confirmation",
                        args={"toolConfirmation": {"hint": "Approve?"}},
                    )
                )
            ],
        ),
    )
    with pytest.raises(ConfirmationProtocolError, match="missing tool details"):
        pending_confirmations([event])


@pytest.mark.asyncio
async def test_runner_fails_closed_on_multiple_simultaneous_approvals() -> None:
    class MultiPendingRunner:
        async def run_async(self, **kwargs: Any) -> AsyncGenerator[Event, None]:
            del kwargs
            yield confirmation_event()
            yield confirmation_event(confirmation_id="confirmation-2")

    reviewer_called = False

    def reviewer(request: ApprovalRequest) -> ApprovalDecision:
        nonlocal reviewer_called
        reviewer_called = True
        return ApprovalDecision(reviewer_id="independent-reviewer", approved=True)

    with pytest.raises(ConfirmationProtocolError, match="multiple simultaneous approvals"):
        await run_with_approval(
            MultiPendingRunner(),  # type: ignore[arg-type]
            user_id="requesting-user",
            session_id="session-1",
            message=types.Content(role="user", parts=[types.Part(text="perform actions")]),
            reviewer=reviewer,
        )
    assert not reviewer_called


class ScriptedModel(BaseLlm):
    """Deterministic model: call the guarded tool, then return a final answer."""

    model: str = "scripted-hitl-model"
    turn: int = 0

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        del llm_request, stream
        self.turn += 1
        if self.turn == 1:
            content = types.Content(
                role="model",
                parts=[
                    types.Part(
                        function_call=types.FunctionCall(
                            id="delete-call-1",
                            name="delete_record",
                            args={"record_id": "rec_001"},
                        )
                    )
                ],
            )
        else:
            content = types.Content(role="model", parts=[types.Part(text="Request handled.")])
        yield LlmResponse(content=content)


@pytest.mark.asyncio
@pytest.mark.parametrize("approved", [True, False])
async def test_runner_pauses_and_resumes_only_after_explicit_decision(approved: bool) -> None:
    executed: list[str] = []

    def delete_record(record_id: str) -> dict[str, str]:
        executed.append(record_id)
        return {"status": "deleted", "record_id": record_id}

    agent = Agent(
        name="approval_agent",
        model=ScriptedModel(),
        tools=[FunctionTool(delete_record, require_confirmation=True)],
    )
    session_service = InMemorySessionService()
    session = await session_service.create_session(app_name="hitl-test", user_id="requesting-user")
    runner = Runner(agent=agent, app_name="hitl-test", session_service=session_service)
    seen_requests: list[ApprovalRequest] = []

    async def reviewer(request: ApprovalRequest) -> ApprovalDecision:
        seen_requests.append(request)
        return ApprovalDecision(reviewer_id="independent-reviewer", approved=approved)

    try:
        events = await run_with_approval(
            runner,
            user_id="requesting-user",
            session_id=session.id,
            message=types.Content(role="user", parts=[types.Part(text="Delete record rec_001")]),
            reviewer=reviewer,
        )
    finally:
        await runner.close()

    assert len(seen_requests) == 1
    assert seen_requests[0].tool_name == "delete_record"
    assert seen_requests[0].arguments == {"record_id": "rec_001"}
    assert len([event for event in events if event.long_running_tool_ids]) == 1
    assert len({event.invocation_id for event in events}) == 1
    assert executed == (["rec_001"] if approved else [])


@pytest.mark.asyncio
async def test_runner_rejects_missing_reviewer_identity_without_resuming() -> None:
    executed: list[str] = []

    def delete_record(record_id: str) -> dict[str, str]:
        executed.append(record_id)
        return {"status": "deleted", "record_id": record_id}

    agent = Agent(
        name="approval_agent",
        model=ScriptedModel(),
        tools=[FunctionTool(delete_record, require_confirmation=True)],
    )
    session_service = InMemorySessionService()
    session = await session_service.create_session(app_name="hitl-test", user_id="requesting-user")
    runner = Runner(agent=agent, app_name="hitl-test", session_service=session_service)

    try:
        with pytest.raises(ConfirmationProtocolError, match="reviewer identity is required"):
            await run_with_approval(
                runner,
                user_id="requesting-user",
                session_id=session.id,
                message=types.Content(
                    role="user", parts=[types.Part(text="Delete record rec_001")]
                ),
                reviewer=lambda request: ApprovalDecision(reviewer_id="", approved=True),
            )
    finally:
        await runner.close()

    assert executed == []
