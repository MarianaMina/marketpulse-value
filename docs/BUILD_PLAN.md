# Build plan

Work one phase per Claude Code session. Start each with plan mode (Shift+Tab) and the prompt given, review the plan, then let it build. Each phase ends with green tests and a commit.

Legend: **Goal** · **Prompt** (paste into Claude Code) · **Done when** · **Talking point** (what you say in an interview)

---

## Phase 0 — Setup (½ day)
- [ ] `git init`, push to GitHub, add `.env` from `.env.example`.
- [ ] Install `uv`, Claude Code, Docker (optional).
- [ ] `claude plugin validate plugin/marketpulse-value` — fix anything it reports.
- [ ] Skim current docs for: plugins/components, skills, sub-agents, hooks, plugin-evals, Agent SDK (Python). Note anything that differs from this skeleton in `docs/DECISIONS.md`.

**Prompt:** "Read CLAUDE.md and docs/BUILD_PLAN.md. Run `uv sync` in the server folder and run the tests. Summarize which tests fail and why. Don't fix anything yet."

**Done when:** you can explain why every test fails.

---

## Phase 1 — Rules engine (1 day) ✅
**Goal:** pure, fully tested functions in `rules.py`: `screen_drops`, `compare_valuation`, `earnings_window`, `data_confidence`.

**Prompt:** "Phase 1. Implement the functions in server/src/market_data/rules.py so all tests in tests/test_rules.py pass. Add tests for edge cases you find (null change_pct, fewer than 2 peers, negative P/E, ETF with no fundamentals). No I/O in rules.py."

**Done when:** `pytest` green, ≥95% coverage on `rules.py`.

**Talking point:** "I kept every deterministic decision out of the prompt so it's unit-testable and the LLM can't drift on arithmetic."

---

## Phase 2 — Providers (1–2 days) ✅
**Goal:** `ReplayProvider` reads `tests/fixtures/replay/<day>/*.json`; `YFinanceProvider` returns the same models from live data; `get_market_backdrop` degrades to nulls on failure.

**Prompt:** "Phase 2. Implement ReplayProvider, then YFinanceProvider against providers/base.py. Write contract tests that run the same assertions against both (yfinance ones marked `@pytest.mark.live`, skipped by default). Add a `record` CLI that saves a live day into a replay fixture folder."

**Done when:** contract tests pass on replay; `uv run record --day today` creates a fixture.

**Talking point:** "Recorded days give me reproducible evals; the provider interface means I can swap data vendors."

---

## Phase 3 — MCP server (1 day) ✅
**Goal:** all tools in `server.py` wired to rules and providers; `ScanResult` schema enforced by `save_scan`.

**Prompt:** "Phase 3. Wire every tool in server.py. Tool descriptions must say what each field means and when values are null. save_scan validates against models.ScanResult and returns readable errors. Add tests using the MCP in-memory client."

**Done when:** MCP Inspector (`npx @modelcontextprotocol/inspector`) lists all tools and they return replay data; `/mcp` in `claude --plugin-dir plugin/marketpulse-value` shows `plugin:marketpulse-value:market-data` connected.

**Talking point:** tool design — small, typed, descriptive tools; resources vs tools; why `save_scan` validates instead of trusting the model.

---

## Phase 4 — Subagents (½ day) ✅
**Goal:** `news-triage` and `valuation-check` return compact JSON evidence, no verdicts.

**Prompt:** "Phase 4. Finish agents/news-triage.md and agents/valuation-check.md. Restrict tools to the market-data ones they need. Output must be a single JSON object matching the shapes in the file. Test them by hand on the replay day."

**Done when:** running a scan shows the agents in parallel and the main context only receives their JSON.

**Talking point:** context isolation — headlines are noisy, so they stay in the subagent's context window.

---

## Phase 5 — Skills (1 day) ✅
**Goal:** `scan` (done, refine), `ticker` (deep dive on one name), `watchlist` (add/remove via tool).

**Prompt:** "Phase 5. Run /marketpulse-value:scan against replay day 2026-12-14 and compare the output with skills/scan/SKILL.md line by line. List every deviation, then fix the skill or the tools. Then implement skills/ticker and skills/watchlist."

**Done when:** three skills work end to end on replay data.

**Talking point:** progressive disclosure, writing descriptions that trigger correctly, `allowed-tools`.

---

## Phase 6 — Hooks (½ day) ✅
**Goal:** enforce rules that must never break.
- `PreToolUse` on Write/Edit → block edits to `watchlist.yaml` (must go through `update_watchlist`).
- `Stop` → `check_output.py` blocks a final answer containing banned phrases, a BUY without a counter-risk, or a percent that isn't in the last `save_scan` payload.

**Prompt:** "Phase 6. Implement scripts/guard_watchlist.py and scripts/check_output.py per their docstrings, with pytest tests that feed them sample hook JSON on stdin."

**Done when:** you can demo the guard blocking an edit and the Stop hook forcing a rewrite.

**Talking point:** "Prompts are requests; hooks are guarantees."

---

## Phase 7 — Evals (1–2 days) ✅
**Goal:** measurable quality.
1. Deterministic: rules tests (done) + `evals/graders.py` checks on saved `ScanResult`s (schema valid, every number traceable to tool output, verdict consistent with the table in SKILL.md).
2. Model-graded: driver classification accuracy on labeled headlines (`evals/cases/news_classification.yaml`), voice/readability judge, guardrail refusals (`evals/cases/guardrails.yaml`).
3. Plugin evals: try `claude plugin eval init` (early access) with mocked MCP answers from the replay day; compare with the no-plugin baseline.

**Prompt:** "Phase 7. Implement evals/run_evals.py: run the scan headless with the Agent SDK against each replay day, save ScanResults, run graders, print a table and write evals/report.md. Then set up `claude plugin eval` per the current docs."

**Done when:** `run_evals.py` prints scores; you have a before/after number for at least one prompt change.

**Talking point:** the eval table in the README — "I changed X, classification accuracy went from A to B."

---

## Phase 8 — Polish (1 day) ✅
- [x] CI green (`.github/workflows/ci.yml`): lint, types, tests, deterministic evals.
- [x] README: architecture diagram, eval table, "what I'd do next".
- [x] `docs/DECISIONS.md` has 6–10 entries.

---

## Phase 9 — Scheduled scan (½–1 day) ✅
**Goal:** a GitHub Action runs the scan headless against live data and commits the rendered card as a dated file, triggered on demand (`workflow_dispatch`) rather than a standing cron, since each run spends real API tokens.

**Prompt:** "Phase 9. Add `.github/workflows/morning-scan.yml` (`workflow_dispatch` only). It installs `uv` and the Claude Code CLI, runs `claude --plugin-dir plugin/marketpulse-value -p "/marketpulse-value:scan" --output-format stream-json --verbose` with `MARKETPULSE_PROVIDER=yfinance` and `ANTHROPIC_API_KEY` from repo secrets, extracts the final rendered answer from the stream the way `evals/run_evals.py` already does, and writes it to `docs/scans/<date>.md`. Commit and push that file with `contents: write` permission and the workflow's own token (`github-actions[bot]` as the git author). If every quote comes back null — `yfinance` down, or a market holiday — log it and skip the commit instead of writing a degraded card."

**Done when:** triggering `workflow_dispatch` (with `ANTHROPIC_API_KEY` set as a repo secret) produces a new file under `docs/scans/` and a commit on `main`; a run with no real drops still produces a sensible (not empty, not fabricated) file. A cron trigger can be added later if you actually want it running unattended every morning.

**Talking point:** "the same headless invocation `evals/run_evals.py` already proved out, just writing a markdown file instead of running a grader — no new integration, only a new trigger, and on-demand rather than scheduled so a demo project doesn't rack up a standing API bill."

## Stretch
- Remote (HTTP) MCP server so the plugin also works as a claude.ai connector.
- Prompt caching and cost tracking per scan.
