# Decisions

One entry per significant choice: what, why, alternative rejected.

## 001 — Deterministic rules live in code, not the prompt
**What:** thresholds, peer medians, valuation pass/fail and earnings windows are Python functions exposed as MCP tools.
**Why:** unit-testable, no arithmetic drift, prompts stay short.
**Rejected:** describing the rules in SKILL.md and trusting the model to apply them.

## 002 — Watchlist is config served by a tool
**What:** `config/watchlist.yaml`, read by `get_watchlist`, changed only by `update_watchlist`; a PreToolUse hook blocks direct edits.
**Why:** the original prompt edited its own instructions, which is fragile and unreviewable.

## 003 — Valuation check evaluates P/E and FCF yield independently
**What:** in `compare_valuation`, the P/E-vs-peers check and the FCF-yield-vs-peers check each only run if peers reporting *that* metric meet `MIN_PEERS`; the valuation passes if either available check passes. Only when neither metric has enough peers does it fail with "not enough peers".
**Why:** a ticker's peers rarely all report both metrics (e.g. negative P/Es get excluded from the P/E peer set); requiring both metrics to individually clear `MIN_PEERS` would fail cheap, well-covered names just because one metric was thin.
**Rejected:** requiring both metrics to have `MIN_PEERS` peers before evaluating either.

## 004 — Replay fixtures split across six files, each independently optional
**What:** `tests/fixtures/replay/<day>/` holds `quotes.json`, `news.json`, `fundamentals.json`, `earnings.json`, `backdrop.json`, `resolve.json`. `ReplayProvider` treats a missing file (or a missing ticker inside one) as "not recorded," returning nulls, not an error. Only a missing *day directory* raises. A shared `_fetched_at` falls back to `quotes.json`'s timestamp when another file is absent, so every field still carries a consistent, non-clock-based time.
**Why:** a day recorded early in the project (or a hand-written synthetic day) won't have every file yet; providers must degrade the same way the rules do (null, never guess), and the replay day's own clock must never depend on `datetime.now()`, or two test runs of the same fixture could disagree.
**Rejected:** one big JSON file per day — harder to hand-edit a single ticker's fundamentals for a test scenario, and forces every tool to pay for parsing data it didn't ask for.

## 005 — debt_to_equity normalized from yfinance's percentage to a plain ratio
**What:** `YFinanceProvider.get_fundamentals` divides `info["debtToEquity"]` by 100 before returning it, since yfinance reports it as e.g. `84.3` (meaning a ratio of 0.843), but `rules.compare_valuation` and all test fixtures use the plain-ratio convention (`0.5`, threshold `1.5x`).
**Why:** confirmed by inspecting a live response (AAPL: `debtToEquity: 84.286`, i.e. ~0.84); passing it through unconverted would make every health check fail or pass for the wrong reason without erroring, which is worse than an exception.
**Rejected:** changing rules.py's health check to expect the percentage scale instead — rules.py is the pure, already-tested contract; the provider adapts to it, not the other way around.

## 006 — Fear & Greed and macro calendar left null in get_market_backdrop
**What:** `YFinanceProvider.get_market_backdrop` returns real SPY/QQQ/VOO change_pct but `fear_greed: null` and `macro_events: []` with an explanatory `error`, instead of scraping a source for them.
**Why:** CLAUDE.md rules out web scraping, and no automated-access-friendly free API for either was confirmed within Phase 2's scope; a null with a clear reason is honest, a scraped guess is not.
**Rejected:** scraping CNN's Fear & Greed page — fragile, and of uncertain standing under that site's terms.

## 007 — save_scan's verdict-consistency check accepts either earnings state
**What:** `ScanResult`'s validator checks `verdict` against `rules.expected_verdict(driver, checks, earnings_blocked)` for *both* `earnings_blocked` values and accepts the verdict if it matches either. `DroppedEntry` has no `earnings_blocked` field, so the validator can't know the real one.
**Why:** `earnings_blocked` only changes the outcome in exactly one case — driver "noise" with every check `True` (BUY vs. HOLD). Accepting either possible result still catches every real mistake (AVOID on noise, BUY on deterioration, BUY with a failed check, etc.) without inventing a field no caller needs.
**Rejected:** adding `earnings_blocked` to `DroppedEntry` just so the validator could do an exact match — extra schema surface for the skill to fill in correctly, for a check that's already airtight without it.

## 008 — update_watchlist validates compare_with but not peer_group
**What:** adding a ticker with a `compare_with` that isn't already on the watchlist (and isn't another ticker in the same `add` call) raises `ToolError`. `peer_group` is stored as given, with no check against existing groups.
**Why:** a dangling `compare_with` silently breaks `screen_drops`'s comparison-fund lookup (the fund's quote never gets fetched), which is worse than refusing the edit. `peer_group` is just a label `compare_valuation` callers choose peers from; a new or misspelled group doesn't break anything, it just starts (or fails to join) a cohort.
**Rejected:** validating peer_group against a fixed enum — the whole point of peer groups is that the model/user can introduce one for a new sector without a code change.
