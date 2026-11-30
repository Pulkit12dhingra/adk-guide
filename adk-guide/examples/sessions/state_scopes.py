"""Demonstrate ADK session, user, app and temporary state scopes.

Run without credentials:
    uv run python examples/sessions/state_scopes.py

State writes are committed through EventActions.state_delta and
SessionService.append_event. Do not mutate Session.state as if it were a
persistent write API.
"""

import asyncio
from typing import Any

from google.adk.events import Event, EventActions
from google.adk.sessions import InMemorySessionService

APP_NAME = "state_scopes_demo"
USER_ID = "example-user"


async def demonstrate_state_scopes() -> dict[str, Any]:
    """Write each state scope, reload the session and open a second session."""
    service = InMemorySessionService()
    first = await service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id="first-session",
        state={
            "app:model_tier": "pro",
            "user:display_name": "Ada",
        },
    )
    await service.append_event(
        first,
        Event(
            author="state_scope_example",
            actions=EventActions(
                state_delta={
                    "draft": "buy milk",  # persisted only in this session
                    "user:display_name": "Ada Lovelace",  # shared by this user's sessions
                    "app:model_tier": "flash",  # shared across users in this app
                    "temp:token_count": 128,  # never persisted
                }
            ),
        ),
    )

    reloaded_first = await service.get_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id=first.id,
    )
    second = await service.create_session(
        app_name=APP_NAME,
        user_id=USER_ID,
        session_id="second-session",
    )
    other_user = await service.create_session(
        app_name=APP_NAME,
        user_id="different-user",
        session_id="other-user-session",
    )
    return {
        "first_session": reloaded_first.state,
        "second_session": second.state,
        "other_user_session": other_user.state,
    }


async def main() -> None:
    result = await demonstrate_state_scopes()
    print("First session:", result["first_session"])
    print("Second session:", result["second_session"])
    print("Other user session:", result["other_user_session"])


if __name__ == "__main__":
    asyncio.run(main())
