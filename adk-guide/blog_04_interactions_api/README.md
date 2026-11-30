# Blog 04 — Building Agents with the ADK and the New Interactions API
**Published:** December 11, 2025
**Source:** https://developers.googleblog.com/building-agents-with-the-adk-and-the-new-interactions-api/

## What This Blog Covers
The Interactions API (beta) provides a unified gateway to both raw Gemini models
and the fully managed Gemini Deep Research Agent. Key features:
- **Unified endpoint** — same API for raw models and built-in Gemini agents
- **Server-side state management** — offload conversation history using `previous_interaction_id`
- **Background execution** — long-running tasks with `background=True`
- **Deep Research Agent** — built-in access to Gemini's research capabilities

## Files in This Folder
- `01_basic_interactions_api.py` — Basic Interactions API call with Gemini
- `02_stateful_conversation.py` — Multi-turn conversation using `previous_interaction_id`
- `03_background_execution.py` — Long-running tasks with background mode
- `04_deep_research_agent.py` — Using the built-in Deep Research Agent
- `05_adk_with_interactions_adapter.py` — Calling the public Interactions API from ADK FunctionTools

## Setup
```bash
cd adk-guide
uv sync --locked --group dev
export GOOGLE_API_KEY="your-gemini-api-key"
# Or configure Vertex AI with GOOGLE_GENAI_USE_VERTEXAI=true and ADC.
```

The examples use the supported `google-genai` SDK. The legacy `google-generativeai` package and the private `interactions-api-transport` package are not used. See [the current integration guide](../docs/interactions-api.md) for storage, background execution, timeouts and privacy behaviour.
