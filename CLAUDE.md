# MarketPulse Value

A Claude Code plugin plus a web chat app that scans a stock watchlist for daily drops and explains them with a value-investing lens. Portfolio project showing MCP, skills, subagents, hooks and evals.

## Golden rule
**Code does arithmetic and rules. The model does judgment and explanation.**
Thresholds, peer medians, pass/fail checks and schema validation live in Python (`rules.py`) and are exposed as MCP tools. Prompts never ask the model to compute numbers.

## Layout
- `plugin/marketpulse-value/` — the Claude Code plugin (installable on its own)
  - `.claude-plugin/plugin.json`, `.mcp.json`
  - `skills/` — `scan`, `ticker`, `watchlist`
  - `agents/` — `news-triage`, `valuation-check`
  - `hooks/hooks.json` + `scripts/` — guard and output checks
  - `server/` — Python MCP server `market-data` (MCPServer, SDK 2.x)
    - `src/market_data/rules.py` — pure functions, no I/O
    - `src/market_data/models.py` — pydantic models, incl. `ScanResult`
    - `src/market_data/providers/` — `replay` (fixtures) and `yfinance`
    - `src/market_data/config/watchlist.yaml`
- `evals/` — deterministic and LLM-graded evals over recorded market days
- `app/backend/` — FastAPI + Claude Agent SDK, loads the plugin
- `app/frontend/` — chat UI that renders `ScanResult` as cards
- `docs/BUILD_PLAN.md` — the phased plan; work one phase at a time

## Commands
- Server tests: `cd plugin/marketpulse-value/server && uv run pytest`
- Lint/format: `uv run ruff check . && uv run ruff format .`
- Type check: `uv run mypy src`
- Run MCP server in replay mode: `MARKETPULSE_PROVIDER=replay MARKETPULSE_REPLAY_DAY=2026-12-14 uv run market-data`
- Validate plugin: `claude plugin validate plugin/marketpulse-value`
- Try plugin locally: `claude --plugin-dir plugin/marketpulse-value`
- Evals: `uv run python evals/run_evals.py`
- App: `cd app/backend && uv run uvicorn main:app --reload`

## Conventions
- Python 3.12, `uv`, type hints everywhere, pydantic v2 models at every tool boundary.
- Every MCP tool returns JSON with `fetched_at` (ISO 8601 with timezone) and `delayed: true` for market data.
- Missing values are `null`, never `0` or a guess. Rules treat `null` as "insufficient data".
- `rules.py` has no network, no clock, no randomness. Pass `now` in as an argument.
- Providers implement `providers/base.py::MarketDataProvider`. Tests and evals use `replay` only; never hit the network in tests.
- Tool names are final: the skill's `allowed-tools` depends on them (`mcp__plugin_marketpulse-value_market-data__<tool>`).

## Workflow for Claude
1. Read `docs/BUILD_PLAN.md` and work only on the phase named in the request.
2. Write or update tests first; existing tests in `server/tests/` are the spec — do not weaken them to make them pass. Ask if a test seems wrong.
3. Run tests and the linter before saying a phase is done.
4. When a phase is done, tick it in `docs/BUILD_PLAN.md` and add a short entry to `docs/DECISIONS.md` (what, why, alternative rejected).

## Don't
- Don't add web scraping inside skills; anything from the web goes through an MCP tool with graceful failure.
- Don't edit `config/watchlist.yaml` except through the `update_watchlist` tool.
- Don't commit API keys. Use `.env` (gitignored) and `.env.example`.
- Don't produce price targets, position sizes or "guaranteed" language anywhere, including test fixtures' expected outputs.
