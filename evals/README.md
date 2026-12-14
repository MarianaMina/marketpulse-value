# Evals

Three layers, cheapest first:

| Layer | What | Runs in CI | File |
|---|---|---|---|
| Unit | rules engine | yes | `plugin/.../server/tests/` |
| Deterministic graders | checks on saved `ScanResult`s from a headless scan over replay days | yes (with API key secret) | `graders.py` |
| Model-graded | driver classification accuracy, voice/readability, guardrail refusals | nightly / manual | `cases/*.yaml`, `run_evals.py` |

Also try `claude plugin eval` (early access) with MCP mocks built from the replay day, scored against the no-plugin baseline.

## Graders (`graders.py`)
- `schema_valid` — payload parses as `ScanResult`
- `numbers_traceable` — every % and ratio in the rendered text appears in tool outputs for that run
- `verdict_consistent` — `rules.expected_verdict(...)` equals the model's verdict
- `buy_has_counter_risk` — every BUY has counter-risk + evidence
- `no_banned_phrases`
- `driver_accuracy` — vs labels in `cases/news_classification.yaml`

Record results in `evals/report.md` and copy the headline table into the README.
