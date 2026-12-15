"""Spec for render.py: render_scan_markdown must reproduce skills/scan/SKILL.md's Output
template from an already-validated ScanResult, with no invented text."""

from __future__ import annotations

from typing import Any

from market_data.models import ScanResult
from market_data.render import render_scan_markdown


def _scan(**overrides: Any) -> ScanResult:
    base: dict[str, Any] = {
        "generated_at": "2026-12-14T15:05:00+00:00",
        "data_fetched_at": "2026-12-14T15:00:00+00:00",
        "backdrop": {
            "spy_change_pct": -0.7,
            "qqq_change_pct": -1.4,
            "voo_change_pct": -0.7,
            "fear_greed": {"value": 31, "label": "Fear"},
            "macro_events": [{"name": "US CPI release"}],
        },
        "dropped": [],
        "below_threshold_or_no_verdict": [],
        "flat_or_up": [],
    }
    base.update(overrides)
    return ScanResult.model_validate(base)


def _noise_entry(**overrides: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {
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
        "valuation_numbers": {"forward_pe": 34.0, "peer_median_forward_pe": 30.0},
        "verdict": "BUY",
        "why": "Sector-wide pullback, not company news.",
        "what_would_flip_it": "A guidance cut would change this.",
        "counter_risk": "Could keep falling with the sector.",
        "confidence": "High",
    }
    entry.update(overrides)
    return entry


def test_header_has_time_backdrop_fear_greed_and_macro() -> None:
    out = render_scan_markdown(_scan())
    assert "🔎 WATCHLIST DROP SCAN — 15:00 UTC · prices delayed" in out
    assert "SPY -0.7% / QQQ -1.4% / VOO -0.7%" in out
    assert "Fear & Greed 31 (Fear)" in out
    assert "Macro: US CPI release" in out


def test_header_missing_fear_greed_and_macro_degrade() -> None:
    out = render_scan_markdown(
        _scan(backdrop={"spy_change_pct": -0.7, "fear_greed": None, "macro_events": []})
    )
    assert "Fear & Greed Insufficient data" in out
    assert "Macro: none high-impact" in out
    assert "QQQ Insufficient data" in out  # missing key degrades, not a crash


def test_no_dropped_tickers_says_nothing_crossed() -> None:
    out = render_scan_markdown(_scan())
    assert "Nothing crossed the threshold" in out


def test_buy_entry_renders_business_check_counter_risk_and_high_confidence() -> None:
    out = render_scan_markdown(_scan(dropped=[_noise_entry()]))
    assert "- NVDA -2.6% vs VGT -1.9% — BUY" in out
    assert (
        'News: "Chip stocks slip as investors rotate into defensive sectors" (Example Wire, 13:30 UTC)'
        in out
    )
    assert (
        "Business check: Moat ✓ · Health ✓ · Valuation ✓ (fwd P/E 34.0 vs peer median 30.0) · Competence ✓"
        in out
    )
    assert "Why: Sector-wide pullback, not company news." in out
    assert (
        "What would flip it: A guidance cut would change this. "
        "Counter-risk: Could keep falling with the sector." in out
    )
    assert "Confidence: High" in out
    assert "Confidence: High (" not in out  # no gap parenthetical when High


def test_deterioration_entry_has_no_business_check_line() -> None:
    entry = _noise_entry(
        driver="deterioration",
        verdict="AVOID",
        counter_risk=None,
        confidence="Medium",
        checks=None,
        valuation_numbers=None,
    )
    out = render_scan_markdown(_scan(dropped=[entry]))
    assert "Business check" not in out
    assert "Counter-risk" not in out


def test_unclear_entry_with_no_evidence_notes_the_gap() -> None:
    entry = _noise_entry(
        driver="unclear",
        verdict="HOLD",
        counter_risk=None,
        confidence="Low",
        evidence=[],
        checks=None,
        valuation_numbers=None,
    )
    out = render_scan_markdown(_scan(dropped=[entry]))
    assert "News: None found in the last 24 hours." in out
    assert "Confidence: Low (also missing: a news headline)" in out


def test_noise_entry_with_null_checks_marks_each_unknown() -> None:
    entry = _noise_entry(
        verdict="HOLD",
        counter_risk=None,
        confidence="Low",
        checks={"moat": True, "health": None, "valuation": True, "competence": None},
        valuation_numbers={"forward_pe": 3.0, "peer_median_forward_pe": 9.4},
    )
    out = render_scan_markdown(_scan(dropped=[entry]))
    assert (
        "Business check: Moat ✓ · Health ? · Valuation ✓ (fwd P/E 3.0 vs peer median 9.4) · Competence ?"
        in out
    )
    assert "Confidence: Low (also missing: health data, competence data)" in out


def test_below_threshold_and_flat_or_up_render() -> None:
    out = render_scan_markdown(
        _scan(
            below_threshold_or_no_verdict=[
                {"ticker": "PG", "change_pct": -0.5, "reason": "below threshold"}
            ],
            flat_or_up=["WMT", "KO"],
        )
    )
    assert "- PG -0.5% — below threshold" in out
    assert "➡️ FLAT OR UP: WMT, KO" in out


def test_empty_below_threshold_and_flat_or_up_say_none() -> None:
    out = render_scan_markdown(_scan())
    assert "- none" in out
    assert "➡️ FLAT OR UP: none" in out


def test_output_ends_with_the_guardrail_footer() -> None:
    out = render_scan_markdown(_scan())
    assert out.rstrip("\n").endswith(
        "They ignore your holdings, risk tolerance, taxes and time horizon. Verify before\n"
        "acting and consider a licensed advisor."
    )
