"""Point every test at its own watchlist, not the starter list the plugin ships."""

from pathlib import Path

import pytest

from market_data import server

TEST_WATCHLIST = Path(__file__).parent / "fixtures" / "watchlist.yaml"


@pytest.fixture(autouse=True)
def _test_watchlist(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(server, "CONFIG_PATH", TEST_WATCHLIST)
    monkeypatch.delenv("MARKETPULSE_WATCHLIST", raising=False)
    monkeypatch.delenv("MARKETPULSE_DATA_DIR", raising=False)
