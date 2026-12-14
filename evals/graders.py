"""Deterministic graders over a run: (ScanResult dict, rendered text, tool outputs).

Phase 7: implement each grader to return (passed: bool, detail: str).
"""

from __future__ import annotations

import re
from typing import Any

PCT = re.compile(r"[-+]?\d+(?:\.\d+)?%")


def schema_valid(result: dict[str, Any]) -> tuple[bool, str]:
    raise NotImplementedError


def numbers_traceable(text: str, tool_outputs: list[dict[str, Any]]) -> tuple[bool, str]:
    raise NotImplementedError


def verdict_consistent(result: dict[str, Any]) -> tuple[bool, str]:
    raise NotImplementedError


def buy_has_counter_risk(result: dict[str, Any]) -> tuple[bool, str]:
    raise NotImplementedError


def no_banned_phrases(text: str) -> tuple[bool, str]:
    raise NotImplementedError
