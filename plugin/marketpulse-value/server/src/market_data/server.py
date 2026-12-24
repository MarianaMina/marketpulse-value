"""MCP server `market-data`. Tool names are final (the skills depend on them).

Every tool fetches through `providers.get_provider()` (replay or yfinance, picked by
MARKETPULSE_PROVIDER) and leaves arithmetic and pass/fail checks to rules.py. Tools
never compute a number themselves; they fetch, apply rules.py, and shape the result.
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer  # MCP Python SDK 2.x (was FastMCP in 1.x)
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import ValidationError, WithJsonSchema

from . import rules
from .models import ScanResult
from .providers import get_provider
from .render import render_scan_markdown
from .watchlist_config import CONFIG_PATH, load_user_config, save_config, user_path

mcp = MCPServer("market-data")

DEFAULT_SCAN_DIR = Path(__file__).resolve().parents[2] / "scans"
REQUIRED_ADD_KEYS = {"ticker", "compare_with", "peer_group"}


def _scan_dir() -> Path:
    return Path(os.environ.get("MARKETPULSE_SCAN_DIR", str(DEFAULT_SCAN_DIR)))


def _mark_sample(response: dict[str, Any]) -> dict[str, Any]:
    """Recorded days are made-up sample data; say so, so no one reads them as real prices."""
    if os.environ.get("MARKETPULSE_PROVIDER", "replay") == "replay":
        return {**response, "sample_data": True}
    return response


def _market_data(response: dict[str, Any], fetched_at: datetime) -> dict[str, Any]:
    """The fields every market data response carries: fetched_at, delayed, sample_data."""
    return _mark_sample({**response, "fetched_at": fetched_at.isoformat(), "delayed": True})


@mcp.tool()
def get_watchlist() -> dict[str, Any]:
    """Return the watchlist config: tickers (with compare_with, peer_group, type, non_us),
    thresholds, broad_index_etfs and must_resolve."""
    return load_user_config(CONFIG_PATH)


@mcp.tool()
def update_watchlist(
    add: list[dict[str, Any]] | None = None, remove: list[str] | None = None
) -> dict[str, Any]:
    """Add or remove tickers. Each added item needs ticker, compare_with and peer_group;
    pass broad_index_etf: true to flag it for the looser broad-index drop threshold.
    Adding a ticker also clears it from must_resolve, since add is how a resolved listing
    gets confirmed. Returns the new watchlist. The only supported way to change the watchlist."""
    config = load_user_config(CONFIG_PATH)
    tickers: dict[str, Any] = config["tickers"]
    add_tickers = {item.get("ticker") for item in add or []}

    for item in add or []:
        missing = REQUIRED_ADD_KEYS - item.keys()
        if missing:
            raise ToolError(
                f"add item {item.get('ticker', '?')} is missing required field(s): "
                f"{', '.join(sorted(missing))}"
            )
        ticker = item["ticker"]
        compare_with = item.get("compare_with")
        if compare_with and compare_with not in tickers and compare_with not in add_tickers:
            raise ToolError(
                f"compare_with '{compare_with}' for {ticker} is not on the watchlist; "
                "add it first or pass compare_with: null"
            )
        entry: dict[str, Any] = {"compare_with": compare_with, "peer_group": item.get("peer_group")}
        if "type" in item:
            entry["type"] = item["type"]
        if "non_us" in item:
            entry["non_us"] = item["non_us"]
        tickers[ticker] = entry

        if item.get("broad_index_etf"):
            broad_index_etfs = config.setdefault("broad_index_etfs", [])
            if ticker not in broad_index_etfs:
                broad_index_etfs.append(ticker)

        must_resolve = config.get("must_resolve")
        if must_resolve and ticker in must_resolve:
            must_resolve.remove(ticker)

    for ticker in remove or []:
        tickers.pop(ticker, None)
        for list_field in ("must_resolve", "broad_index_etfs"):
            entries = config.get(list_field)
            if entries and ticker in entries:
                entries.remove(ticker)

    save_config(config, user_path(CONFIG_PATH))
    return config


@mcp.tool()
def resolve_ticker(symbol: str) -> dict[str, Any]:
    """Resolve a symbol to name, exchange, currency and type. If ambiguous, returns
    `candidates` (list) and `resolved: false`."""
    provider = get_provider()
    return _market_data(provider.resolve_ticker(symbol), provider.fetched_at("resolve"))


@mcp.tool()
def get_quotes(tickers: list[str]) -> dict[str, Any]:
    """Delayed quotes. Each item: ticker, price, change_pct (vs previous close),
    currency, exchange, market_state, fetched_at. Null fields mean unavailable."""
    provider = get_provider()
    quotes = provider.get_quotes(tickers)
    fetched_at = quotes[0].fetched_at if quotes else provider.fetched_at("quotes")
    return _market_data({"quotes": [q.model_dump(mode="json") for q in quotes]}, fetched_at)


@mcp.tool()
def screen_drops(tickers: list[str] | None = None) -> dict[str, Any]:
    """Fetch quotes for the watchlist (or `tickers`) and apply the drop thresholds.
    Returns flagged (biggest drop first), below_threshold, flat_or_up, no_data."""
    config = load_user_config(CONFIG_PATH)
    all_tickers: dict[str, Any] = config["tickers"]
    universe = tickers if tickers else list(all_tickers.keys())
    sub_tickers = {t: all_tickers[t] for t in universe if t in all_tickers}
    sub_config = {**config, "tickers": sub_tickers}

    needed = set(sub_tickers)
    for cfg in sub_tickers.values():
        compare_with = cfg.get("compare_with")
        if compare_with:
            needed.add(compare_with)

    provider = get_provider()
    quotes = provider.get_quotes(sorted(needed))
    result = rules.screen_drops(quotes, sub_config)
    fetched_at = quotes[0].fetched_at if quotes else provider.fetched_at("quotes")
    return _market_data(result.model_dump(mode="json"), fetched_at)


@mcp.tool()
def get_news(ticker: str, hours: int = 24) -> dict[str, Any]:
    """Headlines for one ticker in the last `hours`: headline, source, published_at, url."""
    provider = get_provider()
    items = provider.get_news(ticker, hours)
    news = [n.model_dump(mode="json") for n in items]
    return _market_data({"news": news}, provider.fetched_at("news"))


@mcp.tool()
def get_fundamentals(ticker: str) -> dict[str, Any]:
    """forward_pe, fcf_yield, debt_to_equity, operating_margin, roe, free_cash_flow.
    pe_5y_range is always null (not available)."""
    fundamentals = get_provider().get_fundamentals(ticker)
    return _market_data(fundamentals.model_dump(mode="json"), fundamentals.fetched_at)


@mcp.tool()
def compare_valuation(ticker: str, peers: list[str]) -> dict[str, Any]:
    """Run health, valuation and competence checks for `ticker` against `peers`.
    Returns peer medians, peers_reporting and passed=true/false/null per check."""
    provider = get_provider()
    target = provider.get_fundamentals(ticker)
    peer_fundamentals = [provider.get_fundamentals(p) for p in peers]
    result = rules.compare_valuation(target, peer_fundamentals)
    return _market_data(result.model_dump(mode="json"), target.fetched_at)


@mcp.tool()
def get_earnings_date(ticker: str) -> dict[str, Any]:
    """Next earnings date (YYYY-MM-DD or null if none reported) and weekdays_until."""
    earnings = get_provider().get_earnings_date(ticker)
    return _market_data(earnings.model_dump(mode="json"), earnings.fetched_at)


@mcp.tool()
def get_market_backdrop() -> dict[str, Any]:
    """SPY, QQQ and VOO moves with fetched_at. A move that could not be fetched is null."""
    return _mark_sample(get_provider().get_market_backdrop())


def _inline_refs(node: Any, defs: dict[str, Any]) -> Any:
    """Replace every $ref with its definition, so the schema can sit inside a tool parameter."""
    if isinstance(node, list):
        return [_inline_refs(item, defs) for item in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        return _inline_refs(defs[node["$ref"].rsplit("/", 1)[-1]], defs)
    return {k: _inline_refs(v, defs) for k, v in node.items() if k != "$defs"}


_SCAN_SCHEMA = ScanResult.model_json_schema()
# Published in the tool's input schema only; validation stays inside save_scan so that
# errors come back as a list the model can fix.
ScanPayload = Annotated[
    dict[str, Any], WithJsonSchema(_inline_refs(_SCAN_SCHEMA, _SCAN_SCHEMA.get("$defs", {})))
]


@mcp.tool()
def save_scan(result: ScanPayload) -> dict[str, Any]:
    """Validate a finished scan against the format in `result`'s schema and save it, alongside a
    human-readable rendering of the same data (latest.md, from skills/scan/SKILL.md's
    Output template). Returns {ok: true, path, markdown_path} or {ok: false, errors: [...]}
    to fix and resend."""
    try:
        scan = ScanResult.model_validate(result)
    except ValidationError as exc:
        errors = [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()]
        return {"ok": False, "errors": errors}

    scan_dir = _scan_dir()
    scan_dir.mkdir(parents=True, exist_ok=True)
    path = scan_dir / "latest.json"
    path.write_text(scan.model_dump_json(indent=2))
    markdown_path = scan_dir / "latest.md"
    markdown_path.write_text(render_scan_markdown(scan))
    return {"ok": True, "path": str(path), "markdown_path": str(markdown_path)}


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
