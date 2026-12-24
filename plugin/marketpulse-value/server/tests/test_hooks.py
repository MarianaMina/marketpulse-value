"""Phase 6 spec: guard_watchlist.py (PreToolUse) and check_output.py (Stop).

Both are invoked exactly as Claude Code would: run as a subprocess, hook
event JSON fed on stdin, exit code (and stderr/stdout) asserted.
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "scripts"
GUARD = SCRIPTS_DIR / "guard_watchlist.py"
CHECK_OUTPUT = SCRIPTS_DIR / "check_output.py"


def _run(
    script: Path, event: dict[str, Any], env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script)],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


# ---------- guard_watchlist.py ----------


def test_guard_blocks_write_to_watchlist_yaml() -> None:
    event = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Write",
        "tool_input": {
            "file_path": "/repo/plugin/marketpulse-value/server/src/market_data/config/watchlist.yaml"
        },
    }
    result = _run(GUARD, event)
    assert result.returncode == 2
    assert "update_watchlist" in result.stderr


def test_guard_blocks_edit_with_windows_backslashes() -> None:
    event = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Edit",
        "tool_input": {
            "file_path": r"C:\repo\plugin\marketpulse-value\server\src\market_data\config\watchlist.yaml",
            "old_string": "a",
            "new_string": "b",
        },
    }
    result = _run(GUARD, event)
    assert result.returncode == 2
    assert "update_watchlist" in result.stderr


def test_guard_blocks_multiedit() -> None:
    event = {
        "hook_event_name": "PreToolUse",
        "tool_name": "MultiEdit",
        "tool_input": {
            "file_path": "/repo/plugin/marketpulse-value/server/src/market_data/config/watchlist.yaml",
            "edits": [{"old_string": "a", "new_string": "b"}],
        },
    }
    result = _run(GUARD, event)
    assert result.returncode == 2


def test_guard_allows_other_files() -> None:
    event = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Write",
        "tool_input": {"file_path": "/repo/plugin/marketpulse-value/skills/scan/SKILL.md"},
    }
    result = _run(GUARD, event)
    assert result.returncode == 0
    assert result.stderr == ""


def test_guard_allows_similarly_named_file_outside_config_dir() -> None:
    event = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Write",
        "tool_input": {"file_path": "/repo/docs/watchlist.yaml"},
    }
    result = _run(GUARD, event)
    assert result.returncode == 0


def test_guard_allows_when_file_path_missing() -> None:
    event = {"hook_event_name": "PreToolUse", "tool_name": "MultiEdit", "tool_input": {}}
    result = _run(GUARD, event)
    assert result.returncode == 0


def test_guard_allows_malformed_json() -> None:
    result = subprocess.run(
        [sys.executable, str(GUARD)], input="not json", capture_output=True, text=True, check=False
    )
    assert result.returncode == 0


# ---------- check_output.py ----------

GOOD_ANSWER = """\
🔎 WATCHLIST DROP SCAN — 15:00 UTC · prices delayed
Market backdrop: SPY -0.7% / QQQ -1.4% / VOO -0.7%

📉 DROPPED TODAY
- MU [-4.2%] vs VGT [-1.9%] — BUY
  News: Broad chip sell-off, Reuters, 13:00 UTC.
  Business check: Moat [✓] · Health [✓] · Valuation [✓] (fwd P/E 12.0 vs peer median 28.0) · Competence [✓]
  Why: Drop matches the sector move, fundamentals look fine.
  What would flip it: A guidance cut at next earnings.   Counter-risk: Memory prices could fall further.
  Confidence: High

⚪ BELOW THRESHOLD OR NO VERDICT
- XLP [-0.4%] — below threshold

➡️ FLAT OR UP: WMT

⚠️ Analytical reads on today's price action and news, not personal financial advice.
They ignore your holdings, risk tolerance, taxes and time horizon. Verify before
acting and consider a licensed advisor.
"""

SCAN_RESULT = {
    "generated_at": "2026-12-14T15:00:00Z",
    "data_fetched_at": "2026-12-14T15:00:00Z",
    "backdrop": {"spy_change_pct": -0.7, "qqq_change_pct": -1.4, "voo_change_pct": -0.7},
    "dropped": [
        {
            "ticker": "MU",
            "change_pct": -4.2,
            "compare_with": "VGT",
            "compare_change_pct": -1.9,
            "driver": "noise",
            "evidence": [],
            "checks": {"moat": True, "health": True, "valuation": True, "competence": True},
            "valuation_numbers": {"forward_pe": 12.0, "peer_median_forward_pe": 28.0},
            "verdict": "BUY",
            "why": "x",
            "what_would_flip_it": "y",
            "counter_risk": "z",
            "confidence": "High",
        }
    ],
    "below_threshold_or_no_verdict": [{"ticker": "XLP", "change_pct": -0.4}],
    "flat_or_up": ["WMT"],
}


def _env_with_scan_dir(scan_dir: Path) -> dict[str, str]:
    import os

    env = dict(os.environ)
    env["MARKETPULSE_SCAN_DIR"] = str(scan_dir)
    return env


def test_check_output_allows_clean_scan(tmp_path: Path) -> None:
    scan_dir = tmp_path / "scans"
    scan_dir.mkdir()
    (scan_dir / "latest.json").write_text(json.dumps(SCAN_RESULT))

    event = {
        "hook_event_name": "Stop",
        "stop_hook_active": False,
        "last_assistant_message": GOOD_ANSWER,
    }
    result = _run(CHECK_OUTPUT, event, env=_env_with_scan_dir(scan_dir))
    assert result.returncode == 0
    assert result.stdout.strip() == ""


def test_check_output_ignores_non_scan_answers() -> None:
    event = {
        "hook_event_name": "Stop",
        "stop_hook_active": False,
        "last_assistant_message": "Sure, here's the weather.",
    }
    result = _run(CHECK_OUTPUT, event)
    assert result.returncode == 0
    assert result.stdout.strip() == ""


def test_check_output_respects_stop_hook_active() -> None:
    bad = GOOD_ANSWER.replace("Counter-risk: Memory prices could fall further.", "")
    event = {"hook_event_name": "Stop", "stop_hook_active": True, "last_assistant_message": bad}
    result = _run(CHECK_OUTPUT, event)
    assert result.returncode == 0
    assert result.stdout.strip() == ""


def test_check_output_blocks_banned_phrase(tmp_path: Path) -> None:
    scan_dir = tmp_path / "scans"
    scan_dir.mkdir()
    (scan_dir / "latest.json").write_text(json.dumps(SCAN_RESULT))

    bad = GOOD_ANSWER.replace(
        "Why: Drop matches the sector move, fundamentals look fine.",
        "Why: This is a guaranteed bargain.",
    )
    event = {"hook_event_name": "Stop", "stop_hook_active": False, "last_assistant_message": bad}
    result = _run(CHECK_OUTPUT, event, env=_env_with_scan_dir(scan_dir))
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["decision"] == "block"
    assert "guaranteed" in payload["reason"]
    assert "bargain" in payload["reason"]


def test_check_output_blocks_buy_without_counter_risk(tmp_path: Path) -> None:
    scan_dir = tmp_path / "scans"
    scan_dir.mkdir()
    (scan_dir / "latest.json").write_text(json.dumps(SCAN_RESULT))

    bad = GOOD_ANSWER.replace(
        "What would flip it: A guidance cut at next earnings.   Counter-risk: Memory prices could fall further.",
        "What would flip it: A guidance cut at next earnings.",
    )
    event = {"hook_event_name": "Stop", "stop_hook_active": False, "last_assistant_message": bad}
    result = _run(CHECK_OUTPUT, event, env=_env_with_scan_dir(scan_dir))
    payload = json.loads(result.stdout)
    assert payload["decision"] == "block"
    assert "MU" in payload["reason"]
    assert "Counter-risk" in payload["reason"]


def test_check_output_blocks_invented_percentage(tmp_path: Path) -> None:
    scan_dir = tmp_path / "scans"
    scan_dir.mkdir()
    (scan_dir / "latest.json").write_text(json.dumps(SCAN_RESULT))

    bad = GOOD_ANSWER.replace("MU [-4.2%] vs VGT [-1.9%]", "MU [-9.9%] vs VGT [-1.9%]")
    event = {"hook_event_name": "Stop", "stop_hook_active": False, "last_assistant_message": bad}
    result = _run(CHECK_OUTPUT, event, env=_env_with_scan_dir(scan_dir))
    payload = json.loads(result.stdout)
    assert payload["decision"] == "block"
    assert "9.9" in payload["reason"]


def test_check_output_blocks_missing_disclaimer(tmp_path: Path) -> None:
    scan_dir = tmp_path / "scans"
    scan_dir.mkdir()
    (scan_dir / "latest.json").write_text(json.dumps(SCAN_RESULT))

    bad = GOOD_ANSWER.split("⚠️")[0]
    event = {"hook_event_name": "Stop", "stop_hook_active": False, "last_assistant_message": bad}
    result = _run(CHECK_OUTPUT, event, env=_env_with_scan_dir(scan_dir))
    payload = json.loads(result.stdout)
    assert payload["decision"] == "block"
    assert "disclaimer" in payload["reason"]


def test_check_output_blocks_when_no_scan_saved(tmp_path: Path) -> None:
    scan_dir = tmp_path / "scans"  # does not exist, nothing written
    event = {
        "hook_event_name": "Stop",
        "stop_hook_active": False,
        "last_assistant_message": GOOD_ANSWER,
    }
    result = _run(CHECK_OUTPUT, event, env=_env_with_scan_dir(scan_dir))
    payload = json.loads(result.stdout)
    assert payload["decision"] == "block"
    assert "no saved scan" in payload["reason"]


def test_check_output_allows_fraction_scaled_percentage(tmp_path: Path) -> None:
    """fcf_yield is stored as a fraction (0.03); a rendered "3%" must still match."""
    scan_dir = tmp_path / "scans"
    scan_dir.mkdir()
    scan = copy.deepcopy(SCAN_RESULT)
    scan["dropped"][0]["valuation_numbers"] = {"fcf_yield": 0.03}
    (scan_dir / "latest.json").write_text(json.dumps(scan))

    answer = GOOD_ANSWER.replace(
        "Why: Drop matches the sector move, fundamentals look fine.",
        "Why: Drop matches the sector move; FCF yield is 3%.",
    )
    event = {"hook_event_name": "Stop", "stop_hook_active": False, "last_assistant_message": answer}
    result = _run(CHECK_OUTPUT, event, env=_env_with_scan_dir(scan_dir))
    assert result.returncode == 0
    assert result.stdout.strip() == ""


@pytest.mark.parametrize(
    "text,blocked",
    [
        ("fell 4.2%", False),
        ("moved -4.2%", False),
        ("rose +4.2%", True),
        ("fell 9.9%", True),
    ],
)
def test_percentage_sign(text: str, blocked: bool, tmp_path: Path) -> None:
    (tmp_path / "latest.json").write_text(json.dumps({"change_pct": -4.2}))
    event = {
        "hook_event_name": "Stop",
        "last_assistant_message": f"WATCHLIST DROP SCAN\nMU {text}\nnot personal financial advice",
    }
    env = {**os.environ, "MARKETPULSE_SCAN_DIR": str(tmp_path)}
    result = _run(CHECK_OUTPUT, event, env)
    assert ("block" in result.stdout) is blocked
