"""Persist ADK sessions with DatabaseSessionService and local SQLite.

Run with the optional database extra:
    uv sync --locked --group dev --extra db
    uv run python examples/sessions/persistent_sessions.py

The sample closes and reopens the database service to demonstrate that session
history and state survive a service restart. It creates data/adk_sessions.db.
"""

import asyncio
import os
from pathlib import Path

from google.adk.events import Event, EventActions
from google.genai import types

APP_NAME = "persistent_session_demo"
USER_ID = "example-user"


def database_url() -> str:
    """Return an overrideable async SQLAlchemy database URL."""
    default_path = Path("data/adk_sessions.db")
    default_path.parent.mkdir(parents=True, exist_ok=True)
    return os.getenv("ADK_SESSION_DB_URL", f"sqlite+aiosqlite:///{default_path}")


async def persist_and_reload_session(db_url: str) -> dict:
    """Create a session, persist events, close the service and reload it."""
    from google.adk.sessions import DatabaseSessionService

    async with DatabaseSessionService(db_url=db_url) as service:
        session = await service.create_session(
            app_name=APP_NAME,
            user_id=USER_ID,
            state={"user:display_name": "Ada", "topic": "ADK session persistence"},
        )
        await service.append_event(
            session,
            Event(
                author="user",
                content=types.Content(
                    role="user",
                    parts=[
                        types.Part(text="Remember that I prefer concise technical explanations.")
                    ],
                ),
            ),
        )
        await service.append_event(
            session,
            Event(
                author="session_example",
                actions=EventActions(
                    state_delta={"user:response_style": "concise technical explanations"}
                ),
            ),
        )
        session_id = session.id

    # A new service instance simulates a process restart.
    async with DatabaseSessionService(db_url=db_url) as reopened_service:
        restored = await reopened_service.get_session(
            app_name=APP_NAME,
            user_id=USER_ID,
            session_id=session_id,
        )
        if restored is None:
            raise RuntimeError("The session was not restored from the database.")
        return {
            "session_id": restored.id,
            "state": restored.state,
            "event_count": len(restored.events),
        }


async def main() -> None:
    result = await persist_and_reload_session(database_url())
    print(result)


if __name__ == "__main__":
    asyncio.run(main())
