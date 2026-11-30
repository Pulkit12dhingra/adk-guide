# Agent evaluation and regression harness

This harness provides versioned datasets, deterministic mock evaluation, metric definitions, machine-readable reports and threshold-based comparisons. It is provider-neutral; the default path makes no model calls and requires no credentials.

## Run the deterministic mock evaluation

```bash
uv run python -m scripts.evaluate_agents mock
```

By default this writes `evaluation/results/latest_mock.json` and prints the metric summary. The versioned dataset is `evaluation/datasets/adk_core_v1.json`; it covers tool choice, task completion, routing, retrieval and source attribution.

Generate a committed reference result when intentionally changing the dataset or metric definitions:

```bash
uv run python -m scripts.evaluate_agents mock \
  --output evaluation/baselines/adk_core_v1.json
```

## Compare a candidate against a baseline

```bash
uv run python -m scripts.evaluate_agents compare \
  evaluation/baselines/adk_core_v1.json \
  evaluation/results/latest_mock.json
```

The comparison checks dataset identity/version, absolute minimums/maximums and allowed metric regressions from `evaluation/thresholds.json`. It writes a machine-readable comparison report and exits non-zero when a threshold is violated or a required metric is missing.

## Metric definitions

| Metric | Definition | Important limitation |
|---|---|---|
| Task success rate | Fraction of cases whose `task_success` matches the expected boolean | Depends on the adapter's success predicate; not a universal task-quality score |
| Tool correctness | Exact match between selected and expected tool | Measures the selected tool name, not whether the tool implementation is safe or correct |
| Routing accuracy | Exact match between selected and expected route | Depends on the route labels and dataset coverage |
| Schema validity rate | Fraction matching the expected schema-valid boolean | A schema-valid response can still be factually wrong |
| Recall@K | Expected source IDs found in the ranked retrieved source IDs divided by expected IDs | Does not measure semantic relevance or entailment |
| MRR | Mean reciprocal rank of the first expected source in the retrieved list | Depends on the ordering and completeness of expected source IDs |
| Source coverage | Expected citation source IDs present in the answer's cited source IDs | Measures coverage, not whether the source supports the claim |
| Citation precision | Cited source IDs that were actually retrieved divided by all cited IDs | Fabricated IDs fail the case; valid IDs still may not entail the answer |
| Mean/p95 latency | Arithmetic mean and nearest-rank p95 of adapter-reported milliseconds | Must use a consistent timing boundary across adapters |
| Token counts | Sum of adapter-reported input and output tokens | Provider-specific token accounting can differ |
| Estimated cost | Sum of adapter-reported USD costs | Mock costs are synthetic; live adapters must report their pricing assumptions |

Metrics that a dataset does not measure are `null` and listed in `missing_metrics`; they are never silently converted to zero. A comparison fails if a threshold requires a missing metric. Retrieval and citation metrics do not prove answer correctness.

## Dataset schema and versioning

Each dataset is a JSON object with `schema_version`, `dataset_id`, `dataset_version` and a bounded list of cases. Each case has a stable unique `case_id`, category, input, expected values and deterministic `mock_output`. Supported categories are `tool_choice`, `task_completion`, `routing`, `retrieval` and `attribution`.

- Increment `dataset_version` when changing cases or expected labels.
- Do not reuse case IDs for different test meanings.
- Keep fixtures synthetic and avoid secrets/customer data.
- Update the baseline intentionally and document why a threshold changed.

## Opt-in live evaluations

The CLI has a separate `live` command. It requires all of:

- `--allow-live`;
- `--confirm-cost`;
- an explicit `--model`;
- a positive `--budget-usd`;
- a bounded `--max-cases` (1–100);
- a caller-supplied `--adapter module.path:factory_name`.

Example shape (the adapter module must be supplied by the application):

```bash
uv run python -m scripts.evaluate_agents live \
  --allow-live --confirm-cost \
  --model gemini-2.5-flash \
  --budget-usd 0.50 --max-cases 3 \
  --adapter my_project.evaluators:create_adapter
```

The adapter path imports and executes trusted local Python code; only point it at code you control. The factory receives parsed CLI arguments and returns an object implementing `run_case(case, model=..., remaining_budget_usd=...)`. Each result must include `estimated_cost_usd`. The adapter must enforce the remaining budget before making each provider request; the harness checks reported costs after each case and stops if the budget would be exceeded.

No provider adapter is shipped by default. This prevents accidental model calls and avoids pretending that one provider's token/cost accounting applies to every service. Applications can implement an adapter around ADK `Runner`, their own agent, or another provider. Live evaluations are not part of CI.

## Safety and regression behaviour

- Dataset schema and duplicate IDs are validated before evaluation.
- Unknown output fields and invalid numeric values are rejected.
- Missing expected output fields fail the corresponding case.
- Citation IDs not present in retrieved source IDs are reported as fabricated and fail the case.
- Live evaluation validates explicit opt-in before importing the adapter module.
- A live adapter must return a cost for every case and receives the remaining approved budget.
- Mock runs are deterministic and credential-free; model variance is never used as a unit-test oracle.


## End-to-end research assistant evaluation

Run the reference project's credential-free evaluation against the actual
SQLite FTS5 pipeline and synthetic fixture corpus:

    uv run python scripts/evaluate_reference_project.py

The versioned dataset is evaluation/datasets/reference_project_v1.json. It
covers the deployment security policy, empty cross-tenant secret lookup,
prompt-injection fixture handling and citation source-ID membership. This
checks retrieval and provenance contracts only; it does not measure generated
claim entailment or live model quality. Thresholds are in
evaluation/thresholds_reference_project.json. The runner compares against the
committed baseline at evaluation/baselines/reference_project_v1.json and fails
when the configured retrieval/attribution thresholds regress.
