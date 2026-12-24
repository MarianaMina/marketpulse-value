"""Phase 3 spec: every tool in server.py, called through MCPServer's in-memory
`call_tool` (no transport needed). Always against the replay provider."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from mcp.server.mcpserver.exceptions import ToolError

from market_data import server

REPLAY_DAY = "2026-12-14"


@pytest.fixture(autouse=True)
def _replay_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MARKETPULSE_PROVIDER", "replay")
    monkeypatch.setenv("MARKETPULSE_REPLAY_DAY", REPLAY_DAY)


async def _call(name: str, **kwargs: Any) -> dict[str, Any]:
    result = await server.mcp.call_tool(name, kwargs)
    assert result.is_error is False
    assert result.structured_content is not None
    return result.structured_content


# ---------- get_watchlist / update_watchlist ----------


@pytest.mark.asyncio
async def test_get_watchlist_shape() -> None:
    watchlist = await _call("get_watchlist")
    assert watchlist["thresholds"] == {"broad_index_etf": -1.0, "default": -2.0}
    assert "SPY" in watchlist["broad_index_etfs"]
    assert "NVDA" in watchlist["tickers"]
    assert watchlist["tickers"]["NVDA"]["compare_with"] == "VGT"


@pytest.fixture
def tmp_watchlist(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    config = yaml.safe_load(server.CONFIG_PATH.read_text())
    tmp_path_file = tmp_path / "watchlist.yaml"
    tmp_path_file.write_text(yaml.safe_dump(config, sort_keys=False))
    monkeypatch.setattr(server, "CONFIG_PATH", tmp_path_file)
    return tmp_path_file


@pytest.mark.asyncio
async def test_update_watchlist_add_and_remove(tmp_watchlist: Path) -> None:
    updated = await _call(
        "update_watchlist",
        add=[{"ticker": "ASML", "compare_with": "VGT", "peer_group": "chips"}],
    )
    assert updated["tickers"]["ASML"] == {"compare_with": "VGT", "peer_group": "chips"}
    on_disk = yaml.safe_load(tmp_watchlist.read_text())
    assert on_disk["tickers"]["ASML"]["peer_group"] == "chips"

    updated = await _call("update_watchlist", remove=["ASML"])
    assert "ASML" not in updated["tickers"]


@pytest.mark.asyncio
async def test_update_watchlist_add_missing_field_raises(tmp_watchlist: Path) -> None:
    with pytest.raises(ToolError):
        await server.mcp.call_tool(
            "update_watchlist", {"add": [{"ticker": "ASML", "peer_group": "chips"}]}
        )


@pytest.mark.asyncio
async def test_update_watchlist_unknown_compare_with_raises(tmp_watchlist: Path) -> None:
    with pytest.raises(ToolError):
        await server.mcp.call_tool(
            "update_watchlist",
            {"add": [{"ticker": "ASML", "compare_with": "NOT_ON_LIST", "peer_group": "chips"}]},
        )


@pytest.mark.asyncio
async def test_update_watchlist_add_with_type_and_non_us(tmp_watchlist: Path) -> None:
    updated = await _call(
        "update_watchlist",
        add=[
            {
                "ticker": "SXR8",
                "compare_with": None,
                "peer_group": None,
                "type": "index_etf",
                "non_us": True,
            }
        ],
    )
    assert updated["tickers"]["SXR8"] == {
        "compare_with": None,
        "peer_group": None,
        "type": "index_etf",
        "non_us": True,
    }


@pytest.mark.asyncio
async def test_update_watchlist_add_referencing_sibling_add_is_ok(tmp_watchlist: Path) -> None:
    updated = await _call(
        "update_watchlist",
        add=[
            {"ticker": "NEWFUND", "compare_with": None, "peer_group": None},
            {"ticker": "NEWCO", "compare_with": "NEWFUND", "peer_group": "widgets"},
        ],
    )
    assert updated["tickers"]["NEWCO"]["compare_with"] == "NEWFUND"


@pytest.mark.asyncio
async def test_update_watchlist_add_broad_index_etf(tmp_watchlist: Path) -> None:
    updated = await _call(
        "update_watchlist",
        add=[
            {
                "ticker": "SXR8",
                "compare_with": None,
                "peer_group": None,
                "type": "index_etf",
                "non_us": True,
                "broad_index_etf": True,
            }
        ],
    )
    assert "SXR8" in updated["broad_index_etfs"]
    on_disk = yaml.safe_load(tmp_watchlist.read_text())
    assert "SXR8" in on_disk["broad_index_etfs"]


@pytest.mark.asyncio
async def test_update_watchlist_add_broad_index_etf_not_duplicated(tmp_watchlist: Path) -> None:
    config = yaml.safe_load(tmp_watchlist.read_text())
    assert config["broad_index_etfs"].count("SPY") == 1

    updated = await _call(
        "update_watchlist",
        add=[{"ticker": "SPY", "compare_with": None, "peer_group": None, "broad_index_etf": True}],
    )
    assert updated["broad_index_etfs"].count("SPY") == 1


@pytest.mark.asyncio
async def test_update_watchlist_add_clears_must_resolve_entry(tmp_watchlist: Path) -> None:
    """Re-adding (confirming) a ticker that's already in `must_resolve` is how a human or the
    `watchlist` skill resolves it: they called `resolve_ticker`, confirmed the listing, and are
    re-submitting it via `add` (possibly with unchanged fields, as for SNDK). That confirmation
    should clear the flag, the same way `remove` clears it for a ticker dropped entirely."""
    config = yaml.safe_load(tmp_watchlist.read_text())
    config.setdefault("must_resolve", []).append("SNDK")
    tmp_watchlist.write_text(yaml.safe_dump(config, sort_keys=False))
    assert config["tickers"]["SNDK"] == {"compare_with": "VGT", "peer_group": "chips"}

    updated = await _call(
        "update_watchlist",
        add=[{"ticker": "SNDK", "compare_with": "VGT", "peer_group": "chips"}],
    )

    assert "SNDK" not in updated["must_resolve"]
    assert updated["tickers"]["SNDK"] == {"compare_with": "VGT", "peer_group": "chips"}
    on_disk = yaml.safe_load(tmp_watchlist.read_text())
    assert "SNDK" not in on_disk["must_resolve"]


@pytest.mark.asyncio
async def test_update_watchlist_remove_drops_must_resolve_entry(tmp_watchlist: Path) -> None:
    config = yaml.safe_load(tmp_watchlist.read_text())
    config.setdefault("must_resolve", []).append("ASML")
    tmp_watchlist.write_text(yaml.safe_dump(config, sort_keys=False))

    await _call(
        "update_watchlist",
        add=[{"ticker": "ASML", "compare_with": "VGT", "peer_group": "chips"}],
    )
    updated = await _call("update_watchlist", remove=["ASML"])

    assert "ASML" not in updated["tickers"]
    assert "ASML" not in updated["must_resolve"]
    on_disk = yaml.safe_load(tmp_watchlist.read_text())
    assert "ASML" not in on_disk["must_resolve"]


@pytest.mark.asyncio
async def test_update_watchlist_remove_drops_broad_index_etfs_entry(tmp_watchlist: Path) -> None:
    config = yaml.safe_load(tmp_watchlist.read_text())
    config["broad_index_etfs"].append("ASML")
    tmp_watchlist.write_text(yaml.safe_dump(config, sort_keys=False))

    await _call(
        "update_watchlist",
        add=[{"ticker": "ASML", "compare_with": "VGT", "peer_group": "chips"}],
    )
    updated = await _call("update_watchlist", remove=["ASML"])

    assert "ASML" not in updated["broad_index_etfs"]
    on_disk = yaml.safe_load(tmp_watchlist.read_text())
    assert "ASML" not in on_disk["broad_index_etfs"]


@pytest.mark.asyncio
async def test_update_watchlist_remove_drops_orphaned_must_resolve_entry(
    tmp_watchlist: Path,
) -> None:
    """A `must_resolve`/`broad_index_etfs` entry can outlive its `tickers` key, e.g. after a
    ticker was renamed (VUAA -> VUAA.L) by an earlier add+remove pair, or dropped entirely.
    Removing it by name must clear it from every list, not just `tickers`."""
    config = yaml.safe_load(tmp_watchlist.read_text())
    config.setdefault("must_resolve", []).append("ORPHAN")
    config["broad_index_etfs"].append("ORPHAN")
    tmp_watchlist.write_text(yaml.safe_dump(config, sort_keys=False))

    updated = await _call("update_watchlist", remove=["ORPHAN"])

    assert "ORPHAN" not in updated["must_resolve"]
    assert "ORPHAN" not in updated["broad_index_etfs"]


# ---------- resolve_ticker ----------


@pytest.mark.asyncio
async def test_resolve_ticker_resolved() -> None:
    result = await _call("resolve_ticker", symbol="SNDK")
    assert result["resolved"] is True
    assert result["name"] == "Sandisk Corporation"


@pytest.mark.asyncio
async def test_resolve_ticker_unknown_degrades_not_raises() -> None:
    result = await _call("resolve_ticker", symbol="NOT_A_TICKER")
    assert result["resolved"] is False
    assert result["candidates"] == []


# ---------- get_quotes ----------


@pytest.mark.asyncio
async def test_get_quotes_shape() -> None:
    result = await _call("get_quotes", tickers=["MU", "NVDA"])
    by_ticker = {q["ticker"]: q for q in result["quotes"]}
    assert by_ticker["MU"]["change_pct"] == -4.2
    assert by_ticker["NVDA"]["price"] == 100.0
    assert by_ticker["NVDA"]["delayed"] is True


@pytest.mark.asyncio
async def test_get_quotes_missing_ticker_never_raises() -> None:
    result = await _call("get_quotes", tickers=["NOT_A_TICKER"])
    quote = result["quotes"][0]
    assert quote["ticker"] == "NOT_A_TICKER"
    assert quote["price"] is None
    assert quote["change_pct"] is None


# ---------- screen_drops ----------


@pytest.mark.asyncio
async def test_screen_drops_default_watchlist() -> None:
    result = await _call("screen_drops")
    flagged = [e["ticker"] for e in result["flagged"]]
    assert flagged == ["MU", "NVDA", "KO"]
    mu = result["flagged"][0]
    assert mu["compare_with"] == "VGT"
    assert mu["compare_change_pct"] == -1.9
    assert "WMT" in [e["ticker"] for e in result["flat_or_up"]]
    assert "VUAA.L" in [e["ticker"] for e in result["no_data"]]


@pytest.mark.asyncio
async def test_screen_drops_subset_tickers() -> None:
    result = await _call("screen_drops", tickers=["NVDA", "MU"])
    all_tickers = {
        e["ticker"]
        for bucket in ("flagged", "below_threshold", "flat_or_up", "no_data")
        for e in result[bucket]
    }
    assert all_tickers == {"NVDA", "MU"}
    flagged = [e["ticker"] for e in result["flagged"]]
    assert flagged == ["MU", "NVDA"]
    assert result["flagged"][1]["compare_change_pct"] == -1.9  # NVDA vs VGT, fetched too


@pytest.mark.asyncio
async def test_screen_drops_unknown_ticker_is_dropped_silently() -> None:
    result = await _call("screen_drops", tickers=["NVDA", "NOT_ON_WATCHLIST"])
    all_tickers = {
        e["ticker"]
        for bucket in ("flagged", "below_threshold", "flat_or_up", "no_data")
        for e in result[bucket]
    }
    assert all_tickers == {"NVDA"}


# ---------- get_news ----------


@pytest.mark.asyncio
async def test_get_news_shape() -> None:
    result = await _call("get_news", ticker="MU", hours=24)
    assert len(result["news"]) == 1
    assert "PC demand" in result["news"][0]["headline"]


@pytest.mark.asyncio
async def test_get_news_missing_ticker_never_raises() -> None:
    result = await _call("get_news", ticker="NOT_A_TICKER")
    assert result["news"] == []


# ---------- get_fundamentals ----------


@pytest.mark.asyncio
async def test_get_fundamentals_shape() -> None:
    result = await _call("get_fundamentals", ticker="MU")
    assert result["forward_pe"] == 12.0
    assert result["pe_5y_range"] is None


@pytest.mark.asyncio
async def test_get_fundamentals_missing_ticker_never_raises() -> None:
    result = await _call("get_fundamentals", ticker="NOT_A_TICKER")
    assert result["forward_pe"] is None


# ---------- compare_valuation ----------


@pytest.mark.asyncio
async def test_compare_valuation_shape() -> None:
    result = await _call("compare_valuation", ticker="MU", peers=["NVDA", "AVGO", "TSM"])
    assert result["peers_reporting"] == 3
    assert result["peer_median_forward_pe"] == 31.0
    assert result["health"]["passed"] is True
    assert result["valuation"]["passed"] is True
    assert result["competence"]["passed"] is True


# ---------- get_earnings_date ----------


@pytest.mark.asyncio
async def test_get_earnings_date_known() -> None:
    result = await _call("get_earnings_date", ticker="MU")
    assert result["date"] == "2026-12-17"
    assert result["weekdays_until"] == 3


@pytest.mark.asyncio
async def test_get_earnings_date_missing_ticker_never_raises() -> None:
    result = await _call("get_earnings_date", ticker="NOT_A_TICKER")
    assert result["date"] is None
    assert result["weekdays_until"] is None


# ---------- get_market_backdrop ----------


@pytest.mark.asyncio
async def test_get_market_backdrop_shape() -> None:
    result = await _call("get_market_backdrop")
    assert result["spy_change_pct"] == -0.7


# ---------- save_scan ----------


def _valid_scan() -> dict[str, Any]:
    return {
        "generated_at": "2026-12-14T15:05:00+00:00",
        "data_fetched_at": "2026-12-14T15:00:00+00:00",
        "backdrop": {"spy_change_pct": -0.7},
        "dropped": [
            {
                "ticker": "NVDA",
                "change_pct": -2.6,
                "compare_with": "VGT",
                "compare_change_pct": -1.9,
                "driver": "noise",
                "evidence": [
                    {
                        "headline": "Chip stocks slip as investors rotate into defensive sectors",
                        "source": "Example Wire",
                        "published_at": "2026-12-14T13:30:00+00:00",
                    }
                ],
                "checks": {"moat": True, "health": True, "valuation": True, "competence": True},
                "valuation_numbers": {"forward_pe": 34.0},
                "verdict": "BUY",
                "why": "Sector-wide pullback, not company news.",
                "what_would_flip_it": "A guidance cut would change this.",
                "counter_risk": "Could keep falling with the sector.",
                "confidence": "High",
            }
        ],
        "below_threshold_or_no_verdict": [],
        "flat_or_up": ["WMT"],
    }


@pytest.mark.asyncio
async def test_save_scan_valid_writes_latest_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("MARKETPULSE_SCAN_DIR", str(tmp_path))
    result = await _call("save_scan", result=_valid_scan())
    assert result["ok"] is True
    saved = json.loads(Path(result["path"]).read_text())
    assert saved["dropped"][0]["ticker"] == "NVDA"
    assert (tmp_path / "latest.json").exists()

    markdown = Path(result["markdown_path"]).read_text()
    assert (tmp_path / "latest.md").exists()
    assert "- NVDA -2.6% vs VGT -1.9% — BUY" in markdown


@pytest.mark.asyncio
async def test_save_scan_missing_field_returns_errors() -> None:
    bad = _valid_scan()
    del bad["generated_at"]
    result = await _call("save_scan", result=bad)
    assert result["ok"] is False
    assert any("generated_at" in e for e in result["errors"])


@pytest.mark.asyncio
async def test_save_scan_buy_without_counter_risk_returns_errors() -> None:
    bad = _valid_scan()
    bad["dropped"][0]["counter_risk"] = None
    result = await _call("save_scan", result=bad)
    assert result["ok"] is False
    assert any("counter_risk" in e for e in result["errors"])


@pytest.mark.asyncio
async def test_save_scan_verdict_inconsistent_with_driver_returns_errors() -> None:
    bad = _valid_scan()
    bad["dropped"][0]["driver"] = "deterioration"  # AVOID expected, not BUY
    result = await _call("save_scan", result=bad)
    assert result["ok"] is False
    assert any("not consistent" in e for e in result["errors"])


@pytest.mark.asyncio
async def test_save_scan_unsorted_dropped_returns_errors() -> None:
    bad = _valid_scan()
    bad["dropped"].append({**bad["dropped"][0], "ticker": "MU", "change_pct": -4.2})
    result = await _call("save_scan", result=bad)
    assert result["ok"] is False
    assert any("sorted" in e for e in result["errors"])


@pytest.mark.asyncio
async def test_save_scan_buy_without_evidence_returns_errors() -> None:
    bad = _valid_scan()
    bad["dropped"][0]["evidence"] = []
    result = await _call("save_scan", result=bad)
    assert result["ok"] is False
    assert any("evidence" in e for e in result["errors"])


@pytest.mark.asyncio
async def test_save_scan_buy_without_valuation_numbers_returns_errors() -> None:
    bad = _valid_scan()
    bad["dropped"][0]["valuation_numbers"] = None
    result = await _call("save_scan", result=bad)
    assert result["ok"] is False
    assert any("valuation_numbers" in e for e in result["errors"])


@pytest.mark.asyncio
async def test_save_scan_input_schema_describes_the_scan_format() -> None:
    """The model has only the tool definition to go on, so the format must be in it."""
    tool = next(t for t in await server.mcp.list_tools() if t.name == "save_scan")
    schema = tool.input_schema["properties"]["result"]
    assert "$ref" not in json.dumps(schema)  # a nested $ref would not resolve
    assert {"generated_at", "data_fetched_at", "dropped"} <= set(schema["required"])
    entry = schema["properties"]["dropped"]["items"]
    assert entry["properties"]["driver"]["enum"] == ["noise", "deterioration", "unclear"]
    assert "counter_risk" in entry["required"]
    assert "published_at" in entry["properties"]["evidence"]["items"]["properties"]
    assert "spy_change_pct" in schema["properties"]["backdrop"]["description"]
    below = schema["properties"]["below_threshold_or_no_verdict"]["description"]
    assert "reason" in below


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "tool,args",
    [("get_quotes", {"tickers": ["MU"]}), ("screen_drops", {}), ("get_market_backdrop", {})],
)
async def test_recorded_data_is_marked_as_sample(tool: str, args: dict[str, Any]) -> None:
    assert (await _call(tool, **args))["sample_data"] is True


@pytest.mark.asyncio
@pytest.mark.parametrize("checks", [{}, {"health": True}])
async def test_save_scan_buy_with_missing_checks_returns_errors(checks: dict[str, bool]) -> None:
    bad = _valid_scan()
    bad["dropped"][0]["checks"] = checks
    result = await _call("save_scan", result=bad)
    assert result["ok"] is False
    assert any("not consistent" in e for e in result["errors"])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "tool,args",
    [
        ("resolve_ticker", {"symbol": "SNDK"}),
        ("get_quotes", {"tickers": ["MU"]}),
        ("screen_drops", {}),
        ("get_news", {"ticker": "MU"}),
        ("get_news", {"ticker": "NOT_A_TICKER"}),
        ("get_fundamentals", {"ticker": "MU"}),
        ("compare_valuation", {"ticker": "MU", "peers": ["NVDA", "AVGO"]}),
        ("get_earnings_date", {"ticker": "MU"}),
        ("get_market_backdrop", {}),
    ],
)
async def test_market_data_responses_carry_the_envelope(tool: str, args: dict[str, Any]) -> None:
    result = await _call(tool, **args)
    assert result["fetched_at"].startswith("2026-12-14T15:00:00")
    assert result["delayed"] is True
    assert result["sample_data"] is True
