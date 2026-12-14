# Frontend (Phase 8)

Two panes:
- **Chat** — streams `/chat` over SSE; shows tool activity ("checking NVDA news…") as small status lines.
- **Today's scan** — cards rendered from `/scans/latest`: ticker, move vs fund, verdict chip, four check icons, evidence with source/time, "what would flip it", confidence, disclaimer footer.

Start with plain HTML + JS (one `index.html`) so the focus stays on the agent; move to Next.js only if you want the extra polish. Use the `frontend-design` guidance in Claude Code for a non-generic look.
