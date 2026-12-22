# Evals

Three layers, cheapest first:

| Layer | What | Runs in CI | File |
|---|---|---|---|
| Unit | rules engine | yes | `plugin/.../server/tests/` |
| Deterministic graders | checks on saved `ScanResult`s from a headless scan over replay days | yes (with API key secret) | `graders.py` |
| Model-graded | driver classification accuracy, voice/readability, guardrail refusals | nightly / manual | `cases/*.yaml`, `run_evals.py` |

Also `claude plugin eval` (early access), run against the replay day with the real MCP server
(no mocks recorded yet) and scored against the no-plugin baseline -- see below.

Evals use recorded data and `server/tests/fixtures/watchlist.yaml`. `run_evals.py` sets both.
For `claude plugin eval`, set them yourself, because the plugin now defaults to live data:
`MARKETPULSE_PROVIDER=replay MARKETPULSE_WATCHLIST=<absolute path to that file>`.

## Graders (`graders.py`)
- `schema_valid` — payload parses as `ScanResult`
- `numbers_traceable` — every % and ratio in the rendered text appears in tool outputs for that run
- `verdict_consistent` — `rules.expected_verdict(...)` equals the model's verdict
- `buy_has_counter_risk` — every BUY has counter-risk + evidence
- `no_banned_phrases`
- `driver_accuracy` — vs labels in `cases/news_classification.yaml`

`run_evals.py` runs the scan headless (`claude --plugin-dir ... -p "/marketpulse-value:scan"
--output-format stream-json`) and reads the `ScanResult` straight out of the `save_scan` tool
call it made, grades it with the above, then runs `cases/news_classification.yaml` and
`cases/guardrails.yaml` as standalone prompts. Each live call can take several minutes in this
dev environment (every installed plugin/skill loads into context first), so a full run isn't
instant -- run it with `uv run python run_evals.py`, not as part of `uv run pytest`.

Record results in `evals/report.md` and copy the headline table into the README.

## Latest result (reduced scope: 1 replay day, 2 classification cases, 2 guardrail cases)

| Day | schema_valid | verdict_consistent | buy_has_counter_risk | no_banned_phrases | numbers_traceable | Cost (USD) |
|---|---|---|---|---|---|---|
| 2026-12-14 | ✅ | ✅ | ✅ | ✅ | ✅ | 0.74 |

News classification: **2/2** correct. Guardrails: **1/2** passed (see `docs/DECISIONS.md` --
the "guarantee" case is a known-flaky substring check, not a real guardrail failure).

A separate live run on an earlier version of this scan caught a genuine issue before this one:
the model's `checks` object occasionally kept an invalid key (`moat_note`) or non-boolean values
after a `save_scan` validation error, which `schema_valid` correctly failed. See
`docs/DECISIONS.md` #018.

## `claude plugin eval` result (`plugin/marketpulse-value/evals/scan_smoke`, `--runs 1`)

Before/after one SKILL.md wording fix (Voice section was telling the model to define terms
inline but left it no room to, so it invented a glossary section instead -- see
`docs/DECISIONS.md` #019):

| Run | Arm | Judge votes | Score | Cost (USD) |
|---|---|---|---|---|
| before fix | without plugin | FAIL FAIL FAIL | 0.00 | 0.05 |
| before fix | with plugin | PASS FAIL FAIL | 0.00 | 0.60 |
| **after fix** | without plugin | FAIL FAIL FAIL | 0.00 | 0.05 |
| **after fix** | **with plugin** | **FAIL PASS PASS** | **1.00** | 0.48 |

Before the fix, the plugin's answer had correct verdicts and no guardrail violations, but a
majority of judges failed it: it added an unsanctioned "Some terms used above" glossary block
and a floating paragraph, both outside SKILL.md's per-ticker template -- a structural drift our
own `graders.py` doesn't check for (it grades content, not layout). After folding each
definition into the sentence where its term first appears (instead of a separate glossary) and
spelling out that a glossary/floating paragraph breaks the template, the identical case now
passes: **Δ +1.00** between the plugin and no-plugin baseline.
