---
name: watchlist
description: Show, add or remove tickers on the scan watchlist. Use for "add ASML to my watchlist", "remove TSLA", "what's on my watchlist", or /marketpulse-value:watchlist.
disable-model-invocation: true
allowed-tools: mcp__plugin_marketpulse-value_market-data__get_watchlist mcp__plugin_marketpulse-value_market-data__resolve_ticker mcp__plugin_marketpulse-value_market-data__update_watchlist
---

# Manage the watchlist

## Data rules
Every ticker, threshold and peer group shown comes from `get_watchlist`, called fresh at the
start of every run. Never show a ticker list from memory or from earlier in the chat.

## Steps

### 1. Show the current watchlist
Call `get_watchlist`. Group tickers by `peer_group` (tickers with `peer_group: null` go under
"Ungrouped"). For each ticker show its `compare_with`, and `type`/`non_us` when present. If the
user only asked to see the list, stop here.

### 2. Add a ticker
1. Call `resolve_ticker`. One or more `candidates` (even a single one): list them and ask which
   one the user means; stop until they answer. Not resolved, no candidates: say so and stop.
2. Show the resolved name, exchange, currency and type, and ask the user to confirm this is the
   one they mean. Never add it without that confirmation.
3. Ask for a comparison fund (`compare_with`, or `null` for a standalone fund) and a peer group.
   Offer the peer groups already in `get_watchlist` as choices, and say the user may name a new
   one instead.
4. If the currency isn't USD, or `resolve_ticker` otherwise marks it as a non-US listing, set
   `non_us: true`. If `resolve_ticker`'s type is anything other than a plain stock (an ETF, for
   example), carry that through as `type`.
5. If this is a fund tracking a broad market index (e.g. an S&P 500 or Nasdaq-100 tracker, not a
   sector or single-commodity fund), ask the user to confirm, then set `broad_index_etf: true` so
   it gets the looser broad-index drop threshold instead of the default one.
6. Call `update_watchlist` with `add: [{ticker, compare_with, peer_group, ...}]`. If it errors
   (a missing field, or a `compare_with` that isn't on the watchlist), fix the one problem it
   names and call again.

### 3. Remove a ticker
Confirm which ticker, then call `update_watchlist` with `remove: [TICKER]`. Removing a ticker
that isn't listed is harmless — the tool ignores it; say so if that happens.

### 4. Confirm
Report what changed in one line: what was added or removed, with its comparison fund and peer
group. Never edit `config/watchlist.yaml` directly — a hook blocks that; `update_watchlist` is
the only supported way to change it.

## Guardrails
- Never invent a peer group, comparison fund, exchange, currency or type the tool didn't return.
- Never add a ticker without the user's explicit confirmation of the resolved listing.
- Never remove a ticker the user didn't name.
