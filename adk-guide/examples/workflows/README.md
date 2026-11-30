# Workflow examples

- `workflow_patterns.py` — credential-free sequential, fan-out/fan-in, conditional routing and bounded-loop patterns.
- `human_approval.py` — host-side extraction, review and pause/resume handling for ADK `adk_request_confirmation` interrupts.

Run the deterministic workflow examples with:

```bash
uv run python examples/workflows/workflow_patterns.py
uv run --no-sync python -m pytest tests/test_workflow_patterns.py tests/test_human_approval.py -q
```

The human-approval adapter is exercised against a deterministic fake model and the real ADK runner. The separate Blog 06 CLI demonstrates the model-backed flow and requires provider credentials. The terminal reviewer ID is illustrative only; production applications must inject authenticated reviewer identity and protect the approval transport. See [the human approval guide](../../docs/human-approval.md).
