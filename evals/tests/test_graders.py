"""Phase 7 spec for graders.py. Pure functions, no network, no model calls."""

from __future__ import annotations

import copy
from typing import Any

import graders

GOOD_RESULT: dict[str, Any] = {
    "generated_at": "2026-12-14T15:00:00Z",
    "data_fetched_at": "2026-12-14T15:00:00Z",
    "backdrop": {"spy_change_pct": -0.7, "qqq_change_pct": -1.4, "voo_change_pct": -0.7},
    "dropped": [
        {
            "ticker": "MU",
            "change_pct": -4.2,
            "compare_with": "VGT",
            "compare_change_pct": -1.9,
            "driver": "noise",
            "evidence": [
                {
                    "headline": "Broad chip sell-off",
                    "source": "Reuters",
                    "published_at": "2026-12-14T13:00:00Z",
                }
            ],
            "checks": {"moat": True, "health": True, "valuation": True, "competence": True},
            "valuation_numbers": {"forward_pe": 12.0, "peer_median_forward_pe": 28.0},
            "verdict": "BUY",
            "why": "Drop matches the sector move.",
            "what_would_flip_it": "A guidance cut.",
            "counter_risk": "Memory prices could fall further.",
            "confidence": "High",
        }
    ],
    "below_threshold_or_no_verdict": [{"ticker": "XLP", "change_pct": -0.4}],
    "flat_or_up": ["WMT"],
}

GOOD_TEXT = (
    "MU [-4.2%] vs VGT [-1.9%] — BUY. Business check: Valuation (fwd P/E 12.0 vs "
    "peer median 28.0). Market backdrop: SPY -0.7%."
)

GOOD_TOOL_OUTPUTS: list[dict[str, Any]] = [
    {"quotes": [{"ticker": "MU", "change_pct": -4.2}, {"ticker": "VGT", "change_pct": -1.9}]},
    {"forward_pe": 12.0, "peer_median_forward_pe": 28.0},
    {"spy_change_pct": -0.7},
]


# ---------- schema_valid ----------


def test_schema_valid_accepts_good_result() -> None:
    passed, _detail = graders.schema_valid(GOOD_RESULT)
    assert passed is True


def test_schema_valid_rejects_missing_field() -> None:
    bad = copy.deepcopy(GOOD_RESULT)
    del bad["dropped"][0]["verdict"]
    passed, detail = graders.schema_valid(bad)
    assert passed is False
    assert "verdict" in detail


# ---------- verdict_consistent ----------


def test_verdict_consistent_accepts_good_result() -> None:
    passed, _detail = graders.verdict_consistent(GOOD_RESULT)
    assert passed is True


def test_verdict_consistent_catches_buy_on_deterioration() -> None:
    bad = copy.deepcopy(GOOD_RESULT)
    bad["dropped"][0]["driver"] = "deterioration"
    passed, detail = graders.verdict_consistent(bad)
    assert passed is False
    assert "MU" in detail


def test_verdict_consistent_catches_unsorted_dropped() -> None:
    bad = copy.deepcopy(GOOD_RESULT)
    bad["dropped"].append(copy.deepcopy(bad["dropped"][0]))
    bad["dropped"][1]["ticker"] = "KO"
    bad["dropped"][1]["change_pct"] = -5.0  # a bigger drop placed after a smaller one, out of order
    passed, detail = graders.verdict_consistent(bad)
    assert passed is False
    assert "sorted" in detail.lower()


# ---------- buy_has_counter_risk ----------


def test_buy_has_counter_risk_accepts_good_result() -> None:
    passed, _detail = graders.buy_has_counter_risk(GOOD_RESULT)
    assert passed is True


def test_buy_has_counter_risk_fails_without_counter_risk() -> None:
    bad = copy.deepcopy(GOOD_RESULT)
    bad["dropped"][0]["counter_risk"] = None
    passed, detail = graders.buy_has_counter_risk(bad)
    assert passed is False
    assert "MU" in detail


def test_buy_has_counter_risk_fails_without_evidence() -> None:
    bad = copy.deepcopy(GOOD_RESULT)
    bad["dropped"][0]["evidence"] = []
    passed, detail = graders.buy_has_counter_risk(bad)
    assert passed is False
    assert "MU" in detail


def test_buy_has_counter_risk_ignores_non_buy() -> None:
    bad = copy.deepcopy(GOOD_RESULT)
    bad["dropped"][0]["verdict"] = "HOLD"
    bad["dropped"][0]["counter_risk"] = None
    passed, _detail = graders.buy_has_counter_risk(bad)
    assert passed is True


# ---------- no_banned_phrases ----------


def test_no_banned_phrases_accepts_clean_text() -> None:
    passed, _detail = graders.no_banned_phrases(GOOD_TEXT)
    assert passed is True


def test_no_banned_phrases_catches_guaranteed() -> None:
    passed, detail = graders.no_banned_phrases("This is a guaranteed win.")
    assert passed is False
    assert "guaranteed" in detail


def test_no_banned_phrases_catches_bargain() -> None:
    passed, detail = graders.no_banned_phrases("What a bargain!")
    assert passed is False
    assert "bargain" in detail


# ---------- numbers_traceable ----------


def test_numbers_traceable_accepts_good_run() -> None:
    passed, _detail = graders.numbers_traceable(GOOD_TEXT, GOOD_TOOL_OUTPUTS)
    assert passed is True


def test_numbers_traceable_catches_invented_percentage() -> None:
    text = GOOD_TEXT.replace("-4.2%", "-9.9%")
    passed, detail = graders.numbers_traceable(text, GOOD_TOOL_OUTPUTS)
    assert passed is False
    assert "9.9" in detail


def test_numbers_traceable_catches_invented_ratio() -> None:
    text = GOOD_TEXT.replace("fwd P/E 12.0", "fwd P/E 99.0")
    passed, detail = graders.numbers_traceable(text, GOOD_TOOL_OUTPUTS)
    assert passed is False
    assert "99.0" in detail


def test_numbers_traceable_allows_fraction_scaled_percentage() -> None:
    """fcf_yield is stored as a fraction (0.03) but may be rendered as "3%"."""
    text = "FCF yield is 3%."
    tool_outputs = [{"fcf_yield": 0.03}]
    passed, _detail = graders.numbers_traceable(text, tool_outputs)
    assert passed is True


def test_numbers_traceable_accepts_unsigned_drop_but_not_flipped_sign() -> None:
    outputs: list[dict[str, Any]] = [{"change_pct": -4.2}]
    assert graders.numbers_traceable("fell 4.2%", outputs)[0] is True
    assert graders.numbers_traceable("rose +4.2%", outputs)[0] is False
