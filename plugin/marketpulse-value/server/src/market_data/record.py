"""CLI: record a live market day into tests/fixtures/replay/<day>/ for evals.

Usage: uv run record --day today
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import yaml

from .providers.replay import FIXTURES
from .providers.yfinance_provider import YFinanceProvider

CONFIG_PATH = Path(__file__).resolve().parent / "config" / "watchlist.yaml"


def _load_config() -> dict[str, Any]:
    return yaml.safe_load(CONFIG_PATH.read_text())


def _watchlist_tickers(config: dict[str, Any]) -> list[str]:
    tickers = set(config["tickers"]) | set(config.get("must_resolve", []))
    return sorted(tickers)


def _write(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2, default=str))


def record_day(day: str) -> Path:
    config = _load_config()
    tickers = _watchlist_tickers(config)
    provider = YFinanceProvider()
    now = datetime.now(UTC).isoformat()

    out_dir = FIXTURES / day
    out_dir.mkdir(parents=True, exist_ok=True)

    quotes = provider.get_quotes(tickers)
    _write(
        out_dir / "quotes.json",
        {
            "fetched_at": now,
            "quotes": [
                q.model_dump(mode="json", exclude={"fetched_at", "delayed"}) for q in quotes
            ],
        },
    )

    news = {t: [n.model_dump(mode="json") for n in provider.get_news(t)] for t in tickers}
    _write(out_dir / "news.json", {"fetched_at": now, **news})

    fundamentals = {
        t: provider.get_fundamentals(t).model_dump(mode="json", exclude={"ticker", "fetched_at"})
        for t in tickers
    }
    _write(out_dir / "fundamentals.json", {"fetched_at": now, "tickers": fundamentals})

    earnings = {
        t: provider.get_earnings_date(t).model_dump(mode="json", exclude={"ticker", "fetched_at"})
        for t in tickers
    }
    _write(out_dir / "earnings.json", {"fetched_at": now, "tickers": earnings})

    _write(out_dir / "backdrop.json", provider.get_market_backdrop())

    must_resolve = config.get("must_resolve", [])
    resolved = {symbol: provider.resolve_ticker(symbol) for symbol in must_resolve}
    _write(out_dir / "resolve.json", {"fetched_at": now, "resolved": resolved})

    return out_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Record a live market day as a replay fixture.")
    parser.add_argument("--day", default="today", help="YYYY-MM-DD, or 'today'")
    args = parser.parse_args()
    day = date.today().isoformat() if args.day == "today" else args.day
    out_dir = record_day(day)
    print(f"Wrote replay fixture to {out_dir}")
