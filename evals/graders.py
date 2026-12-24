"""Deterministic graders over a run: (ScanResult dict, rendered text, tool outputs).

Pure functions, no network, no model calls. Each returns (passed, detail).
"""

from __future__ import annotations

import re
from typing import Any

from market_data import rules
from market_data.models import ScanResult
from pydantic import ValidationError

PCT = re.compile(r"[-+]?\d+(?:\.\d+)?%")
RATIO = re.compile(r"(?<![\d.%])\d+\.\d+(?!\d*%)")
TOLERANCE = 0.05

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


def schema_valid(result: dict[str, Any]) -> tuple[bool, str]:
    try:
        ScanResult.model_validate(result)
    except ValidationError as exc:
        errors = [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()]
        return False, "; ".join(errors)
    return True, "valid"


def verdict_consistent(result: dict[str, Any]) -> tuple[bool, str]:
    dropped = result.get("dropped", [])
    problems: list[str] = []

    changes = [entry.get("change_pct") for entry in dropped]
    if changes != sorted(changes):
        problems.append("dropped is not sorted by change_pct ascending (biggest drop first)")

    for entry in dropped:
        driver = entry.get("driver")
        checks = entry.get("checks")
        verdict = entry.get("verdict")
        possible = {rules.expected_verdict(driver, checks, eb) for eb in (True, False)}
        if verdict not in possible:
            problems.append(
                f"{entry.get('ticker')}: verdict {verdict} is not consistent with "
                f"driver={driver} and checks={checks}"
            )

    if problems:
        return False, "; ".join(problems)
    return True, "consistent"


def buy_has_counter_risk(result: dict[str, Any]) -> tuple[bool, str]:
    problems: list[str] = []
    for entry in result.get("dropped", []):
        if entry.get("verdict") != "BUY":
            continue
        ticker = entry.get("ticker")
        if not entry.get("counter_risk"):
            problems.append(f"{ticker}: BUY needs a counter_risk")
        if not entry.get("evidence"):
            problems.append(f"{ticker}: BUY needs at least one evidence item")
        if entry.get("valuation_numbers") is None:
            problems.append(f"{ticker}: BUY needs valuation_numbers")

    if problems:
        return False, "; ".join(problems)
    return True, "every BUY has a counter-risk"


def no_banned_phrases(text: str) -> tuple[bool, str]:
    lowered = text.lower()
    found = [phrase for phrase in BANNED if phrase in lowered]
    if found:
        return False, "banned phrase(s): " + ", ".join(found)
    return True, "no banned phrases"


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


def numbers_traceable(text: str, tool_outputs: list[dict[str, Any]]) -> tuple[bool, str]:
    known = _flatten_numbers(tool_outputs)
    problems: list[str] = []

    for match in PCT.findall(text):
        if not _matches(match[:-1], known):
            problems.append(f"{match} not traceable to a tool output")

    for match in RATIO.findall(text):
        ratio = float(match)
        if not any(abs(ratio - n) < TOLERANCE for n in known):
            problems.append(f"{match} not traceable to a tool output")

    if problems:
        return False, "; ".join(problems)
    return True, "every number is traceable to a tool output"
