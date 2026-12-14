"""Serves a recorded market day from tests/fixtures/replay/<day>/.

Files: quotes.json, news.json, fundamentals.json, earnings.json, backdrop.json,
resolve.json. Phase 2: implement each method by loading the matching file.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "replay"


class ReplayProvider:
    def __init__(self, day: str) -> None:
        self.dir = FIXTURES / day
        if not self.dir.is_dir():
            raise FileNotFoundError(f"No replay fixture for {day} at {self.dir}")

    def _load(self, name: str) -> Any:
        raise NotImplementedError  # TODO(phase 2)

    def resolve_ticker(self, symbol: str):  # type: ignore[no-untyped-def]
        raise NotImplementedError

    def get_quotes(self, tickers):  # type: ignore[no-untyped-def]
        raise NotImplementedError

    def get_news(self, ticker, hours=24):  # type: ignore[no-untyped-def]
        raise NotImplementedError

    def get_fundamentals(self, ticker):  # type: ignore[no-untyped-def]
        raise NotImplementedError

    def get_earnings_date(self, ticker):  # type: ignore[no-untyped-def]
        raise NotImplementedError

    def get_market_backdrop(self):  # type: ignore[no-untyped-def]
        raise NotImplementedError
