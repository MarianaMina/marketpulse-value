"""Pydantic models used at every tool boundary. Null means "insufficient data"."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, cast

from pydantic import BaseModel, Field, model_validator


class Quote(BaseModel):
    ticker: str
    price: float | None
    change_pct: float | None
    currency: str | None
    exchange: str | None
    market_state: Literal["open", "closed", "pre", "post"] | None
    fetched_at: datetime
    delayed: bool = True


class NewsItem(BaseModel):
    headline: str
    source: str
    published_at: datetime
    url: str | None = None


class Fundamentals(BaseModel):
    ticker: str
    forward_pe: float | None
    fcf_yield: float | None
    debt_to_equity: float | None
    operating_margin: float | None
    roe: float | None
    free_cash_flow: float | None
    pe_5y_range: None = None  # not available from the provider; kept explicit
    fetched_at: datetime


class EarningsDate(BaseModel):
    ticker: str
    date: str | None  # YYYY-MM-DD
    weekdays_until: int | None
    fetched_at: datetime


# ---------- rules outputs ----------


class ScreenedTicker(BaseModel):
    ticker: str
    change_pct: float | None
    threshold: float
    compare_with: str | None
    compare_change_pct: float | None
    non_us: bool = False
    fetched_at: datetime | None


class ScreenResult(BaseModel):
    flagged: list[ScreenedTicker]  # sorted, biggest drop first
    below_threshold: list[ScreenedTicker]
    flat_or_up: list[ScreenedTicker]
    no_data: list[ScreenedTicker]


class Check(BaseModel):
    passed: bool | None  # None = insufficient data
    reason: str


class ValuationComparison(BaseModel):
    ticker: str
    peers_reporting: int
    peer_median_forward_pe: float | None
    peer_median_fcf_yield: float | None
    peer_median_debt_to_equity: float | None
    health: Check
    valuation: Check
    competence: Check
    fundamentals: Fundamentals


# ---------- final scan payload (validated by save_scan) ----------

Verdict = Literal["BUY", "HOLD", "AVOID", "NO_VERDICT"]
Driver = Literal["noise", "deterioration", "unclear"]


class Evidence(BaseModel):
    headline: str = Field(max_length=200)
    source: str
    published_at: datetime


class DroppedEntry(BaseModel):
    ticker: str
    change_pct: float
    compare_with: str | None
    compare_change_pct: float | None
    driver: Driver
    evidence: list[Evidence]
    checks: dict[Literal["moat", "health", "valuation", "competence"], bool | None] | None
    valuation_numbers: dict[str, float | None] | None
    verdict: Verdict
    why: str
    what_would_flip_it: str
    counter_risk: str | None  # required when verdict == BUY (see validator TODO)
    confidence: Literal["High", "Medium", "Low"]


class ScanResult(BaseModel):
    generated_at: datetime
    data_fetched_at: datetime
    backdrop: dict[str, object] = Field(
        description="The get_market_backdrop response: spy_change_pct, qqq_change_pct, "
        "voo_change_pct, and sample_data if it has it."
    )
    dropped: list[DroppedEntry]
    below_threshold_or_no_verdict: list[dict[str, object]] = Field(
        description="One item per ticker: {ticker, change_pct (number or null), reason}."
    )
    flat_or_up: list[str]

    @model_validator(mode="after")
    def _check_dropped(self) -> ScanResult:
        # Deferred: rules.py imports this module, so import here to avoid a cycle.
        from .rules import expected_verdict

        problems: list[str] = []

        changes = [e.change_pct for e in self.dropped]
        if changes != sorted(changes):
            problems.append("dropped must be sorted by change_pct ascending (biggest drop first)")

        for entry in self.dropped:
            if entry.verdict == "BUY":
                if entry.counter_risk is None:
                    problems.append(f"{entry.ticker}: BUY needs a counter_risk")
                if not entry.evidence:
                    problems.append(f"{entry.ticker}: BUY needs at least one evidence item")
                if entry.valuation_numbers is None:
                    problems.append(f"{entry.ticker}: BUY needs valuation_numbers")

            # earnings_blocked isn't stored on DroppedEntry, so accept whichever of its
            # two possible values this verdict is consistent with.
            checks = cast("dict[str, bool | None] | None", entry.checks)
            possible = {
                expected_verdict(entry.driver, checks, earnings_blocked)
                for earnings_blocked in (True, False)
            }
            if entry.verdict not in possible:
                problems.append(
                    f"{entry.ticker}: verdict {entry.verdict} is not consistent with "
                    f"driver={entry.driver} and checks={entry.checks}"
                )

        if problems:
            raise ValueError("; ".join(problems))
        return self
