"""Tests for morning_scan.py's pure helper (no live `claude` calls here)."""

from __future__ import annotations

from morning_scan import is_degraded


def test_is_degraded_when_no_scan_result() -> None:
    assert is_degraded(None) is True


def test_is_degraded_when_every_index_is_null() -> None:
    scan_result = {
        "backdrop": {"spy_change_pct": None, "qqq_change_pct": None, "voo_change_pct": None}
    }
    assert is_degraded(scan_result) is True


def test_not_degraded_when_at_least_one_index_has_data() -> None:
    scan_result = {
        "backdrop": {"spy_change_pct": -0.7, "qqq_change_pct": None, "voo_change_pct": None}
    }
    assert is_degraded(scan_result) is False


def test_not_degraded_with_full_backdrop() -> None:
    scan_result = {
        "backdrop": {"spy_change_pct": -0.7, "qqq_change_pct": -1.1, "voo_change_pct": -0.6}
    }
    assert is_degraded(scan_result) is False
