"""Host-side client helpers for ADK tool-confirmation pause/resume.

The host, not the model, chooses the reviewer and submits the decision. This
module is a local demonstration adapter; production applications must supply
reviewer identity from authenticated middleware and protect their transport.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from inspect import isawaitable
from typing import Any

from google.adk.events import Event
from google.adk.runners import Runner
from google.genai import types

CONFIRMATION_FUNCTION_NAME = "adk_request_confirmation"
MAX_CONFIRMATION_ROUNDS = 3


class ConfirmationProtocolError(ValueError):
    """Raised when an approval interrupt is malformed or unsafe to resume."""


@dataclass(frozen=True)
class ApprovalRequest:
    """The exact pending ADK tool call presented to an independent reviewer."""

    invocation_id: str
    confirmation_call_id: str
    tool_name: str
    arguments: dict[str, Any]
    hint: str
    payload: Any = None


@dataclass(frozen=True)
class ApprovalDecision:
    """Decision and host-supplied reviewer principal for one request."""

    reviewer_id: str
    approved: bool
    payload: Any = None


Reviewer = Callable[[ApprovalRequest], ApprovalDecision | Awaitable[ApprovalDecision]]


def pending_confirmations(events: Iterable[Event]) -> list[ApprovalRequest]:
    """Extract valid pending confirmation calls from ADK runner events."""

    pending: list[ApprovalRequest] = []
    for event in events:
        interrupt_ids = event.long_running_tool_ids or set()
        if not interrupt_ids:
            continue
        for function_call in event.get_function_calls():
            if function_call.id not in interrupt_ids:
                continue
            if function_call.name != CONFIRMATION_FUNCTION_NAME:
                raise ConfirmationProtocolError("unsupported long-running ADK interrupt")
            args = function_call.args or {}
            original = args.get("originalFunctionCall")
            confirmation = args.get("toolConfirmation")
            if not isinstance(original, dict) or not isinstance(confirmation, dict):
                raise ConfirmationProtocolError("confirmation request is missing tool details")
            invocation_id = event.invocation_id
            call_id = function_call.id
            tool_name = original.get("name")
            tool_args = original.get("args", {})
            if not isinstance(invocation_id, str) or not invocation_id.strip():
                raise ConfirmationProtocolError("confirmation request has no invocation ID")
            if not isinstance(call_id, str) or not call_id.strip():
                raise ConfirmationProtocolError("confirmation request has no function-call ID")
            if not isinstance(tool_name, str) or not tool_name.strip():
                raise ConfirmationProtocolError("confirmation request has no original tool name")
            if not isinstance(tool_args, dict):
                raise ConfirmationProtocolError("confirmation tool arguments must be an object")
            try:
                encoded_args = json.dumps(tool_args, sort_keys=True, allow_nan=False)
            except (TypeError, ValueError) as error:
                raise ConfirmationProtocolError(
                    "confirmation arguments must be JSON serializable"
                ) from error
            if len(encoded_args.encode("utf-8")) > 16_384:
                raise ConfirmationProtocolError("confirmation arguments exceed the 16 KiB limit")
            hint = confirmation.get("hint", "")
            if not isinstance(hint, str):
                raise ConfirmationProtocolError("confirmation hint must be text")
            pending.append(
                ApprovalRequest(
                    invocation_id=invocation_id,
                    confirmation_call_id=call_id,
                    tool_name=tool_name,
                    arguments=dict(tool_args),
                    hint=hint,
                    payload=confirmation.get("payload"),
                )
            )
    return pending


def confirmation_response(
    request: ApprovalRequest, decision: ApprovalDecision, *, actor_id: str
) -> types.Content:
    """Build the exact ADK synthetic-function response used to resume a run."""

    if not isinstance(decision.approved, bool):
        raise ConfirmationProtocolError("approval decision must be boolean")
    if (
        not isinstance(request.confirmation_call_id, str)
        or not request.confirmation_call_id.strip()
    ):
        raise ConfirmationProtocolError("confirmation call ID is required")
    if not isinstance(actor_id, str) or not actor_id.strip():
        raise ConfirmationProtocolError("requesting actor identity is required")
    if not isinstance(decision.reviewer_id, str) or not decision.reviewer_id.strip():
        raise ConfirmationProtocolError("reviewer identity is required")
    if decision.reviewer_id.strip() == actor_id.strip():
        raise ConfirmationProtocolError("the initiating actor cannot approve their own action")
    response: dict[str, Any] = {"confirmed": decision.approved}
    if decision.payload is not None:
        response["payload"] = decision.payload
    try:
        encoded_response = json.dumps(response, allow_nan=False)
    except (TypeError, ValueError) as error:
        raise ConfirmationProtocolError(
            "confirmation response must be JSON serializable"
        ) from error
    if len(encoded_response.encode("utf-8")) > 16_384:
        raise ConfirmationProtocolError("confirmation response exceeds the 16 KiB limit")
    return types.Content(
        role="user",
        parts=[
            types.Part(
                function_response=types.FunctionResponse(
                    id=request.confirmation_call_id,
                    name=CONFIRMATION_FUNCTION_NAME,
                    response=response,
                )
            )
        ],
    )


async def run_with_approval(
    runner: Runner,
    *,
    user_id: str,
    session_id: str,
    message: types.Content,
    reviewer: Reviewer,
) -> list[Event]:
    """Run an agent and resume each single pending confirmation through its host.

    Multiple simultaneous confirmation interrupts fail closed rather than
    guessing which side effect a reviewer intended to approve.
    """

    next_message = message
    invocation_id: str | None = None
    all_events: list[Event] = []
    for attempt in range(MAX_CONFIRMATION_ROUNDS + 1):
        current_events: list[Event] = []
        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            invocation_id=invocation_id,
            new_message=next_message,
        ):
            current_events.append(event)
            all_events.append(event)
        requests = pending_confirmations(current_events)
        if not requests:
            return all_events
        if len(requests) != 1:
            raise ConfirmationProtocolError(
                "multiple simultaneous approvals are not supported by this demo client"
            )
        if attempt == MAX_CONFIRMATION_ROUNDS:
            raise ConfirmationProtocolError("maximum confirmation rounds exceeded")
        request = requests[0]
        if invocation_id is not None and request.invocation_id != invocation_id:
            raise ConfirmationProtocolError("confirmation belongs to a different invocation")
        decision = reviewer(request)
        if isawaitable(decision):
            decision = await decision
        if not isinstance(decision, ApprovalDecision):
            raise ConfirmationProtocolError("reviewer must return an ApprovalDecision")
        next_message = confirmation_response(request, decision, actor_id=user_id)
        invocation_id = request.invocation_id
    raise ConfirmationProtocolError("maximum confirmation rounds exceeded")
