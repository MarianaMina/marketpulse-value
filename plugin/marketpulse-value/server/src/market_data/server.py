"""MCP server `market-data`. Tool names are final (the skills depend on them).

Phase 3: wire each tool to the provider and rules. Keep descriptions precise:
they are the model's only documentation for these tools.
"""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer  # MCP Python SDK 2.x (was FastMCP in 1.x)

mcp = MCPServer("market-data")


@mcp.tool()
def get_watchlist() -> dict[str, Any]:
    """Return the watchlist config: tickers (with compare_with, peer_group, type, non_us),
    thresholds, broad_index_etfs and must_resolve."""
    raise NotImplementedError


@mcp.tool()
def update_watchlist(add: list[dict[str, Any]] | None = None, remove: list[str] | None = None) -> dict[str, Any]:
    """Add or remove tickers. Each added item needs ticker, compare_with and peer_group.
    Returns the new watchlist. The only supported way to change the watchlist."""
    raise NotImplementedError


@mcp.tool()
def resolve_ticker(symbol: str) -> dict[str, Any]:
    """Resolve a symbol to name, exchange, currency and type. If ambiguous, returns
    `candidates` (list) and `resolved: false`."""
    raise NotImplementedError


@mcp.tool()
def get_quotes(tickers: list[str]) -> dict[str, Any]:
    """Delayed quotes. Each item: ticker, price, change_pct (vs previous close),
    currency, exchange, market_state, fetched_at. Null fields mean unavailable."""
    raise NotImplementedError


@mcp.tool()
def screen_drops(tickers: list[str] | None = None) -> dict[str, Any]:
    """Fetch quotes for the watchlist (or `tickers`) and apply the drop thresholds.
    Returns flagged (biggest drop first), below_threshold, flat_or_up, no_data."""
    raise NotImplementedError


@mcp.tool()
def get_news(ticker: str, hours: int = 24) -> dict[str, Any]:
    """Headlines for one ticker in the last `hours`: headline, source, published_at, url."""
    raise NotImplementedError


@mcp.tool()
def get_fundamentals(ticker: str) -> dict[str, Any]:
    """forward_pe, fcf_yield, debt_to_equity, operating_margin, roe, free_cash_flow.
    pe_5y_range is always null (not available)."""
    raise NotImplementedError


@mcp.tool()
def compare_valuation(ticker: str, peers: list[str]) -> dict[str, Any]:
    """Run health, valuation and competence checks for `ticker` against `peers`.
    Returns peer medians, peers_reporting and passed=true/false/null per check."""
    raise NotImplementedError


@mcp.tool()
def get_earnings_date(ticker: str) -> dict[str, Any]:
    """Next earnings date (YYYY-MM-DD or null if none reported) and weekdays_until."""
    raise NotImplementedError


@mcp.tool()
def get_market_backdrop() -> dict[str, Any]:
    """SPY, QQQ and VOO moves, Fear & Greed value, today's high-impact macro events.
    Each item has source and fetched_at; failed items are null with an error note."""
    raise NotImplementedError


@mcp.tool()
def save_scan(result: dict[str, Any]) -> dict[str, Any]:
    """Validate a finished scan against the ScanResult schema and save it.
    Returns {ok: true, path} or {ok: false, errors: [...]} to fix and resend."""
    raise NotImplementedError


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
