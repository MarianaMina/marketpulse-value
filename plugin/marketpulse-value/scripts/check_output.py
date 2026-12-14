"""Stop hook: refuse a final scan answer that breaks hard rules.

Reads the hook event JSON on stdin (includes the transcript path). Only acts
when the last assistant message contains "WATCHLIST DROP SCAN". Then checks:

1. No banned phrases: guaranteed, sure thing, can't lose, price target,
   stop-loss, soaring, plunging, bargain, must-buy.
2. Every BUY line is followed by a "Counter-risk:" line.
3. Every percentage in the answer appears in the most recent saved
   ScanResult (MARKETPULSE_SCAN_DIR/latest.json) — i.e. no invented numbers.
4. The disclaimer line is present.

On failure, block the stop and return the list of problems so Claude rewrites
the answer. Guard against loops: if the event says a stop hook is already
active, allow the stop.

Phase 6: implement and test. Check the current hooks reference for the
Stop-hook input fields and the JSON output that blocks a stop.
"""

import sys

BANNED = [
    "guaranteed", "sure thing", "can't lose", "price target", "stop-loss",
    "soaring", "plunging", "bargain", "must-buy",
]


def main() -> int:
    # TODO(phase 6)
    return 0


if __name__ == "__main__":
    sys.exit(main())
