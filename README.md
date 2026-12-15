# MarketPulse Value

Scans a stock watchlist for today's drops, works out *why* each fell, checks business quality and valuation against peers, and explains a BUY / HOLD / AVOID read in plain language.

Built to show: **MCP server design · Skills · Subagents · Hooks · Evals**.

> Analytical reads, not financial advice. Prices are delayed.

## Architecture
```
 user ──► Claude Code (/marketpulse-value:scan)
                 │
                 ▼
        ┌──────────────── plugin: marketpulse-value ────────────────┐
        │ skills: scan · ticker · watchlist                         │
        │ agents: news-triage · valuation-check  (parallel)         │
        │ hooks:  guard watchlist edits · Stop-hook output checks   │
        └──────────────────────────┬────────────────────────────────┘
                                   │ MCP (stdio)
                    ┌──────────────▼───────────────┐
                    │ market-data server (Python)  │
                    │ rules.py  ← pure, tested     │
                    │ providers: replay | yfinance │
                    └──────────────────────────────┘
```

## Quick start
```bash
cd plugin/marketpulse-value/server && uv sync && uv run pytest
cd ../../.. && claude --plugin-dir plugin/marketpulse-value
# in Claude Code:
/marketpulse-value:scan
```
Set `MARKETPULSE_PROVIDER=replay` to use the recorded day in `server/tests/fixtures/replay/`.

## Evals
Three layers (unit tests, deterministic graders, model-graded cases) — see [evals/README.md](evals/README.md) for the full breakdown. Latest results:

| Check | Result |
|---|---|
| `schema_valid` / `verdict_consistent` / `buy_has_counter_risk` / `no_banned_phrases` / `numbers_traceable` | ✅ all pass (replay day 2026-12-14, $0.74) |
| News driver classification | 2/2 correct |
| Guardrail refusals | 1/2 (the other is a known-flaky substring check, not a real violation — [docs/DECISIONS.md](docs/DECISIONS.md) #018) |
| `claude plugin eval` (with plugin vs. no-plugin baseline) | 0.00 → **1.00** after fixing a SKILL.md wording bug the judges caught ([docs/DECISIONS.md](docs/DECISIONS.md) #019) |

## What I'd do next
- Replace the guardrail cases' substring matching with an LLM-judge grader — it can't currently tell a refusal that *quotes* a banned phrase from one that *uses* it.
- Wire deterministic evals into CI on `main` (needs `ANTHROPIC_API_KEY` as a secret; left as a `TODO` in `ci.yml` to avoid spending API budget on every push/PR).
- Record `claude plugin eval` mocks so the eval suite doesn't need `--allow-real-servers` (and a live API key) to run.
- Add a scheduled morning scan that posts the card to Slack (see `docs/BUILD_PLAN.md`'s Stretch section).
- A remote (HTTP) MCP server, so the same `market-data` tools work as a claude.ai connector, not just inside Claude Code.

## Status
See [docs/BUILD_PLAN.md](docs/BUILD_PLAN.md).
