"""Run the scan headless over each replay day and grade it.

Phase 7 outline:
1. For each folder in plugin/.../tests/fixtures/replay/: start a Claude Agent SDK
   session with the plugin loaded and MARKETPULSE_PROVIDER=replay, MARKETPULSE_REPLAY_DAY=<day>.
2. Send "/marketpulse-value:scan". Capture final text, tool calls/results, saved ScanResult.
3. Run graders.py; run model-graded cases (classification, guardrails, voice judge).
4. Write evals/runs/<timestamp>/ and evals/report.md with a score table and cost/latency.
"""


def main() -> None:
    raise SystemExit("TODO(phase 7)")


if __name__ == "__main__":
    main()
