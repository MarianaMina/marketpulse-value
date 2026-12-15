"""Render a saved ScanResult as the markdown card from skills/scan/SKILL.md's Output
section. Pure function: no network, no clock, no randomness.

This only formats fields the scan already judged and saved (why, what_would_flip_it,
confidence, driver, verdict) — it never writes new explanation. Where SKILL.md's output
leans on a human writer's paraphrase (the "News" line), this quotes the saved evidence
verbatim with its source and time instead of inventing a summary.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from .models import DroppedEntry, ScanResult

_CheckKey = Literal["moat", "health", "valuation", "competence"]
_CHECK_ORDER: tuple[_CheckKey, ...] = ("moat", "health", "valuation", "competence")
_CHECK_LABELS: dict[_CheckKey, str] = {
    "moat": "Moat",
    "health": "Health",
    "valuation": "Valuation",
    "competence": "Competence",
}


def _hhmm(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%H:%M UTC")


def _pct(value: Any) -> str:
    return f"{value:.1f}%" if isinstance(value, int | float) else "Insufficient data"


def _check_mark(value: bool | None) -> str:
    if value is True:
        return "✓"
    if value is False:
        return "✗"
    return "?"


def _fund_move(backdrop: dict[str, Any], label: str, key: str) -> str:
    return f"{label} {_pct(backdrop.get(key))}"


def _fear_greed(backdrop: dict[str, Any]) -> str:
    fg = backdrop.get("fear_greed")
    if not isinstance(fg, dict) or fg.get("value") is None:
        return "Insufficient data"
    label = fg.get("label")
    return f"{fg['value']} ({label})" if label else str(fg["value"])


def _macro(backdrop: dict[str, Any]) -> str:
    events = backdrop.get("macro_events")
    if not events or not isinstance(events, list):
        return "none high-impact"
    return "; ".join(str(e.get("name", e)) if isinstance(e, dict) else str(e) for e in events)


def _news_line(entry: DroppedEntry) -> str:
    if not entry.evidence:
        return "None found in the last 24 hours."
    return " ".join(
        f'"{item.headline}" ({item.source}, {_hhmm(item.published_at)})' for item in entry.evidence
    )


def _business_check_line(entry: DroppedEntry) -> str | None:
    if entry.driver != "noise":
        return None
    if entry.checks is None:
        return "Business check: Insufficient data"
    valuation = entry.valuation_numbers or {}
    fwd_pe = valuation.get("forward_pe")
    peer_pe = valuation.get("peer_median_forward_pe")
    valuation_suffix = (
        f" (fwd P/E {fwd_pe:.1f} vs peer median {peer_pe:.1f})"
        if isinstance(fwd_pe, int | float) and isinstance(peer_pe, int | float)
        else ""
    )
    checks = entry.checks
    parts = [f"{_CHECK_LABELS[key]} {_check_mark(checks.get(key))}" for key in _CHECK_ORDER]
    parts[2] += valuation_suffix
    return "Business check: " + " · ".join(parts)


def _gap_note(entry: DroppedEntry) -> str | None:
    """Name every field this entry's own data shows as null. Never a guess at why it's
    null, just which fields are — the same information `confidence` was counted from."""
    gaps: list[str] = []
    if not entry.evidence:
        gaps.append("a news headline")
    if entry.checks:
        checks = entry.checks
        gaps += [f"{key} data" for key in _CHECK_ORDER if checks.get(key) is None]
    if entry.valuation_numbers:
        gaps += [
            key.replace("_", " ") for key, value in entry.valuation_numbers.items() if value is None
        ]
    return "also missing: " + ", ".join(gaps) if gaps else None


def _dropped_block(entry: DroppedEntry) -> list[str]:
    header = f"- {entry.ticker} {_pct(entry.change_pct)}"
    if entry.compare_with:
        header += f" vs {entry.compare_with} {_pct(entry.compare_change_pct)}"
    header += f" — {entry.verdict}"

    lines = [header, f"  News: {_news_line(entry)}"]
    business_check = _business_check_line(entry)
    if business_check:
        lines.append(f"  {business_check}")
    lines.append(f"  Why: {entry.why}")

    flip = f"  What would flip it: {entry.what_would_flip_it}"
    if entry.counter_risk:
        flip += f" Counter-risk: {entry.counter_risk}"
    lines.append(flip)

    gap = _gap_note(entry) if entry.confidence != "High" else None
    confidence = f"  Confidence: {entry.confidence}"
    if gap:
        confidence += f" ({gap})"
    lines.append(confidence)
    return lines


def _below_line(item: dict[str, Any]) -> str:
    move = _pct(item.get("change_pct")) if item.get("change_pct") is not None else "—"
    return f"- {item.get('ticker')} {move} — {item.get('reason', '')}"


def render_scan_markdown(scan: ScanResult) -> str:
    """The exact layout in skills/scan/SKILL.md's Output section, filled from `scan`."""
    backdrop = scan.backdrop
    funds = " / ".join(
        _fund_move(backdrop, label, key)
        for label, key in [
            ("SPY", "spy_change_pct"),
            ("QQQ", "qqq_change_pct"),
            ("VOO", "voo_change_pct"),
        ]
    )

    lines = [
        f"🔎 WATCHLIST DROP SCAN — {_hhmm(scan.data_fetched_at)} · prices delayed",
        f"Market backdrop: {funds} · Fear & Greed {_fear_greed(backdrop)} · Macro: {_macro(backdrop)}",
        "",
        "📉 DROPPED TODAY",
    ]
    if not scan.dropped:
        lines.append("Nothing crossed the threshold")
    else:
        for i, entry in enumerate(scan.dropped):
            if i:
                lines.append("")
            lines.extend(_dropped_block(entry))

    lines += ["", "⚪ BELOW THRESHOLD OR NO VERDICT"]
    if scan.below_threshold_or_no_verdict:
        lines += [_below_line(item) for item in scan.below_threshold_or_no_verdict]
    else:
        lines.append("- none")

    lines += [
        "",
        f"➡️ FLAT OR UP: {', '.join(scan.flat_or_up) if scan.flat_or_up else 'none'}",
        "",
        "⚠️ Analytical reads on today's price action and news, not personal financial advice.",
        "They ignore your holdings, risk tolerance, taxes and time horizon. Verify before",
        "acting and consider a licensed advisor.",
    ]
    return "\n".join(lines) + "\n"
