"""PreToolUse hook: block direct edits to the watchlist config.

Reads the hook event JSON on stdin. If tool_input.file_path ends with
`config/watchlist.yaml`, exit with code 2 and write a short reason to stderr
telling Claude to use the `update_watchlist` MCP tool instead. Otherwise exit 0.

Phase 6: implement and add tests in server/tests/test_hooks.py
(feed sample JSON on stdin, assert exit code and stderr).
Check the current hooks reference for the exact input fields and exit-code rules.
"""

import sys


def main() -> int:
    # TODO(phase 6)
    return 0


if __name__ == "__main__":
    sys.exit(main())
