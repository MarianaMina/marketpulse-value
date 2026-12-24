"""What a fresh install gets: sample data, a starter watchlist, edits kept outside the package."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from market_data import server
from market_data.providers import get_provider
from market_data.watchlist_config import CONFIG_PATH

ADD_ASML = [{"ticker": "ASML", "compare_with": None, "peer_group": None}]


@pytest.fixture
def starter(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A throwaway copy of the shipped list, standing in for the packaged file."""
    path = tmp_path / "package" / "watchlist.yaml"
    path.parent.mkdir()
    path.write_text(CONFIG_PATH.read_text())
    monkeypatch.setattr(server, "CONFIG_PATH", path)
    return path


def test_default_provider_is_recorded_sample_data(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MARKETPULSE_PROVIDER", raising=False)
    assert type(get_provider()).__name__ == "ReplayProvider"


def test_edits_go_to_data_dir_and_leave_the_package_alone(
    starter: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MARKETPULSE_DATA_DIR", str(tmp_path / "data"))
    before = starter.read_text()
    assert server.get_watchlist() == yaml.safe_load(before)

    server.update_watchlist(add=ADD_ASML)

    assert starter.read_text() == before
    saved = tmp_path / "data" / "config" / "watchlist.yaml"
    assert "ASML" in yaml.safe_load(saved.read_text())["tickers"]
    assert "ASML" in server.get_watchlist()["tickers"]


def test_explicit_watchlist_file_wins(
    starter: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mine = tmp_path / "mine.yaml"
    mine.write_text(yaml.safe_dump({"thresholds": {}, "tickers": {"ZZZ": {}}}))
    monkeypatch.setenv("MARKETPULSE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MARKETPULSE_WATCHLIST", str(mine))
    assert list(server.get_watchlist()["tickers"]) == ["ZZZ"]


def test_unexpanded_placeholder_is_ignored(
    starter: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MARKETPULSE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MARKETPULSE_WATCHLIST", "${MARKETPULSE_WATCHLIST:-}")
    server.update_watchlist(add=ADD_ASML)
    assert (tmp_path / "data" / "config" / "watchlist.yaml").exists()


def test_starter_watchlist_is_consistent() -> None:
    config = yaml.safe_load(CONFIG_PATH.read_text())
    tickers = config["tickers"]
    assert len(tickers) <= 14
    assert not config["must_resolve"]
    assert set(config["broad_index_etfs"]) <= set(tickers)
    groups: dict[str, int] = {}
    for entry in tickers.values():
        assert entry["compare_with"] is None or entry["compare_with"] in tickers
        if entry["peer_group"]:
            groups[entry["peer_group"]] = groups.get(entry["peer_group"], 0) + 1
    assert all(n >= 3 for n in groups.values()), "each stock needs at least 2 peers"


def test_starter_watchlist_makes_a_full_demo_on_sample_data(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MARKETPULSE_PROVIDER", "replay")
    monkeypatch.setenv("MARKETPULSE_REPLAY_DAY", "2026-12-14")
    monkeypatch.setattr(server, "CONFIG_PATH", CONFIG_PATH)
    result = server.screen_drops()
    assert [t["ticker"] for t in result["flagged"]] == ["MU", "NVDA", "KO"]
    assert result["no_data"] == []
