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
