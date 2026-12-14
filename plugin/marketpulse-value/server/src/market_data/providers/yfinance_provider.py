"""Live provider using yfinance (delayed, unofficial; fine for a demo, not production).

Notes:
- change_pct is computed here from fast_info (lastPrice vs previousClose), not trusted
  from any pre-computed field.
- yfinance reports debtToEquity as a percentage (e.g. 84.3 meaning a ratio of 0.843);
  it is divided by 100 here so rules.py always sees a plain ratio.
- FCF yield = free cash flow / market cap, computed here (code, not the model).
- Fear & Greed and the macro calendar have no automated-access-friendly free source
  wired up yet; get_market_backdrop reports those two fields as null with an error
  note rather than guessing or scraping.
- Every method catches its own errors and returns nulls for a single ticker; nothing
  here raises except for a problem with the whole source (e.g. the library itself
  failing to import, which would happen at process start, not per call).
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any, Literal

import yfinance as yf  # type: ignore[import-untyped]

from ..models import EarningsDate, Fundamentals, NewsItem, Quote
from ..rules import weekdays_between

MarketState = Literal["open", "closed", "pre", "post"]
_MARKET_STATE_MAP: dict[str, MarketState] = {
    "PRE": "pre",
    "REGULAR": "open",
    "POST": "post",
    "POSTPOST": "post",
    "CLOSED": "closed",
}


class YFinanceProvider:
    def __init__(self) -> None:
        pass

    def resolve_ticker(self, symbol: str) -> dict[str, Any]:
        try:
            results = yf.Search(symbol, max_results=8).quotes
        except Exception as exc:
            return {"resolved": False, "symbol": symbol, "candidates": [], "error": str(exc)}

        exact = [r for r in results if str(r.get("symbol", "")).upper() == symbol.upper()]
        if len(exact) == 1:
            match = exact[0]
            currency = None
            try:
                currency = yf.Ticker(match["symbol"]).fast_info.get("currency")
            except Exception:
                pass
            return {
                "resolved": True,
                "symbol": match.get("symbol"),
                "name": match.get("longname") or match.get("shortname"),
                "exchange": match.get("exchange"),
                "currency": currency,
                "type": match.get("quoteType"),
            }

        candidates = [
            {
                "symbol": r.get("symbol"),
                "name": r.get("longname") or r.get("shortname"),
                "exchange": r.get("exchange"),
                "type": r.get("quoteType"),
            }
            for r in results
        ]
        return {"resolved": False, "symbol": symbol, "candidates": candidates}

    def get_quotes(self, tickers: list[str]) -> list[Quote]:
        now = datetime.now(UTC)
        quotes: list[Quote] = []
        for ticker in tickers:
            try:
                t = yf.Ticker(ticker)
                fi = t.fast_info
                last = fi.get("lastPrice")
                previous = fi.get("previousClose")
                change_pct = (
                    (last - previous) / previous * 100 if last is not None and previous else None
                )
                market_state = None
                try:
                    market_state = _MARKET_STATE_MAP.get(t.info.get("marketState", ""))
                except Exception:
                    pass
                quotes.append(
                    Quote(
                        ticker=ticker,
                        price=last,
                        change_pct=change_pct,
                        currency=fi.get("currency"),
                        exchange=fi.get("exchange"),
                        market_state=market_state,
                        fetched_at=now,
                    )
                )
            except Exception:
                quotes.append(
                    Quote(
                        ticker=ticker,
                        price=None,
                        change_pct=None,
                        currency=None,
                        exchange=None,
                        market_state=None,
                        fetched_at=now,
                    )
                )
        return quotes

    def get_news(self, ticker: str, hours: int = 24) -> list[NewsItem]:
        now = datetime.now(UTC)
        try:
            raw_items = yf.Ticker(ticker).get_news(count=20)
        except Exception:
            return []

        items: list[NewsItem] = []
        for entry in raw_items or []:
            content = entry.get("content") or {}
            pub_raw = content.get("pubDate")
            if not pub_raw:
                continue
            published_at = datetime.fromisoformat(pub_raw)
            if (now - published_at).total_seconds() > hours * 3600:
                continue
            provider = content.get("provider") or {}
            canonical_url = content.get("canonicalUrl") or {}
            items.append(
                NewsItem(
                    headline=content.get("title", ""),
                    source=provider.get("displayName", "unknown"),
                    published_at=published_at,
                    url=canonical_url.get("url"),
                )
            )
        return items

    def get_fundamentals(self, ticker: str) -> Fundamentals:
        now = datetime.now(UTC)
        try:
            info = yf.Ticker(ticker).info
        except Exception:
            info = {}

        debt_to_equity_raw = info.get("debtToEquity")
        debt_to_equity = debt_to_equity_raw / 100 if debt_to_equity_raw is not None else None
        free_cash_flow = info.get("freeCashflow")
        market_cap = info.get("marketCap")
        fcf_yield = (
            free_cash_flow / market_cap if free_cash_flow is not None and market_cap else None
        )

        return Fundamentals(
            ticker=ticker,
            forward_pe=info.get("forwardPE"),
            fcf_yield=fcf_yield,
            debt_to_equity=debt_to_equity,
            operating_margin=info.get("operatingMargins"),
            roe=info.get("returnOnEquity"),
            free_cash_flow=free_cash_flow,
            fetched_at=now,
        )

    def get_earnings_date(self, ticker: str) -> EarningsDate:
        now = datetime.now(UTC)
        earnings_dates: list[date] | None = None
        try:
            calendar = yf.Ticker(ticker).get_calendar()
            earnings_dates = calendar.get("Earnings Date") if calendar else None
        except Exception:
            earnings_dates = None

        if not earnings_dates:
            return EarningsDate(ticker=ticker, date=None, weekdays_until=None, fetched_at=now)

        next_date = earnings_dates[0]
        return EarningsDate(
            ticker=ticker,
            date=next_date.isoformat(),
            weekdays_until=weekdays_between(now.date(), next_date),
            fetched_at=now,
        )

    def get_market_backdrop(self) -> dict[str, Any]:
        now = datetime.now(UTC)
        spy, qqq, voo = self.get_quotes(["SPY", "QQQ", "VOO"])
        return {
            "fetched_at": now.isoformat(),
            "delayed": True,
            "spy_change_pct": spy.change_pct,
            "qqq_change_pct": qqq.change_pct,
            "voo_change_pct": voo.change_pct,
            "fear_greed": None,
            "macro_events": [],
            "error": "fear_greed/macro_events: no automated-access-friendly source wired up",
        }
