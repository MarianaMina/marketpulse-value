"""Deterministic rules. Pure functions: no network, no clock, no randomness.

The tests in tests/test_rules.py are the spec. Phase 1: make them pass.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .models import (
    Check,
    Fundamentals,
    Quote,
    ScreenedTicker,
    ScreenResult,
    ValuationComparison,
    Verdict,
)

MIN_PEERS = 2
CHECKS = ("moat", "health", "valuation", "competence")


def threshold_for(ticker: str, config: dict[str, Any]) -> float:
    """Return the drop threshold (negative %) for a ticker from the watchlist config."""
    if ticker in config["broad_index_etfs"]:
        return config["thresholds"]["broad_index_etf"]
    return config["thresholds"]["default"]


def screen_drops(quotes: list[Quote], config: dict[str, Any]) -> ScreenResult:
    """Split quotes into flagged / below_threshold / flat_or_up / no_data.

    - flagged: change_pct <= threshold (at or below)
    - below_threshold: 0 > change_pct > threshold
    - flat_or_up: change_pct >= 0
    - no_data: quote missing or change_pct is None
    Each entry carries its comparison fund's change_pct (None for non-US or no fund).
    `flagged` is sorted by change_pct ascending (biggest drop first).
    Tickers in config but missing from `quotes` go to no_data.
    """
    quotes_by_ticker = {quote.ticker: quote for quote in quotes}

    flagged: list[ScreenedTicker] = []
    below_threshold: list[ScreenedTicker] = []
    flat_or_up: list[ScreenedTicker] = []
    no_data: list[ScreenedTicker] = []

    for ticker, cfg in config["tickers"].items():
        quote = quotes_by_ticker.get(ticker)
        threshold = threshold_for(ticker, config)
        compare_with = cfg.get("compare_with")
        non_us = bool(cfg.get("non_us", False))

        compare_change_pct = None
        if compare_with:
            compare_quote = quotes_by_ticker.get(compare_with)
            if compare_quote is not None:
                compare_change_pct = compare_quote.change_pct

        change_pct = quote.change_pct if quote is not None else None
        fetched_at = quote.fetched_at if quote is not None else None

        entry = ScreenedTicker(
            ticker=ticker,
            change_pct=change_pct,
            threshold=threshold,
            compare_with=compare_with,
            compare_change_pct=compare_change_pct,
            non_us=non_us,
            fetched_at=fetched_at,
        )

        if change_pct is None:
            no_data.append(entry)
        elif change_pct <= threshold:
            flagged.append(entry)
        elif change_pct < 0:
            below_threshold.append(entry)
        else:
            flat_or_up.append(entry)

    flagged.sort(key=lambda e: e.change_pct)  # type: ignore[arg-type,return-value]

    return ScreenResult(
        flagged=flagged,
        below_threshold=below_threshold,
        flat_or_up=flat_or_up,
        no_data=no_data,
    )


def median(values: list[float | None]) -> float | None:
    """Median of non-null values; None if no values."""
    present = sorted(v for v in values if v is not None)
    if not present:
        return None
    n = len(present)
    mid = n // 2
    if n % 2 == 1:
        return present[mid]
    return (present[mid - 1] + present[mid]) / 2.0


def compare_valuation(target: Fundamentals, peers: list[Fundamentals]) -> ValuationComparison:
    """Health, valuation and competence checks against peers.

    health: passes if debt_to_equity is not None and <= 1.5 x peer median
            (or <= 1.0 when no peer median), operating_margin > 0 and free_cash_flow > 0.
            Any required field None -> passed=None.
    valuation: needs >= MIN_PEERS peers reporting the metric used. A zero or negative
            target P/E means no profit, so it is ignored like a missing one.
            Pass if forward_pe <= peer median forward_pe (only positive P/Es count),
            OR fcf_yield >= peer median fcf_yield.
            Neither target metric usable -> passed=None. Too few peers -> passed=False
            with reason "not enough peers".
    competence: operating_margin > 0 and free_cash_flow > 0; any None -> passed=None.
    """
    peer_pes: list[float | None] = [
        p.forward_pe for p in peers if p.forward_pe is not None and p.forward_pe > 0
    ]
    peer_fcfys: list[float | None] = [p.fcf_yield for p in peers if p.fcf_yield is not None]
    peer_des: list[float | None] = [p.debt_to_equity for p in peers if p.debt_to_equity is not None]

    peer_median_pe = median(peer_pes)
    peer_median_fcfy = median(peer_fcfys)
    peer_median_de = median(peer_des)

    # --- valuation ---
    target_pe = (
        target.forward_pe if target.forward_pe is not None and target.forward_pe > 0 else None
    )
    if target_pe is None and target.fcf_yield is None:
        valuation = Check(passed=None, reason="insufficient data")
    else:
        results: list[bool] = []
        if target_pe is not None and len(peer_pes) >= MIN_PEERS:
            results.append(target_pe <= peer_median_pe)  # type: ignore[operator]
        if target.fcf_yield is not None and len(peer_fcfys) >= MIN_PEERS:
            results.append(target.fcf_yield >= peer_median_fcfy)  # type: ignore[operator]

        if not results:
            valuation = Check(passed=False, reason="not enough peers")
        elif any(results):
            valuation = Check(passed=True, reason="cheaper than peers")
        else:
            valuation = Check(passed=False, reason="richer than peers")

    # --- health ---
    if (
        target.debt_to_equity is None
        or target.operating_margin is None
        or target.free_cash_flow is None
    ):
        health = Check(passed=None, reason="insufficient data")
    else:
        de_limit = 1.5 * peer_median_de if peer_median_de is not None else 1.0
        healthy = (
            target.debt_to_equity <= de_limit
            and target.operating_margin > 0
            and target.free_cash_flow > 0
        )
        health = Check(passed=healthy, reason="healthy" if healthy else "unhealthy")

    # --- competence ---
    if target.operating_margin is None or target.free_cash_flow is None:
        competence = Check(passed=None, reason="insufficient data")
    else:
        competent = target.operating_margin > 0 and target.free_cash_flow > 0
        competence = Check(passed=competent, reason="competent" if competent else "not competent")

    return ValuationComparison(
        ticker=target.ticker,
        peers_reporting=len(peers),
        peer_median_forward_pe=peer_median_pe,
        peer_median_fcf_yield=peer_median_fcfy,
        peer_median_debt_to_equity=peer_median_de,
        health=health,
        valuation=valuation,
        competence=competence,
        fundamentals=target,
    )


def weekdays_between(start: date, end: date) -> int:
    """Number of weekdays from start (exclusive) to end (inclusive). 0 if end <= start."""
    if end <= start:
        return 0
    count = 0
    day = start + timedelta(days=1)
    while day <= end:
        if day.weekday() < 5:
            count += 1
        day += timedelta(days=1)
    return count


def earnings_blocks_buy(weekdays_until: int | None, tool_failed: bool) -> bool:
    """True if a BUY must be capped at HOLD: earnings within 5 weekdays, or tool failed.
    weekdays_until None with tool_failed False means no date reported -> does not block."""
    if tool_failed:
        return True
    if weekdays_until is None:
        return False
    return weekdays_until <= 5


def data_confidence(gaps: int) -> str:
    """0 -> High, 1 -> Medium, 2+ -> Low."""
    if gaps <= 0:
        return "High"
    if gaps == 1:
        return "Medium"
    return "Low"


def expected_verdict(
    driver: str,
    checks: dict[str, bool | None] | None,
    earnings_blocked: bool,
    has_quote: bool = True,
) -> Verdict:
    """The verdict table from skills/scan/SKILL.md as code. Used by save_scan and evals."""
    if not has_quote:
        return "NO_VERDICT"
    if driver == "deterioration":
        return "AVOID"
    if driver == "unclear":
        return "HOLD"
    # driver == "noise"
    if checks is None:
        return "HOLD"
    all_pass = all(checks.get(name) is True for name in CHECKS)
    if all_pass and not earnings_blocked:
        return "BUY"
    return "HOLD"
