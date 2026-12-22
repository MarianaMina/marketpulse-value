import os

from .base import MarketDataProvider


def get_provider() -> MarketDataProvider:
    kind = os.environ.get("MARKETPULSE_PROVIDER", "yfinance")
    if kind == "replay":
        from .replay import ReplayProvider

        return ReplayProvider(day=os.environ.get("MARKETPULSE_REPLAY_DAY", "2026-12-14"))
    if kind == "yfinance":
        from .yfinance_provider import YFinanceProvider

        return YFinanceProvider()
    raise ValueError(f"Unknown MARKETPULSE_PROVIDER: {kind}")
