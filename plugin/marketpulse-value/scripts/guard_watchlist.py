"""PreToolUse hook: block direct edits to the watchlist config.

Reads the hook event JSON on stdin. If tool_input.file_path's final two
components are config/watchlist.yaml, exit with code 2 and write a short
reason to stderr telling Claude to use the `update_watchlist` MCP tool
instead. Otherwise exit 0.

Exit 2 is the documented PreToolUse blocking mechanism: Claude Code denies
the tool call and feeds stderr back to Claude as the reason.
"""

import json
import sys
from pathlib import PurePath
from typing import Any


def _blocks(file_path: str) -> bool:
    path = PurePath(file_path.replace("\\", "/"))
    return path.name == "watchlist.yaml" and path.parent.name == "config"


def main() -> int:
    try:
        event: dict[str, Any] = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0

    tool_input = event.get("tool_input") or {}
    file_path = tool_input.get("file_path")
    if not file_path or not _blocks(str(file_path)):
        return 0

    print(
        "Blocked: config/watchlist.yaml must only be changed through the "
        "`update_watchlist` MCP tool, not a direct file edit.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
