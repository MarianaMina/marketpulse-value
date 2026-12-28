"""Run the scan headless against live data and write the card to docs/scans/.

Driven by .github/workflows/morning-scan.yml (cron + workflow_dispatch). Reuses
`_claude_headless` from run_evals.py -- same headless invocation evals already
use, just against `yfinance` instead of a replay day, and with no grading.
"""

from __future__ import annotations

import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from run_evals import ALLOWED_TOOLS, ROOT, _claude_headless, _saved_scan_result

SCANS_DIR = ROOT / "docs" / "scans"


def is_degraded(scan_result: dict[str, Any] | None) -> bool:
    """True when there's no real market data to report (yfinance down, or a
    market holiday): no saved ScanResult, or every backdrop index is null."""
    if scan_result is None:
        return True
    backdrop = scan_result.get("backdrop") or {}
    indices = (
        backdrop.get("spy_change_pct"),
        backdrop.get("qqq_change_pct"),
        backdrop.get("voo_change_pct"),
    )
    return all(v is None for v in indices)


def main() -> None:
    env = {**os.environ, "MARKETPULSE_PROVIDER": "yfinance"}
    headless = _claude_headless("/marketpulse-value:scan", env, allowed_tools=ALLOWED_TOOLS)
    scan_result = _saved_scan_result(headless.tool_calls)

    if is_degraded(scan_result):
        print(
            "No real market data today (yfinance down, or a market holiday) "
            "-- skipping the commit.",
            file=sys.stderr,
        )
        return

    day = datetime.now(UTC).strftime("%Y-%m-%d")
    SCANS_DIR.mkdir(parents=True, exist_ok=True)
    out_path: Path = SCANS_DIR / f"{day}.md"
    out_path.write_text(headless.final_text)
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
