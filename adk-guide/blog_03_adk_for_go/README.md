# Blog 03 — Agent Development Kit for Go

**Original article:** November 7, 2025
**Compatibility checked:** November 30, 2026
**SDK:** google.golang.org/adk/v2 2.8.0

This folder contains four runnable Go examples migrated to the current ADK Go v2 API. The examples are independent commands in one Go module.

## Prerequisites

- Go 1.26.10 or later
- Google Gen AI API key for model-backed execution
- For the database example: a running MCP Toolbox for Databases server using Streamable HTTP

The Go toolchain directive in go.mod is 1.26.10. Go's automatic toolchain selection can download the required toolchain when the installed Go command supports it.

## Install and validate

From this directory:

    go mod download
    go test ./...
    go vet ./...

The unit tests are deterministic and do not require API credentials, a database, or a running A2A/MCP service. go test ./... compiles all four examples.

## Examples

### 1. Basic agent

    export GOOGLE_API_KEY="your-api-key"
    go run ./01_basic_agent

Gemini-backed assistant with the built-in Google Search tool. ADK's current launcher exposes the interactive local CLI.

### 2. Custom function tools

    export GOOGLE_API_KEY="your-api-key"
    go run ./02_custom_tool_agent

A world-clock agent with schema-inferred function tools. The supported-city list is explicit; unknown city names return an error rather than silently using UTC. Timezone differences are reported in minutes to preserve half-hour and quarter-hour offsets and daylight-saving changes.

### 3. A2A remote agent

    export GOOGLE_API_KEY="your-api-key"
    go run ./03_multi_agent_a2a

Starts a local specialist agent over the A2A JSON-RPC protocol and connects to it using ADK's remote A2A agent. The server binds to an ephemeral loopback port and shuts down when the process exits.

### 4. MCP Toolbox for Databases

Start MCP Toolbox separately with a database configuration that exposes only the read-only tools you intend to use. For example, Toolbox's Streamable HTTP endpoint is normally http://127.0.0.1:5000/mcp.

    export GOOGLE_API_KEY="your-api-key"
    export MCP_TOOLBOX_URL="http://127.0.0.1:5000/mcp"
    export MCP_TOOLBOX_ALLOWED_TOOLS="list_tables,describe_table,query_readonly"
    go run ./04_database_agent

The tool names in MCP_TOOLBOX_ALLOWED_TOOLS must match the names exposed by your Toolbox configuration. An explicit allowlist is mandatory; there is no permissive default. ADK also requests confirmation before each MCP tool invocation. Keep database credentials read-only and configure Toolbox with restricted SQL/query tools; an allowlist is not a substitute for database authorization.

## Compatibility and boundaries

- The four examples use the v2 package layout (agent/llmagent, model/gemini, runner, session, and tool).
- Google Search, custom tools, A2A and MCP Toolbox remain distinct integration patterns; feature parity with other ADK languages is not implied.
- The A2A example uses a local HTTP server for a reproducible single-machine demonstration. It is not a production deployment topology.
- The database example uses the official ADK MCP toolset and Toolbox's Streamable HTTP transport. It does not bundle or launch a database, Toolbox server, or database credentials.
- Model-backed execution is not part of CI. Compile, vet and unit-test checks run without external credentials or services.

## Upstream references

- https://adk.dev/get-started/go/
- https://github.com/google/adk-go/releases
- https://github.com/google/adk-go
- https://googleapis.github.io/mcp-toolbox/
- https://mcp-toolbox.dev/documentation/connect-to/mcp-client/
