"""Pydantic models used at every tool boundary. Null means "insufficient data"."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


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
    backdrop: dict[str, object]
    dropped: list[DroppedEntry]
    below_threshold_or_no_verdict: list[dict[str, object]]
    flat_or_up: list[str]

    # TODO(phase 3): model_validator enforcing
    #   - BUY needs counter_risk, >=1 evidence item and non-null valuation_numbers
    #   - dropped sorted by change_pct ascending
    #   - verdict consistent with driver/checks (call rules.expected_verdict)
