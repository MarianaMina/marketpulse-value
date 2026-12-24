"""Serves a recorded market day from tests/fixtures/replay/<day>/.

Files: quotes.json, news.json, fundamentals.json, earnings.json, backdrop.json,
resolve.json. Any file may be absent; a missing file (or a ticker missing from
one) degrades to nulls, it never raises. Only a missing day directory raises.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from ..models import EarningsDate, Fundamentals, NewsItem, Quote

FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "replay"


class ReplayProvider:
    def __init__(self, day: str) -> None:
        self.dir = FIXTURES / day
        if not self.dir.is_dir():
            raise FileNotFoundError(f"No replay fixture for {day} at {self.dir}")

    def _load(self, name: str) -> dict[str, Any] | None:
        path = self.dir / f"{name}.json"
        if not path.is_file():
            return None
        data: dict[str, Any] = json.loads(path.read_text())
        return data

    def _fetched_at(self, data: dict[str, Any] | None) -> datetime:
        if data and data.get("fetched_at"):
            return datetime.fromisoformat(data["fetched_at"])
        quotes = self._load("quotes")
        if quotes and quotes.get("fetched_at"):
            return datetime.fromisoformat(quotes["fetched_at"])
        return datetime.now(UTC)

    def fetched_at(self, kind: str) -> datetime:
        return self._fetched_at(self._load(kind))

    def resolve_ticker(self, symbol: str) -> dict[str, Any]:
        data = self._load("resolve")
        entry = (data or {}).get("resolved", {}).get(symbol)
        if entry is not None:
            return dict(entry)
        return {
            "resolved": False,
            "symbol": symbol,
            "candidates": [],
            "error": "not in replay fixture",
        }

    def get_quotes(self, tickers: list[str]) -> list[Quote]:
        data = self._load("quotes")
        fetched_at = self._fetched_at(data)
        by_ticker = {q["ticker"]: q for q in (data or {}).get("quotes", [])}
        quotes: list[Quote] = []
        for ticker in tickers:
            raw = by_ticker.get(ticker)
            if raw is None:
                quotes.append(
                    Quote(
                        ticker=ticker,
                        price=None,
                        change_pct=None,
                        currency=None,
                        exchange=None,
                        market_state=None,
                        fetched_at=fetched_at,
                    )
                )
            else:
                quotes.append(Quote(fetched_at=fetched_at, **raw))
        return quotes

    def get_news(self, ticker: str, hours: int = 24) -> list[NewsItem]:
        data = self._load("news")
        fetched_at = self._fetched_at(data)
        cutoff = fetched_at - timedelta(hours=hours)
        raw_items = (data or {}).get(ticker, [])
        items: list[NewsItem] = []
        for item in raw_items:
            published_at = datetime.fromisoformat(item["published_at"])
            if published_at < cutoff:
                continue
            items.append(
                NewsItem(
                    headline=item["headline"],
                    source=item["source"],
                    published_at=published_at,
                    url=item.get("url"),
                )
            )
        return items

    def get_fundamentals(self, ticker: str) -> Fundamentals:
        data = self._load("fundamentals")
        fetched_at = self._fetched_at(data)
        raw = (data or {}).get("tickers", {}).get(ticker)
        if raw is None:
            return Fundamentals(
                ticker=ticker,
                forward_pe=None,
                fcf_yield=None,
                debt_to_equity=None,
                operating_margin=None,
                roe=None,
                free_cash_flow=None,
                fetched_at=fetched_at,
            )
        return Fundamentals(ticker=ticker, fetched_at=fetched_at, **raw)

    def get_earnings_date(self, ticker: str) -> EarningsDate:
        data = self._load("earnings")
        fetched_at = self._fetched_at(data)
        raw = (data or {}).get("tickers", {}).get(ticker)
        if raw is None:
            return EarningsDate(
                ticker=ticker, date=None, weekdays_until=None, fetched_at=fetched_at
            )
        return EarningsDate(ticker=ticker, fetched_at=fetched_at, **raw)

    def get_market_backdrop(self) -> dict[str, Any]:
        data = self._load("backdrop")
        if data is None:
            return {
                "fetched_at": self._fetched_at(None).isoformat(),
                "delayed": True,
                "error": "not in replay fixture",
                "spy_change_pct": None,
                "qqq_change_pct": None,
                "voo_change_pct": None,
            }
        return {k: v for k, v in data.items() if not k.startswith("_")}
