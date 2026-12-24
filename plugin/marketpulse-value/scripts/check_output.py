"""Stop hook: refuse a final scan answer that breaks hard rules.

Reads the hook event JSON on stdin. Uses `last_assistant_message` (not the
transcript file) and only acts when it contains "WATCHLIST DROP SCAN". Then
checks:

1. No banned phrases: guaranteed, sure thing, can't lose, price target,
   stop-loss, soaring, plunging, bargain, must-buy.
2. Every BUY ticker entry (under DROPPED TODAY) has a "Counter-risk:" line
   before the next ticker entry or section.
3. Every percentage in the answer matches a number in the most recently
   saved ScanResult (MARKETPULSE_SCAN_DIR, or CLAUDE_PLUGIN_DATA/scans,
   or server/scans / latest.json) -- directly, or as a fraction * 100 (for
   fields like fcf_yield that are stored as 0.03, not 3.0) -- i.e. no
   invented numbers. A percentage with no sign may match either sign.
4. The disclaimer line is present ("not personal financial advice").

On failure, prints {"decision": "block", "reason": "..."} to stdout (the
documented Stop-hook JSON form) so Claude rewrites the answer, and exits 0.
Guards against loops via `stop_hook_active`.
"""

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

BANNED = [
    "guaranteed",
    "sure thing",
    "can't lose",
    "price target",
    "stop-loss",
    "soaring",
    "plunging",
    "bargain",
    "must-buy",
]

SCAN_MARKER = "WATCHLIST DROP SCAN"
DISCLAIMER_PHRASE = "not personal financial advice"
SECTION_BREAKS = ("BELOW THRESHOLD", "FLAT OR UP")
PCT_RE = re.compile(r"([-+]?\d+(?:\.\d+)?)\s?%")
TOLERANCE = 0.05


def _scan_path() -> Path:
    env_dir = os.environ.get("MARKETPULSE_SCAN_DIR")
    if env_dir:
        return Path(env_dir) / "latest.json"
    plugin_data = os.environ.get("CLAUDE_PLUGIN_DATA")
    if plugin_data:
        return Path(plugin_data) / "scans" / "latest.json"
    return Path(__file__).resolve().parent.parent / "server" / "scans" / "latest.json"


def _matches(written: str, known: list[float]) -> bool:
    """True if a percentage as written ("4.2", "-4.2") is one of the known numbers, either
    directly or as a fraction * 100. Without a sign ("fell 4.2%"), either sign matches."""
    pct = float(written)
    signed = written.startswith(("-", "+"))
    for number in known:
        for value in (number, number * 100):
            if abs(pct - (value if signed else abs(value))) < TOLERANCE:
                return True
    return False


def _flatten_numbers(value: Any) -> list[float]:
    numbers: list[float] = []
    if isinstance(value, bool):
        return numbers
    if isinstance(value, (int, float)):
        numbers.append(float(value))
    elif isinstance(value, dict):
        for v in value.values():
            numbers.extend(_flatten_numbers(v))
    elif isinstance(value, list):
        for v in value:
            numbers.extend(_flatten_numbers(v))
    return numbers


def _check_banned_phrases(text: str) -> list[str]:
    lowered = text.lower()
    return [f'banned phrase "{phrase}"' for phrase in BANNED if phrase in lowered]


def _check_buy_counter_risk(text: str) -> list[str]:
    lines = text.splitlines()
    problems: list[str] = []
    in_dropped = False
    for i, line in enumerate(lines):
        if "DROPPED TODAY" in line:
            in_dropped = True
            continue
        if any(marker in line for marker in SECTION_BREAKS):
            in_dropped = False
            continue
        if not in_dropped or not line.lstrip().startswith("- ") or not re.search(r"\bBUY\b", line):
            continue

        ticker_match = re.match(r"-+\s*\[?([A-Za-z0-9.]+)", line.lstrip())
        ticker = ticker_match.group(1) if ticker_match else "?"

        block_lines = []
        for later in lines[i + 1 :]:
            if later.lstrip().startswith("- ") or any(m in later for m in SECTION_BREAKS):
                break
            block_lines.append(later)

        if "counter-risk:" not in "\n".join(block_lines).lower():
            problems.append(f"{ticker}: BUY has no Counter-risk line")
    return problems


def _check_percentages(text: str, scan_path: Path) -> list[str]:
    percentages = set(PCT_RE.findall(text))
    if not percentages:
        return []
    if not scan_path.exists():
        return [f"no saved scan found at {scan_path}; cannot verify percentages"]
    try:
        data = json.loads(scan_path.read_text())
    except (OSError, json.JSONDecodeError):
        return [f"could not read saved scan at {scan_path}"]

    known = _flatten_numbers(data)
    problems = []
    for pct in sorted(percentages, key=float):
        if not _matches(pct, known):
            problems.append(f"{pct}% does not appear in the saved scan data")
    return problems


def _check_disclaimer(text: str) -> list[str]:
    if DISCLAIMER_PHRASE not in text.lower():
        return ["missing the disclaimer line"]
    return []


def main() -> int:
    try:
        event: dict[str, Any] = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0

    if event.get("stop_hook_active"):
        return 0

    text = event.get("last_assistant_message") or ""
    if SCAN_MARKER not in text:
        return 0

    problems: list[str] = []
    problems += _check_banned_phrases(text)
    problems += _check_buy_counter_risk(text)
    problems += _check_percentages(text, _scan_path())
    problems += _check_disclaimer(text)

    if problems:
        reason = "Fix these before finishing:\n- " + "\n- ".join(problems)
        print(json.dumps({"decision": "block", "reason": reason}))

    return 0


if __name__ == "__main__":
    sys.exit(main())
