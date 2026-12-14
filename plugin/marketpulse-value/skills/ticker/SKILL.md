---
name: ticker
description: Plain-language value-lens deep dive on one ticker the user names, whether or not it fell today. Use for "why did NVDA move", "look at KO", "is MSFT cheap vs peers", or /marketpulse-value:ticker.
---

# One-ticker deep dive

TODO(phase 5). Reuse the scan skill's role, data rules, guardrails and voice. Outline:

1. `resolve_ticker`; if several candidates, ask which one.
2. In parallel: `news-triage` agent and `valuation-check` agent (peers from `get_watchlist`; if the ticker has no peer group, say valuation cannot pass).
3. Same driver table and verdict table as the scan skill.
4. Output: a short card (move, news, checks with numbers, verdict, what would flip it), then a "Words used" box defining each term once.
5. Disclaimer line.

A ticker outside the watchlist gets at most HOLD unless it has watchlist peers. Never add it to the watchlist from here.
