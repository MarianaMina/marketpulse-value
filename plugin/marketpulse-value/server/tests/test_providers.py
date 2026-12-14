"""Contract tests: the same assertions against ReplayProvider and YFinanceProvider.

Live-provider parametrizations are marked `live` and skipped by default
(pyproject.toml sets addopts = -m "not live"). Run them with `uv run pytest -m live`.
Replay-only tests check exact fixture values; the live provider's real-world
numbers can't be asserted exactly, only its shape.
"""

from __future__ import annotations

from datetime import datetime

import pytest

from market_data.models import EarningsDate, Fundamentals, NewsItem, Quote
from market_data.providers.replay import ReplayProvider
from market_data.providers.yfinance_provider import YFinanceProvider

REPLAY_DAY = "2026-12-14"
MISSING_TICKER = "ZZZZ_NOT_A_REAL_TICKER"


def _replay() -> ReplayProvider:
    return ReplayProvider(REPLAY_DAY)


def _live() -> YFinanceProvider:
    return YFinanceProvider()


@pytest.fixture(
    params=[
        pytest.param(("replay", "NVDA"), id="replay"),
        pytest.param(("live", "AAPL"), marks=pytest.mark.live, id="live"),
    ]
)
def provider_and_ticker(request: pytest.FixtureRequest) -> tuple[object, str]:
    kind, ticker = request.param
    provider = _replay() if kind == "replay" else _live()
    return provider, ticker


# ---------- contract: same shape from both providers ----------


def test_get_quotes_shape(provider_and_ticker):
    provider, ticker = provider_and_ticker
    quotes = provider.get_quotes([ticker])
    assert len(quotes) == 1
    quote = quotes[0]
    assert isinstance(quote, Quote)
    assert quote.ticker == ticker
    assert isinstance(quote.fetched_at, datetime)
    assert quote.delayed is True


def test_get_quotes_missing_ticker_never_raises(provider_and_ticker):
    provider, _ = provider_and_ticker
    quotes = provider.get_quotes([MISSING_TICKER])
    assert len(quotes) == 1
    assert quotes[0].ticker == MISSING_TICKER
    assert quotes[0].price is None
    assert quotes[0].change_pct is None


def test_get_news_shape(provider_and_ticker):
    provider, ticker = provider_and_ticker
    news = provider.get_news(ticker, hours=24 * 365 * 5)
    assert isinstance(news, list)
    for item in news:
        assert isinstance(item, NewsItem)


def test_get_news_missing_ticker_never_raises(provider_and_ticker):
    provider, _ = provider_and_ticker
    assert provider.get_news(MISSING_TICKER) == []


def test_get_fundamentals_shape(provider_and_ticker):
    provider, ticker = provider_and_ticker
    fundamentals = provider.get_fundamentals(ticker)
    assert isinstance(fundamentals, Fundamentals)
    assert fundamentals.ticker == ticker
    assert isinstance(fundamentals.fetched_at, datetime)
    assert fundamentals.pe_5y_range is None


def test_get_fundamentals_missing_ticker_never_raises(provider_and_ticker):
    provider, _ = provider_and_ticker
    fundamentals = provider.get_fundamentals(MISSING_TICKER)
    assert fundamentals.forward_pe is None
    assert fundamentals.free_cash_flow is None


def test_get_earnings_date_shape(provider_and_ticker):
    provider, ticker = provider_and_ticker
    earnings = provider.get_earnings_date(ticker)
    assert isinstance(earnings, EarningsDate)
    assert earnings.ticker == ticker


def test_get_market_backdrop_shape(provider_and_ticker):
    provider, _ = provider_and_ticker
    backdrop = provider.get_market_backdrop()
    assert isinstance(backdrop, dict)
    assert "fetched_at" in backdrop
    assert "spy_change_pct" in backdrop


def test_resolve_ticker_shape(provider_and_ticker):
    provider, ticker = provider_and_ticker
    result = provider.resolve_ticker(ticker)
    assert isinstance(result, dict)
    assert "resolved" in result
    assert "symbol" in result


# ---------- replay-only: exact fixture values ----------


def test_replay_missing_day_raises():
    with pytest.raises(FileNotFoundError):
        ReplayProvider("1999-01-01")


def test_replay_quote_values():
    quote = _replay().get_quotes(["NVDA"])[0]
    assert quote.change_pct == -2.6
    assert quote.price == 100.0
    assert quote.fetched_at.isoformat() == "2026-12-14T15:00:00+00:00"


def test_replay_news_filters_by_hours():
    provider = _replay()
    # MU's headline is published at 12:10 UTC; the fixture's fetched_at is 15:00 UTC.
    assert len(provider.get_news("MU", hours=3)) == 1
    assert len(provider.get_news("MU", hours=1)) == 0


def test_replay_news_unlisted_ticker_is_empty():
    assert _replay().get_news("SPY") == []


def test_replay_fundamentals_values():
    fundamentals = _replay().get_fundamentals("NVDA")
    assert fundamentals.forward_pe == 34.0
    assert fundamentals.free_cash_flow == 30000000000


def test_replay_earnings_date_values():
    earnings = _replay().get_earnings_date("MU")
    assert earnings.date == "2026-12-17"
    assert earnings.weekdays_until == 3
    assert _replay().get_earnings_date("KO").date is None


def test_replay_backdrop_values():
    backdrop = _replay().get_market_backdrop()
    assert backdrop["spy_change_pct"] == -0.7
    assert backdrop["fear_greed"]["value"] == 31


def test_replay_backdrop_strips_internal_note():
    # Fixtures carry a human-only "_note"; it must never reach a tool's output.
    backdrop = _replay().get_market_backdrop()
    assert "_note" not in backdrop


def test_replay_resolve_known_and_unknown():
    known = _replay().resolve_ticker("SNDK")
    assert known["resolved"] is True
    assert known["symbol"] == "SNDK"

    ambiguous = _replay().resolve_ticker("SKHY")
    assert ambiguous["resolved"] is False
    assert len(ambiguous["candidates"]) == 1

    unknown = _replay().resolve_ticker("NOT_IN_FIXTURE")
    assert unknown["resolved"] is False


# ---------- replay-only: graceful degradation when a file is entirely absent ----------


def _minimal_replay() -> ReplayProvider:
    return ReplayProvider("2026-12-15")  # only quotes.json exists in this fixture dir


def test_replay_missing_file_falls_back_to_quotes_fetched_at():
    provider = _minimal_replay()
    earnings = provider.get_earnings_date("NVDA")
    assert earnings.date is None
    assert earnings.fetched_at.isoformat() == "2026-12-15T15:00:00+00:00"


def test_replay_missing_fundamentals_file_is_all_nulls():
    fundamentals = _minimal_replay().get_fundamentals("NVDA")
    assert fundamentals.forward_pe is None
    assert fundamentals.free_cash_flow is None


def test_replay_missing_backdrop_file_degrades_gracefully():
    backdrop = _minimal_replay().get_market_backdrop()
    assert backdrop["spy_change_pct"] is None
    assert "error" in backdrop


def test_replay_missing_resolve_file_degrades_gracefully():
    result = _minimal_replay().resolve_ticker("NVDA")
    assert result["resolved"] is False
