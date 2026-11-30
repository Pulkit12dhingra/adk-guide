"""Persist and search conversation memories with ADK's SQLite memory service.

Run without credentials:
    uv run python examples/memory/sqlite_memory.py

The SQLite service performs keyword/full-text retrieval, not embedding-based
semantic search. Memory ingestion is explicit; sessions are not ingested
automatically when they finish.
"""

import asyncio
from pathlib import Path
from typing import Any

from google.adk.events import Event
from google.adk.memory import SqliteMemoryService
from google.adk.sessions import InMemorySessionService
from google.genai import types

APP_NAME = "sqlite_memory_demo"
USER_ID = "example-user"


async def demonstrate_memory(db_path: str | Path) -> list[dict[str, Any]]:
    """Ingest a session, search its contents and return matching memory entries."""
    session_service = InMemorySessionService()
    session = await session_service.create_session(app_name=APP_NAME, user_id=USER_ID)
    await session_service.append_event(
        session,
        Event(
            author="user",
            content=types.Content(
                role="user",
                parts=[
                    types.Part(
                        text=(
                            "Our release process requires a security review before production "
                            "deployment."
                        )
                    )
                ],
            ),
        ),
    )
    await session_service.append_event(
        session,
        Event(
            author="assistant",
            content=types.Content(
                role="assistant",
                parts=[
                    types.Part(
                        text=(
                            "The deployment checklist includes security approval, rollback "
                            "ownership and monitoring."
                        )
                    )
                ],
            ),
        ),
    )

    memory_service = SqliteMemoryService(db_path=db_path)
    try:
        await memory_service.add_session_to_memory(session)
        response = await memory_service.search_memory(
            app_name=APP_NAME,
            user_id=USER_ID,
            query="security review production deployment",
        )
        return [
            {
                "id": memory.id,
                "author": memory.author,
                "text": " ".join(part.text or "" for part in memory.content.parts if part.text),
            }
            for memory in response.memories
        ]
    finally:
        await memory_service.close()


async def main() -> None:
    path = Path("data/adk_memory.sqlite")
    path.parent.mkdir(parents=True, exist_ok=True)
    matches = await demonstrate_memory(path)
    for match in matches:
        print(match)


if __name__ == "__main__":
    asyncio.run(main())
