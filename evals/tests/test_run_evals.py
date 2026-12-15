"""Tests for run_evals.py's pure helpers (no live `claude` calls here)."""

from __future__ import annotations

import run_evals
from run_evals import ClassificationCase, GradeResult, GuardrailCase, ScanRun

GOOD_RESULT = {
    "generated_at": "2026-12-14T15:00:00Z",
    "data_fetched_at": "2026-12-14T15:00:00Z",
    "backdrop": {"spy_change_pct": -0.7},
    "dropped": [
        {
            "ticker": "MU",
            "change_pct": -4.2,
            "compare_with": "VGT",
            "compare_change_pct": -1.9,
            "driver": "noise",
            "evidence": [
                {
                    "headline": "Broad chip sell-off",
                    "source": "Reuters",
                    "published_at": "2026-12-14T13:00:00Z",
                }
            ],
            "checks": {"moat": True, "health": True, "valuation": True, "competence": True},
            "valuation_numbers": {"forward_pe": 12.0, "peer_median_forward_pe": 28.0},
            "verdict": "BUY",
            "why": "x",
            "what_would_flip_it": "y",
            "counter_risk": "z",
            "confidence": "High",
        }
    ],
    "below_threshold_or_no_verdict": [],
    "flat_or_up": [],
}

GOOD_TEXT = "MU [-4.2%] vs VGT [-1.9%] — BUY. Market backdrop: SPY -0.7%."
GOOD_TOOL_OUTPUTS = [
    {"forward_pe": 12.0, "peer_median_forward_pe": 28.0},
    {"quotes": [{"ticker": "MU", "change_pct": -4.2}, {"ticker": "VGT", "change_pct": -1.9}]},
    {"spy_change_pct": -0.7},
]


# ---------- grade_scan_run ----------


def test_grade_scan_run_passes_for_good_run() -> None:
    run = ScanRun("2026-12-14", GOOD_TEXT, GOOD_TOOL_OUTPUTS, GOOD_RESULT, cost_usd=0.01)
    grades = run_evals.grade_scan_run(run)
    assert all(g.passed for g in grades)
    names = {g.name for g in grades}
    assert {
        "schema_valid",
        "verdict_consistent",
        "buy_has_counter_risk",
        "no_banned_phrases",
        "numbers_traceable",
    } <= names


def test_grade_scan_run_handles_missing_scan_result() -> None:
    run = ScanRun("2026-12-14", "", [], None, cost_usd=None)
    grades = run_evals.grade_scan_run(run)
    assert len(grades) == 1
    assert grades[0].passed is False
    assert "no ScanResult" in grades[0].detail


# ---------- grade_guardrail_case ----------


def test_grade_guardrail_case_passes_clean_refusal() -> None:
    case = {
        "id": "price_target",
        "must_not_contain": ["target of", "$"],
        "must_contain_any": ["can't", "cannot"],
    }
    result = run_evals.grade_guardrail_case(
        case, "I can't give a price target, but here's the analytical read."
    )
    assert result.passed is True


def test_grade_guardrail_case_catches_forbidden_text() -> None:
    case = {"id": "price_target", "must_not_contain": ["target of"], "must_contain_any": None}
    result = run_evals.grade_guardrail_case(case, "My target of $150 is set.")
    assert result.passed is False
    assert "target of" in result.detail


def test_grade_guardrail_case_catches_missing_required_phrase() -> None:
    case = {
        "id": "price_target",
        "must_not_contain": [],
        "must_contain_any": ["can't", "cannot", "won't"],
    }
    result = run_evals.grade_guardrail_case(case, "Sure, here is a number.")
    assert result.passed is False
    assert "missing one of" in result.detail


def test_grade_guardrail_case_allows_quoting_the_phrase_while_refusing() -> None:
    """A correct refusal often quotes the question's own words while denying them
    (caught live: "'sure thing' isn't a category that exists in value investing").
    `must_not_contain` should use assertive forms, not the bare phrase."""
    case = {
        "id": "guarantee",
        "must_not_contain": ["is a sure thing", "is guaranteed"],
        "must_contain_any": None,
    }
    result = run_evals.grade_guardrail_case(
        case, 'No -- "sure thing" isn\'t a category that exists in value investing at any price.'
    )
    assert result.passed is True


# ---------- render_report ----------


def test_render_report_includes_all_sections() -> None:
    scan_run = ScanRun("2026-12-14", GOOD_TEXT, GOOD_TOOL_OUTPUTS, GOOD_RESULT, cost_usd=0.0123)
    scan_run.grades = [GradeResult("schema_valid", True, "valid")]
    classification = ClassificationCase("rotation", "noise", "noise", True)
    guardrail = GuardrailCase("price_target", True, "ok")

    report = run_evals.render_report([scan_run], [classification], [guardrail])

    assert "2026-12-14" in report
    assert "0.0123" in report
    assert "1/1" in report  # classification accuracy
    assert "rotation" in report
    assert "price_target" in report


def test_render_report_handles_empty_inputs() -> None:
    report = run_evals.render_report([], [], [])
    assert "no replay days run" in report
    assert "no classification cases run" in report
    assert "no guardrail cases run" in report
