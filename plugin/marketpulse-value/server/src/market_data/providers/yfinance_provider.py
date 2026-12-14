"""Live provider using yfinance (delayed, unofficial; fine for a demo, not production).

Phase 2 notes:
- Batch quotes with yf.Tickers / yf.download; compute change_pct from previous close.
- Map yfinance's info keys to Fundamentals; anything missing -> None.
- FCF yield = free cash flow / market cap, computed here (code, not the model).
- Fear & Greed and the macro calendar: find a source whose terms allow automated
  access; on any failure return nulls with an "error" field, never raise.
"""

from __future__ import annotations


class YFinanceProvider:
    def __init__(self) -> None:
        pass  # TODO(phase 2)
