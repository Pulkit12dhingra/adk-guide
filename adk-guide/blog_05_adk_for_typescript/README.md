# Blog 05 — Introducing Agent Development Kit for TypeScript

**Published:** December 17, 2025
**Compatibility checked:** November 30, 2026
**Upstream SDK:** @google/adk 2.5.0 and @google/adk-devtools 2.5.0

This folder retains the four TypeScript examples from the original Blog 05 walkthrough while keeping their SDK usage buildable against the current TypeScript ADK release line.

## Prerequisites

- Node.js 24.13.0 or later
- npm 11.8.0 or later
- No API key is needed to install dependencies, type-check, or build the examples
- A GOOGLE_API_KEY is required only when running the Gemini-backed examples

## Install and validate

Run from this directory:

    npm ci
    npm run typecheck
    npm run build

npm ci uses the committed lockfile. The type-check and build steps are deterministic and do not make model calls.

## Run an example

    export GOOGLE_API_KEY="your-api-key"
    npx adk run 01_basic_agent.ts

Launch the development UI with:

    npx adk web

The ADK development UI is for local development and debugging, not production hosting.

## Examples

- 01_basic_agent.ts — Google Search agent and async event stream
- 02_custom_tool_agent.ts — schema-validated FunctionTool examples using Zod
- 03_multi_agent_system.ts — coordinator with research, code-inspection, and writing sub-agents
- 04_streaming_agent.ts — event streaming and a BasePlugin observer

The weather and currency tools use illustrative local fixtures, not live data providers. The code-inspection tool reports simple metadata and deliberately does not execute model-supplied code.

## Compatibility notes

The samples use the ADK 2.x isFinalResponse(event) helper, object-based FunctionTool configuration with Zod schemas, and the current plugin callback lifecycle. Do not infer feature parity with Python from shared terminology; consult ../docs/compatibility-matrix.md for language-specific support and upstream references.

Official documentation:
- https://adk.dev/get-started/typescript/
- https://github.com/google/adk-js/releases
