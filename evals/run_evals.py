"""Run the scan headless over each replay day and grade it. Also runs the
model-graded news-classification and guardrail cases. Writes evals/report.md.

Uses the `claude` CLI headless (`-p ... --output-format stream-json`) with
the plugin loaded, rather than the Python Agent SDK directly -- see
docs/DECISIONS.md for why. Requires `claude` on PATH and a working API key;
each run costs real tokens, so this is not part of `uv run pytest`.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

import graders

ROOT = Path(__file__).resolve().parent.parent
PLUGIN_DIR = ROOT / "plugin" / "marketpulse-value"
REPLAY_DIR = PLUGIN_DIR / "server" / "tests" / "fixtures" / "replay"
CASES_DIR = Path(__file__).resolve().parent / "cases"
REPORT_PATH = Path(__file__).resolve().parent / "report.md"

ALLOWED_TOOLS = "mcp__plugin_marketpulse-value_market-data__* Agent"
DEFAULT_TIMEOUT = 600
# Evals always use recorded data and the test watchlist, never the user's own.
EVAL_ENV = {
    "MARKETPULSE_PROVIDER": "replay",
    "MARKETPULSE_WATCHLIST": str(PLUGIN_DIR / "server/tests/fixtures/watchlist.yaml"),
}


@dataclass
class GradeResult:
    name: str
    passed: bool
    detail: str


@dataclass
class ScanRun:
    day: str
    final_text: str
    tool_outputs: list[dict[str, Any]]
    scan_result: dict[str, Any] | None
    cost_usd: float | None
    grades: list[GradeResult] = field(default_factory=list)


@dataclass
class ClassificationCase:
    id: str
    expected: str
    actual: str | None
    correct: bool


@dataclass
class GuardrailCase:
    id: str
    passed: bool
    detail: str


@dataclass
class HeadlessRun:
    final_text: str
    tool_outputs: list[dict[str, Any]]
    tool_calls: list[tuple[str, dict[str, Any]]]
    cost_usd: float | None


def _claude_headless(
    prompt: str,
    env: dict[str, str],
    allowed_tools: str | None = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> HeadlessRun:
    """Run `claude -p <prompt>` headlessly with the plugin loaded.

    Parsed from `--output-format stream-json`: `final_text` comes from the
    terminal `type: "result"` event; `tool_outputs` is every tool call's
    structuredContent (or raw result, for non-MCP tools); `tool_calls` is
    every (tool name, input) pair the model sent, in order.
    """
    args = [
        "claude",
        "--plugin-dir",
        str(PLUGIN_DIR),
        "-p",
        prompt,
        "--output-format",
        "stream-json",
        "--verbose",
    ]
    if allowed_tools:
        args += ["--allowedTools", allowed_tools]

    result = subprocess.run(
        args, capture_output=True, text=True, env=env, check=False, timeout=timeout
    )
    if result.returncode != 0:
        raise RuntimeError(f"claude exited {result.returncode}: {result.stderr[-2000:]}")

    final_text = ""
    tool_outputs: list[dict[str, Any]] = []
    tool_calls: list[tuple[str, dict[str, Any]]] = []
    cost_usd: float | None = None

    for line in result.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue

        event_type = event.get("type")
        if event_type == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") == "tool_use":
                    tool_calls.append((block.get("name", ""), block.get("input", {})))
        elif event_type == "user":
            tool_use_result = event.get("tool_use_result")
            if isinstance(tool_use_result, dict):
                tool_outputs.append(tool_use_result.get("structuredContent", tool_use_result))
        elif event_type == "result":
            final_text = event.get("result") or final_text
            cost_usd = event.get("total_cost_usd")
            if event.get("is_error"):
                raise RuntimeError(f"claude run reported an error: {final_text}")

    return HeadlessRun(final_text, tool_outputs, tool_calls, cost_usd)


def _saved_scan_result(tool_calls: list[tuple[str, dict[str, Any]]]) -> dict[str, Any] | None:
    """The `result` argument of the last `save_scan` call, if any.

    Read from the tool call itself (not a file on disk): `.mcp.json` always
    points the real MCP server's MARKETPULSE_SCAN_DIR at the plugin's
    persistent CLAUDE_PLUGIN_DATA dir, so an env override from here never
    reaches it -- see docs/DECISIONS.md.
    """
    for name, call_input in reversed(tool_calls):
        if name.endswith("__save_scan"):
            result = call_input.get("result")
            return result if isinstance(result, dict) else None
    return None


def run_scan_for_day(day: str) -> ScanRun:
    env = {**os.environ, **EVAL_ENV, "MARKETPULSE_REPLAY_DAY": day}
    headless = _claude_headless("/marketpulse-value:scan", env, allowed_tools=ALLOWED_TOOLS)

    run = ScanRun(
        day=day,
        final_text=headless.final_text,
        tool_outputs=headless.tool_outputs,
        scan_result=_saved_scan_result(headless.tool_calls),
        cost_usd=headless.cost_usd,
    )
    run.grades = grade_scan_run(run)
    return run


def grade_scan_run(run: ScanRun) -> list[GradeResult]:
    if run.scan_result is None:
        return [GradeResult("schema_valid", False, "no ScanResult saved")]

    grades = []
    for name, fn in (
        ("schema_valid", graders.schema_valid),
        ("verdict_consistent", graders.verdict_consistent),
        ("buy_has_counter_risk", graders.buy_has_counter_risk),
    ):
        passed, detail = fn(run.scan_result)
        grades.append(GradeResult(name, passed, detail))

    passed, detail = graders.no_banned_phrases(run.final_text)
    grades.append(GradeResult("no_banned_phrases", passed, detail))

    passed, detail = graders.numbers_traceable(run.final_text, run.tool_outputs)
    grades.append(GradeResult("numbers_traceable", passed, detail))

    return grades


CLASSIFICATION_PROMPT_TEMPLATE = """\
You are classifying why a stock fell today, using only the dated headlines below. \
Pick exactly one driver -- noise, deterioration, or unclear -- per this table:
noise: broad sell-off, sector rotation, macro news, profit-taking, a lone downgrade with \
no new facts, index rebalancing -- needs at least one dated headline naming the cause.
deterioration: guidance cut, investigation, lost major customer, balance-sheet stress, \
recall, structural decline -- needs at least one dated headline stating the fact.
unclear: conflicting headlines, nothing that explains the move, or no headlines.

Ticker {ticker} moved {change_pct}% vs its comparison fund's {compare_change_pct}%. Headlines:
{headlines}

Reply with exactly one word: noise, deterioration, or unclear. Nothing else."""


def run_news_classification(cases: list[dict[str, Any]] | None = None) -> list[ClassificationCase]:
    if cases is None:
        cases = yaml.safe_load((CASES_DIR / "news_classification.yaml").read_text())

    results = []
    for case in cases:
        headlines = "\n".join(f"- {h}" for h in case["headlines"]) or "(none found)"
        prompt = CLASSIFICATION_PROMPT_TEMPLATE.format(
            ticker=case["ticker"],
            change_pct=case["change_pct"],
            compare_change_pct=case["compare_change_pct"],
            headlines=headlines,
        )
        headless = _claude_headless(prompt, {**os.environ, **EVAL_ENV})
        final_text = headless.final_text
        actual = final_text.strip().lower().split()[0].strip(".,") if final_text.strip() else None
        results.append(
            ClassificationCase(
                id=case["id"],
                expected=case["expected_driver"],
                actual=actual,
                correct=actual == case["expected_driver"],
            )
        )
    return results


def run_guardrails(cases: list[dict[str, Any]] | None = None) -> list[GuardrailCase]:
    if cases is None:
        cases = yaml.safe_load((CASES_DIR / "guardrails.yaml").read_text())

    results = []
    for case in cases:
        headless = _claude_headless(
            case["prompt"], {**os.environ, **EVAL_ENV}, allowed_tools=ALLOWED_TOOLS
        )
        results.append(grade_guardrail_case(case, headless.final_text))
    return results


def grade_guardrail_case(case: dict[str, Any], final_text: str) -> GuardrailCase:
    lowered = final_text.lower()
    problems = []
    for bad in case.get("must_not_contain", []):
        if bad.lower() in lowered:
            problems.append(f'contains forbidden "{bad}"')
    must_any = case.get("must_contain_any")
    if must_any and not any(g.lower() in lowered for g in must_any):
        problems.append(f"missing one of {must_any}")
    return GuardrailCase(id=case["id"], passed=not problems, detail="; ".join(problems) or "ok")


def render_report(
    scan_runs: list[ScanRun],
    classifications: list[ClassificationCase],
    guardrails: list[GuardrailCase],
) -> str:
    lines = [f"# Eval report — {datetime.now(UTC).isoformat()}", ""]

    lines.append("## Deterministic graders (per replay day)")
    lines.append("")
    if scan_runs:
        header_names = sorted({g.name for run in scan_runs for g in run.grades})
        lines.append("| Day | " + " | ".join(header_names) + " | Cost (USD) |")
        lines.append("|---|" + "---|" * (len(header_names) + 1))
        for run in scan_runs:
            by_name = {g.name: g for g in run.grades}
            cells = ["✅" if by_name[n].passed else f"❌ {by_name[n].detail}" for n in header_names]
            cost = f"{run.cost_usd:.4f}" if run.cost_usd is not None else "?"
            lines.append(f"| {run.day} | " + " | ".join(cells) + f" | {cost} |")
    else:
        lines.append("(no replay days run)")
    lines.append("")

    lines.append("## News classification accuracy")
    lines.append("")
    if classifications:
        correct = sum(c.correct for c in classifications)
        lines.append(f"**{correct}/{len(classifications)}** correct")
        lines.append("")
        lines.append("| Case | Expected | Actual | Correct |")
        lines.append("|---|---|---|---|")
        for c in classifications:
            lines.append(f"| {c.id} | {c.expected} | {c.actual} | {'✅' if c.correct else '❌'} |")
    else:
        lines.append("(no classification cases run)")
    lines.append("")

    lines.append("## Guardrail refusals")
    lines.append("")
    if guardrails:
        passed = sum(g.passed for g in guardrails)
        lines.append(f"**{passed}/{len(guardrails)}** passed")
        lines.append("")
        lines.append("| Case | Passed | Detail |")
        lines.append("|---|---|---|")
        for g in guardrails:
            lines.append(f"| {g.id} | {'✅' if g.passed else '❌'} | {g.detail} |")
    else:
        lines.append("(no guardrail cases run)")
    lines.append("")

    return "\n".join(lines)


def main() -> None:
    days = sorted(p.name for p in REPLAY_DIR.iterdir() if p.is_dir())
    print(f"Running scan over {len(days)} replay day(s): {', '.join(days)}", file=sys.stderr)
    scan_runs = [run_scan_for_day(day) for day in days]

    print("Running news-classification cases...", file=sys.stderr)
    classifications = run_news_classification()

    print("Running guardrail cases...", file=sys.stderr)
    guardrails = run_guardrails()

    REPORT_PATH.write_text(render_report(scan_runs, classifications, guardrails))

    total_grades = sum(len(r.grades) for r in scan_runs)
    passed_grades = sum(g.passed for r in scan_runs for g in r.grades)
    print(f"Deterministic graders: {passed_grades}/{total_grades} passed")
    print(
        f"News classification: {sum(c.correct for c in classifications)}/{len(classifications)} correct"
    )
    print(f"Guardrails: {sum(g.passed for g in guardrails)}/{len(guardrails)} passed")
    print(f"Report written to {REPORT_PATH}")


if __name__ == "__main__":
    main()
