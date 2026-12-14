"""FastAPI backend for the web chat. Phase 8.

TODO:
- On startup, create Claude Agent SDK options with the plugin at
  ../../plugin/marketpulse-value loaded (check current SDK docs for the plugin option),
  allowed tools limited to the market-data MCP tools + Agent.
- POST /chat  {message, session_id?}  -> SSE stream of text deltas and tool events.
- POST /scan  -> runs "/marketpulse-value:scan", streams progress, returns ScanResult.
- GET  /scans/latest -> last saved ScanResult JSON (from MARKETPULSE_SCAN_DIR).
- GET  /health
- Serve ../frontend as static files.
Never expose ANTHROPIC_API_KEY to the browser.
"""

from fastapi import FastAPI

app = FastAPI(title="MarketPulse Value")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
