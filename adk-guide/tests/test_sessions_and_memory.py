"""Offline tests for scoped state, durable sessions and persistent memory."""

import pytest
from google.adk.memory import SqliteMemoryService

from examples.memory.sqlite_memory import demonstrate_memory
from examples.sessions.persistent_sessions import persist_and_reload_session
from examples.sessions.state_scopes import demonstrate_state_scopes


@pytest.mark.asyncio
async def test_state_scopes_are_shared_at_the_correct_boundary() -> None:
    result = await demonstrate_state_scopes()
    first = result["first_session"]
    second = result["second_session"]
    other_user = result["other_user_session"]

    assert first["draft"] == "buy milk"
    assert first["app:model_tier"] == "flash"
    assert first["user:display_name"] == "Ada Lovelace"
    assert "temp:token_count" not in first
    assert "draft" not in second
    assert second["app:model_tier"] == "flash"
    assert second["user:display_name"] == "Ada Lovelace"
    assert "temp:token_count" not in second
    assert other_user["app:model_tier"] == "flash"
    assert "user:display_name" not in other_user
    assert "draft" not in other_user


@pytest.mark.asyncio
async def test_sqlite_memory_service_ingests_and_searches_session_events(tmp_path) -> None:
    db_path = tmp_path / "memory.sqlite"
    matches = await demonstrate_memory(db_path)
    assert len(matches) == 2
    assert any("security review" in match["text"] for match in matches)

    # A new service instance can search the same SQLite file after close/reopen.
    memory = SqliteMemoryService(db_path=db_path)
    try:
        result = await memory.search_memory(
            app_name="sqlite_memory_demo",
            user_id="example-user",
            query="security review production deployment",
        )
        assert len(result.memories) == 2
    finally:
        await memory.close()


@pytest.mark.asyncio
async def test_memory_is_scoped_by_application_and_user(tmp_path) -> None:
    db_path = tmp_path / "scoped-memory.sqlite"
    await demonstrate_memory(db_path)
    memory = SqliteMemoryService(db_path=db_path)
    try:
        result = await memory.search_memory(
            app_name="sqlite_memory_demo",
            user_id="different-user",
            query="security review production deployment",
        )
        assert result.memories == []
    finally:
        await memory.close()


@pytest.mark.asyncio
async def test_database_session_survives_service_recreation(tmp_path) -> None:
    pytest.importorskip("sqlalchemy")
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'sessions.db'}"
    result = await persist_and_reload_session(db_url)
    assert result["event_count"] == 2
    assert result["state"]["topic"] == "ADK session persistence"
    assert result["state"]["user:display_name"] == "Ada"
    assert result["state"]["user:response_style"] == "concise technical explanations"


@pytest.mark.asyncio
async def test_sqlite_memory_service_reports_individual_deletion_unsupported(tmp_path) -> None:
    db_path = tmp_path / "non-deletable-memory.sqlite"
    await demonstrate_memory(db_path)
    memory = SqliteMemoryService(db_path=db_path)
    try:
        result = await memory.search_memory(
            app_name="sqlite_memory_demo",
            user_id="example-user",
            query="security review production deployment",
        )
        assert result.memories and result.memories[0].id
        with pytest.raises(
            NotImplementedError, match="does not support deleting individual memories"
        ):
            await memory.delete_memory(
                app_name="sqlite_memory_demo",
                user_id="example-user",
                memory_id=result.memories[0].id,
            )
    finally:
        await memory.close()
