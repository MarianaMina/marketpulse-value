"""Spec for rules.py. Do not weaken these to make them pass; add more instead."""

from datetime import UTC, date, datetime
from pathlib import Path

import pytest
import yaml

from market_data import rules
from market_data.models import Fundamentals, Quote

T = datetime(2026, 12, 14, 15, 0, tzinfo=UTC)
CONFIG = yaml.safe_load((Path(__file__).parent / "fixtures/watchlist.yaml").read_text())


def q(ticker: str, pct: float | None) -> Quote:
    return Quote(
        ticker=ticker,
        price=100.0,
        change_pct=pct,
        currency="USD",
        exchange="NMS",
        market_state="open",
        fetched_at=T,
    )


def f(ticker: str, pe=20.0, fcfy=0.04, de=0.5, om=0.2, fcf=1e9) -> Fundamentals:
    return Fundamentals(
        ticker=ticker,
        forward_pe=pe,
        fcf_yield=fcfy,
        debt_to_equity=de,
        operating_margin=om,
        roe=0.2,
        free_cash_flow=fcf,
        fetched_at=T,
    )


# ---------- thresholds & screening ----------


def test_thresholds():
    assert rules.threshold_for("SPY", CONFIG) == -1.0
    assert rules.threshold_for("NVDA", CONFIG) == -2.0
    assert rules.threshold_for("QDVE", CONFIG) == -2.0  # sector ETF, not broad index


def test_screen_buckets_and_boundary():
    quotes = [
        q("NVDA", -2.0),
        q("MSFT", -1.99),
        q("KO", 0.0),
        q("SPY", -1.0),
        q("VGT", -0.8),
        q("XLP", -0.3),
        q("META", None),
    ]
    r = rules.screen_drops(quotes, CONFIG)
    flagged = [x.ticker for x in r.flagged]
    assert "NVDA" in flagged and "SPY" in flagged  # "at or below"
    assert [x.ticker for x in r.below_threshold].count("MSFT") == 1
    assert "KO" in [x.ticker for x in r.flat_or_up]
    assert "META" in [x.ticker for x in r.no_data]


def test_flagged_sorted_biggest_drop_first():
    r = rules.screen_drops([q("NVDA", -2.5), q("MU", -6.1), q("AVGO", -3.0)], CONFIG)
    assert [x.ticker for x in r.flagged] == ["MU", "AVGO", "NVDA"]


def test_comparison_fund_attached():
    r = rules.screen_drops([q("NVDA", -3.0), q("VGT", -1.2)], CONFIG)
    nvda = next(x for x in r.flagged if x.ticker == "NVDA")
    assert nvda.compare_with == "VGT" and nvda.compare_change_pct == -1.2


def test_non_us_has_no_comparison():
    r = rules.screen_drops([q("VUAA.L", -1.5)], CONFIG)
    assert r.flagged[0].compare_with is None and r.flagged[0].non_us is True


def test_missing_ticker_goes_to_no_data():
    r = rules.screen_drops([q("NVDA", -3.0)], CONFIG)
    assert "KO" in [x.ticker for x in r.no_data]


# ---------- valuation ----------


def test_median_ignores_none():
    assert rules.median([1.0, None, 3.0]) == 2.0
    assert rules.median([None]) is None


def test_valuation_passes_when_cheaper_than_peers():
    c = rules.compare_valuation(f("NVDA", pe=25), [f("AVGO", pe=30), f("TSM", pe=28)])
    assert c.valuation.passed is True
    assert c.peer_median_forward_pe == 29.0


def test_valuation_fails_when_richer_and_lower_fcf_yield():
    c = rules.compare_valuation(f("NVDA", pe=40, fcfy=0.01), [f("AVGO", pe=30), f("TSM", pe=28)])
    assert c.valuation.passed is False


def test_valuation_needs_two_peers():
    c = rules.compare_valuation(f("NVDA", pe=10), [f("AVGO", pe=30)])
    assert c.valuation.passed is False
    assert "peer" in c.valuation.reason.lower()


def test_valuation_insufficient_when_both_metrics_null():
    c = rules.compare_valuation(f("NVDA", pe=None, fcfy=None), [f("A"), f("B")])
    assert c.valuation.passed is None


def test_negative_pe_peers_excluded_from_median():
    c = rules.compare_valuation(f("X", pe=20), [f("A", pe=-5), f("B", pe=25), f("C", pe=30)])
    assert c.peer_median_forward_pe == 27.5


def test_health_and_competence():
    ok = rules.compare_valuation(f("X"), [f("A"), f("B")])
    assert ok.health.passed is True and ok.competence.passed is True
    bad = rules.compare_valuation(f("X", fcf=-1.0), [f("A"), f("B")])
    assert bad.health.passed is False and bad.competence.passed is False
    unknown = rules.compare_valuation(f("X", de=None), [f("A"), f("B")])
    assert unknown.health.passed is None


def test_competence_insufficient_when_no_fundamentals():
    # e.g. an ETF with no reported operating margin / free cash flow
    etf = rules.compare_valuation(f("X", om=None, fcf=None), [f("A"), f("B")])
    assert etf.competence.passed is None
    assert etf.health.passed is None


# ---------- earnings, confidence, verdict ----------


def test_weekdays_between():
    assert rules.weekdays_between(date(2026, 12, 14), date(2026, 12, 18)) == 4  # Mon->Fri
    assert rules.weekdays_between(date(2026, 12, 18), date(2026, 12, 21)) == 1  # Fri->Mon
    assert rules.weekdays_between(date(2026, 12, 14), date(2026, 12, 14)) == 0


@pytest.mark.parametrize(
    "days,failed,blocked",
    [
        (5, False, True),
        (6, False, False),
        (0, False, True),
        (None, False, False),
        (None, True, True),
    ],
)
def test_earnings_blocks_buy(days, failed, blocked):
    assert rules.earnings_blocks_buy(days, failed) is blocked


def test_confidence():
    assert [rules.data_confidence(n) for n in (0, 1, 2, 5)] == ["High", "Medium", "Low", "Low"]


ALL_PASS = {"moat": True, "health": True, "valuation": True, "competence": True}


@pytest.mark.parametrize(
    "driver,checks,blocked,expected",
    [
        ("noise", ALL_PASS, False, "BUY"),
        ("noise", ALL_PASS, True, "HOLD"),
        ("noise", {**ALL_PASS, "valuation": False}, False, "HOLD"),
        ("noise", {**ALL_PASS, "health": None}, False, "HOLD"),
        ("deterioration", ALL_PASS, False, "AVOID"),
        ("unclear", None, False, "HOLD"),
    ],
)
def test_expected_verdict(driver, checks, blocked, expected):
    assert rules.expected_verdict(driver, checks, blocked) == expected


def test_no_quote_means_no_verdict():
    assert rules.expected_verdict("noise", ALL_PASS, False, has_quote=False) == "NO_VERDICT"


def test_noise_with_no_checks_holds():
    # e.g. an ETF with no fundamentals to check against
    assert rules.expected_verdict("noise", None, False) == "HOLD"


@pytest.mark.parametrize("pe", [-5.0, 0.0])
def test_non_positive_target_pe_is_never_cheap(pe):
    peers = [f("AVGO", pe=30, fcfy=0.05), f("TSM", pe=28, fcfy=0.06)]
    c = rules.compare_valuation(f("X", pe=pe, fcfy=0.001), peers)
    assert c.valuation.passed is False


def test_non_positive_target_pe_without_fcf_yield_is_insufficient():
    c = rules.compare_valuation(f("X", pe=-5.0, fcfy=None), [f("AVGO"), f("TSM")])
    assert c.valuation.passed is None


@pytest.mark.parametrize("missing", ["moat", "health", "valuation", "competence"])
def test_missing_check_never_gives_buy(missing):
    checks = {k: v for k, v in ALL_PASS.items() if k != missing}
    assert rules.expected_verdict("noise", checks, False) == "HOLD"


def test_empty_checks_never_give_buy():
    assert rules.expected_verdict("noise", {}, False) == "HOLD"
