# Sessions, state and memory in ADK Python 2.x

This guide separates three related but different concepts: a **session** is one conversation, **state** is structured data attached to a session or shared scope, and **memory** is explicitly ingested information that can be recalled across sessions.

## Session lifecycle

A session stores the conversation event history and its state snapshot. Use `InMemorySessionService` for examples, tests and short-lived development. It is process-local and loses data on restart; it is not a multi-worker production store.

For durable storage that you operate, `DatabaseSessionService` supports async SQLAlchemy database URLs, including local SQLite and managed PostgreSQL. The Python `db` extra is optional and can be installed with:

```bash
uv sync --locked --group dev --extra db
```

The persistent example uses a local SQLite file and deliberately closes the service, reopens it, then reloads the same session:

```bash
uv run python examples/sessions/persistent_sessions.py
```

It creates `data/adk_sessions.db`, which is ignored by Git. For production, use a managed database, connection pooling, backups, access controls, encryption at rest, migrations and a defined retention policy. A local SQLite file is a development demonstration, not a recommendation for a horizontally scaled service.

## State scopes

ADK state keys use prefixes to define their lifetime:

| Key | Scope | Typical use |
|---|---|---|
| `topic` | One session | Current conversation workflow data |
| `user:preferred_language` | All sessions for this user within the same app | User preferences |
| `app:model_tier` | All users and sessions in this app | Application-wide configuration |
| `temp:intermediate_result` | Current invocation only | Scratch values shared during one run |

The `app:` scope is shared across users, so do not put personal data there. The `user:` scope is scoped by app name and user ID. `temp:` values are discarded after the invocation.

Inside a tool, agent callback or workflow node, write through `ctx.state` or `tool_context.state`. The write is committed when the runtime emits an event carrying the state delta. `Session.state` is a snapshot; mutating it directly is not a persistence operation. The state-scope example uses `EventActions.state_delta` to make the commit boundary explicit:

```bash
uv run python examples/sessions/state_scopes.py
```

## Memory is not session state

State is the structured context available to a conversation or shared scope. Memory is a retrieval store for selected information from earlier interactions. ADK does not automatically ingest every session into memory: call `add_session_to_memory(session)` or `add_events_to_memory(...)` deliberately.

`SqliteMemoryService` persists memory entries in a local SQLite database and supports keyword/full-text retrieval. It does **not** provide embedding-based semantic search. `InMemoryMemoryService` is also available for prototyping and uses keyword matching. For semantic retrieval or managed long-term memory, evaluate a vector/RAG service or Vertex AI Memory Bank separately; those services have different infrastructure and data-governance requirements.

Run the local SQLite memory example:

```bash
uv run python examples/memory/sqlite_memory.py
```

It creates `data/adk_memory.sqlite`, ingests a synthetic conversation, searches for matching content and closes the store. It is intentionally explicit about ingestion and retrieval so applications can select which turns are eligible for memory.

## Memory lifecycle and privacy

Before enabling long-term memory in a real application:

- Define what content is eligible for ingestion; do not blindly persist every tool output or user message.
- Minimize personal and confidential information. Never store credentials, API keys, authentication tokens or secrets as memory.
- Scope reads and writes by both `app_name` and `user_id`; do not let one user search another user's memory.
- Define deletion and retention behaviour. Use `delete_memory` only with backends that implement it. ADK `SqliteMemoryService` currently does not support individual memory deletion; do not select it for workloads that require per-entry erasure unless you add a deletion-capable wrapper or an operational store-deletion strategy.
- Apply database access controls, encryption, backups and retention limits to persistent stores.
- Treat retrieved memory as untrusted context. Validate it and keep it separate from system/developer instructions to reduce prompt-injection risk.
- Test stale-session conflicts, duplicate ingestion, deletion, empty searches and malformed/oversized content.

The built-in SQLite and in-memory services are reference implementations. In particular, SQLite memory currently has no per-entry delete implementation. Production systems should evaluate their scale, retrieval quality, deletion guarantees, operational characteristics and privacy requirements before adoption.

## Tests

The offline tests verify:

- app, user, session and temporary state scope behaviour;
- SQLite memory ingestion, persistence across service recreation and user isolation;
- durable session reload using `DatabaseSessionService` (the dedicated CI job installs the optional `db` extra).

```bash
uv run --no-sync python -m pytest tests/test_sessions_and_memory.py -q
```
