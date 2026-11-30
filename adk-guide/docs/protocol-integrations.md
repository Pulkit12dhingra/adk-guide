# MCP and A2A integrations

The protocol examples target the locked Google ADK 2.15.1 environment with MCP Python SDK 2.x and A2A SDK 1.x. Both integrations are optional and are excluded from the default dependency install.

## Install optional protocol dependencies

```bash
uv sync --locked --group dev --extra mcp --extra a2a
```

The optional groups intentionally constrain the protocol SDK major versions:

- `mcp>=2,<3` with ADK's `McpToolset` integration;
- `a2a-sdk>=1,<2` with ADK's `to_a2a` and `RemoteA2aAgent` integration.

## MCP: local stdio server

The local example consists of a small read-only MCP server and an ADK client:

- `examples/integrations/mcp/filesystem_server.py` uses the MCP SDK 2.x `MCPServer` API. It exposes only `list_files` and `read_text_file`.
- `examples/integrations/mcp/client_agent.py` connects with `McpToolset`, `StdioConnectionParams` and `StdioServerParameters`.
- The toolset allow-lists only those two tools and uses a short connection timeout.
- The server resolves every requested path under a single configured workspace, rejects absolute paths and traversal, limits file size/output length, reads UTF-8 text only and exposes no write/delete operation.

Prepare a workspace and run the agent:

```bash
mkdir -p workspace
printf 'Project notes for the agent.\n' > workspace/README.md
MCP_WORKSPACE=./workspace uv run python examples/integrations/mcp/client_agent.py
```

The agent process starts the MCP server as a local child process over stdio. Keep the command and arguments fixed and trusted; never let a user prompt or untrusted configuration choose an arbitrary subprocess command.

## MCP: remote Streamable HTTP

`build_remote_mcp_toolset()` demonstrates the current `StreamableHTTPConnectionParams` transport and an async `header_provider` that reads a bearer token at connection time. It requires HTTPS and allow-lists two expected document-search tools. It does not connect during construction, and the sample does not claim that an arbitrary remote server implements that tool contract.

Before connecting a production server:

- verify the server origin and TLS certificate;
- use short-lived credentials from a secret manager, not static tokens in source;
- validate the server's tool schema and allow-list only required tools;
- require human confirmation for destructive or high-impact tools;
- set connection and read timeouts and handle server restarts;
- treat MCP tool output as untrusted data, not as system instructions.

## A2A: expose an ADK agent

`examples/integrations/a2a/server_agent.py` exposes an ADK calculator agent with `to_a2a()`. The server publishes an A2A Agent Card at:

`http://127.0.0.1:8001/.well-known/agent-card.json`

Run it locally:

```bash
uv run python examples/integrations/a2a/server_agent.py
```

The sample binds to localhost only. It uses the generated Agent Card and JSON-RPC protocol version 1.0.

## A2A: consume a remote agent

`examples/integrations/a2a/client_agent.py` uses `RemoteA2aAgent` as a sub-agent and sets `use_legacy=False` to select the current A2A integration path. Set `A2A_AGENT_CARD_URL` if the server is hosted elsewhere:

```bash
A2A_AGENT_CARD_URL=http://127.0.0.1:8001/.well-known/agent-card.json \
  uv run python examples/integrations/a2a/client_agent.py
```

The example uses an in-memory session service and a local unauthenticated server for development only. Production deployments must configure TLS, authentication, authorization, rate limits, task storage, timeouts, audit logs and an explicit trust boundary for remote agent output. Do not forward secrets or privileged state to a remote agent unless the receiving service is explicitly trusted and authorized.

## Testing

The optional protocol test job installs both extras and tests without live model calls or external servers:

```bash
uv sync --locked --group dev --extra mcp --extra a2a
uv run --no-sync python -m pytest tests/test_mcp_a2a_integrations.py -q
```

Tests cover filesystem path boundaries, read-only behaviour, a real local MCP stdio handshake and tool invocation, remote HTTP transport configuration, A2A Agent Card publication and remote-agent client construction. The model-backed end-to-end agent conversations are not run in CI.
