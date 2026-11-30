# Example catalogue

`manifest.json` is the machine-readable index of every code sample in this repository. It records the language, path, status, prerequisites, environment variables, intended run command and validation mode.

## Status values

- `ready-for-behavioural-tests`: setup is known, but the example still needs automated behaviour tests before being considered fully verified.
- `optional`: requires an optional dependency extra, local server or cloud account.
- `needs-migration`: the sample needs an API/runtime migration before it can be treated as current.
- `blocked`: no supported run command is claimed until a dependency or build path is resolved.

## Validation modes

- `python_compile`: parse the Python source to catch syntax errors. This does not import or execute the sample.
- `deferred`: build/run validation belongs to the relevant language migration task.

Run the validator from the `adk-guide/` directory:

```bash
uv run --no-sync python scripts/validate_examples.py
```

The validator checks duplicate IDs, allowed language/status/validation values, path containment and existence, environment-variable declarations against `.env.example`, runnable/blocked command consistency and Python syntax. It deliberately does not execute samples, start subprocesses, connect to external services or call models.

## New ADK 2.x examples

The `fundamentals/`, `tools/` and `structured_output/` folders contain current Python examples using `Agent`, `FunctionTool` and Pydantic-backed `output_schema`. Tool implementations are deterministic and independently testable. The weather function uses fixtures only; it is not a live weather API.

The `sessions/` and `memory/` folders demonstrate scoped state, persistent sessions and SQLite-backed memory. Persistent SQLAlchemy sessions require `uv sync --locked --group dev --extra db`; SQLite memory uses the core dependency. The SQLite memory implementation currently does not support individual memory deletion.

When adding an example, update this manifest in the same PR and add a test/validation path appropriate to the language. Never mark a sample ready solely because it compiles or imports.
