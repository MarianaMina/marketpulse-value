---
name: watchlist
description: Show, add or remove tickers on the scan watchlist. Use for "add ASML to my watchlist", "remove TSLA", "what's on my watchlist", or /marketpulse-value:watchlist.
disable-model-invocation: true
---

# Manage the watchlist

TODO(phase 5). Outline:

1. `get_watchlist` and show it grouped by peer group.
2. To add: `resolve_ticker` first; show name, exchange, currency and type and ask the user to confirm. Ask for the comparison fund and peer group, offering the existing groups as choices.
3. Call `update_watchlist` with the change. Never edit the YAML file directly (a hook blocks it).
4. Confirm what changed in one line.
