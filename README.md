# MarketPulse Value

Scans a stock watchlist for today's drops, works out *why* each fell, checks business quality and valuation against peers, and explains a BUY / HOLD / AVOID read in plain language.

Built to show: **MCP server design · Skills · Subagents · Hooks · Evals · Agent SDK app**.

> Analytical reads, not financial advice. Prices are delayed.

## Architecture
```
 user ──► Claude Code (/marketpulse-value:scan)      user ──► Web chat (app/)
                 │                                             │ Agent SDK
                 ▼                                             ▼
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
_TODO (Phase 7): results table._

## Status
See [docs/BUILD_PLAN.md](docs/BUILD_PLAN.md).
