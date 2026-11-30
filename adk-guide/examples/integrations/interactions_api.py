"""Reusable helpers for the current Google Gen AI Interactions API.

The helpers accept a client-like object so they can be tested with fakes and
never create a client or make a network request at import time.
"""

import asyncio
import time
from typing import Any

DEFAULT_MODEL = "gemini-2.5-flash"
DEFAULT_DEEP_RESEARCH_AGENT = "deep-research-preview-04-2026"
TERMINAL_FAILURE_STATES = {"failed", "cancelled", "incomplete", "budget_exceeded"}
ACTIVE_STATES = {"in_progress", "queued"}


class InteractionFailedError(RuntimeError):
    """Raised when the Interactions API reports a terminal failure state."""


async def create_text_interaction(
    client: Any,
    prompt: str,
    *,
    model: str = DEFAULT_MODEL,
    previous_interaction_id: str | None = None,
    store: bool = True,
) -> Any:
    """Create a text interaction, optionally continuing a stored conversation."""
    if not prompt.strip():
        raise ValueError("prompt must not be empty")
    if not model.strip():
        raise ValueError("model must not be empty")
    if previous_interaction_id is not None and not store:
        raise ValueError("previous_interaction_id requires server-side storage")

    request: dict[str, Any] = {"model": model, "input": prompt, "store": store}
    if previous_interaction_id is not None:
        request["previous_interaction_id"] = previous_interaction_id
    return await client.aio.interactions.create(**request)


async def start_background_interaction(
    client: Any,
    prompt: str,
    *,
    model: str | None = None,
    agent: str | None = None,
) -> str:
    """Start a stored background interaction and return its server-side ID."""
    if not prompt.strip():
        raise ValueError("prompt must not be empty")
    if (model is None) == (agent is None):
        raise ValueError("provide exactly one of model or agent")
    target = model if model is not None else agent
    if not target or not target.strip():
        raise ValueError("model or agent must not be empty")

    request: dict[str, Any] = {"input": prompt, "background": True, "store": True}
    request["model" if model is not None else "agent"] = target
    interaction = await client.aio.interactions.create(**request)
    interaction_id = getattr(interaction, "id", None)
    if not interaction_id:
        raise RuntimeError("Interactions API did not return an interaction ID")
    return str(interaction_id)


def interaction_status(interaction: Any) -> str:
    """Return a normalized status string from an SDK interaction object."""
    value = getattr(interaction, "status", None)
    if value is None:
        raise RuntimeError("Interactions API response is missing status")
    if hasattr(value, "value"):
        value = value.value
    return str(value).casefold()


def interaction_text(interaction: Any) -> str:
    """Read the SDK's output_text convenience field without indexing steps."""
    value = getattr(interaction, "output_text", None)
    return value if isinstance(value, str) else ""


async def poll_interaction(
    client: Any,
    interaction_id: str,
    *,
    timeout_seconds: float = 900.0,
    poll_interval: float = 5.0,
) -> Any:
    """Poll a background interaction until completion or a bounded timeout."""
    if not interaction_id.strip():
        raise ValueError("interaction_id must not be empty")
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be greater than zero")
    if poll_interval < 0:
        raise ValueError("poll_interval must not be negative")

    deadline = time.monotonic() + timeout_seconds
    while True:
        interaction = await client.aio.interactions.get(id=interaction_id)
        status = interaction_status(interaction)
        if status == "completed":
            return interaction
        if status in TERMINAL_FAILURE_STATES:
            errors = getattr(interaction, "errors", None)
            raise InteractionFailedError(
                f"Interaction {interaction_id} ended with status {status}: {errors}"
            )
        if status == "requires_action":
            raise InteractionFailedError(
                f"Interaction {interaction_id} requires an action that this polling "
                "helper does not handle"
            )
        if status == "requires_continuation":
            raise InteractionFailedError(
                f"Interaction {interaction_id} requires continuation-token handling"
            )
        if status not in ACTIVE_STATES:
            raise InteractionFailedError(
                f"Interaction {interaction_id} returned unsupported status {status!r}"
            )
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(
                f"Interaction {interaction_id} did not complete within {timeout_seconds} seconds"
            )
        await asyncio.sleep(min(poll_interval, remaining))


async def cancel_interaction(client: Any, interaction_id: str) -> Any:
    """Request cancellation of a running stored interaction."""
    if not interaction_id.strip():
        raise ValueError("interaction_id must not be empty")
    return await client.aio.interactions.cancel(id=interaction_id)


async def delete_interaction(client: Any, interaction_id: str) -> Any:
    """Delete a stored interaction when the provider/API supports deletion."""
    if not interaction_id.strip():
        raise ValueError("interaction_id must not be empty")
    return await client.aio.interactions.delete(id=interaction_id)
