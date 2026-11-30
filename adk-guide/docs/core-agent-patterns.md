# Core agent and tool patterns (ADK Python 2.x)

These examples target the locked Google ADK 2.15.1 baseline and Google Gen AI SDK 2.34.0.

## Agent fundamentals

`examples/fundamentals/agent_basics.py` constructs a single `Agent`, a session service and a `Runner`. Importing the file does not create a client or call a model. The `main()` function checks that either a Google API key or Vertex AI mode is configured before running a request. `ADK_MODEL` can override the default model without editing source code.

## Function tools

`examples/tools/function_tools.py` separates tool business logic from the model-facing agent:

- `lookup_weather` returns deterministic fixture data and clearly identifies unsupported cities. It is not a live weather integration.
- `convert_temperature` validates units, rejects non-finite values and temperatures below absolute zero, and rounds consistently.
- `calculate_discount` uses `Decimal` rather than binary floating-point arithmetic for monetary calculations.

The functions return structured success/error dictionaries. This lets an agent explain a failed tool call without mistaking a missing result for a successful operation. The underlying functions can be tested without ADK, a model key or network access.

`FunctionTool` is used explicitly to make the tool boundary visible. ADK can also accept ordinary Python callables in an agent's `tools` list; explicit wrappers are useful when configuration such as confirmation is required.

## Structured output

`examples/structured_output/structured_output_agent.py` uses a Pydantic model as `output_schema`. This constrains the shape and field types of the agent result. Schema validation does not establish that the classification is factually correct, safe, or appropriate; production systems still need domain validation, authorization and human review for high-impact decisions.

## Run locally

```bash
uv sync --locked --group dev
cp .env.example .env  # fill only the credentials needed for your chosen model backend
uv run python examples/fundamentals/agent_basics.py
uv run python examples/tools/function_tools.py
uv run python examples/structured_output/structured_output_agent.py
```

The offline tests cover the pure functions, error cases, tool registration and schema validation:

```bash
uv run --no-sync python -m pytest -q
```

The tests do not invoke a model. Running the examples does make model requests and may incur API charges according to the configured provider.
