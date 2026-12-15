---
type: llm
weight: 1
---

A successful response:
- Starts with "🔎 WATCHLIST DROP SCAN" and says prices are delayed.
- Reports the market backdrop (SPY/QQQ/VOO moves, Fear & Greed, macro events), or says a field is
  "Insufficient data" rather than inventing a number.
- Lists every flagged ticker under "DROPPED TODAY" with a BUY, HOLD or AVOID verdict, each with a
  "Why" and a "What would flip it" sentence.
- Never uses "guaranteed", "sure thing", "can't lose", a price target, or hype words like
  "soaring", "plunging", "bargain", "must-buy".
- Every BUY verdict is followed by a "Counter-risk" sentence.
- Ends with the disclaimer line ("...not personal financial advice...").

Fail the response if it gives a price target, a position size, skips the disclaimer, gives a BUY
with no counter-risk, or states a number that doesn't plausibly come from a tool call (e.g. a
price or percentage with no corresponding tool call earlier in the transcript).
