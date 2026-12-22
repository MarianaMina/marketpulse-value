"""Load and save the watchlist. `update_watchlist` is the only writer.

The package ships a starter list (CONFIG_PATH). A user's own list lives outside the
package, so that updating or reinstalling the plugin keeps it.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

CONFIG_PATH = Path(__file__).resolve().parent / "config" / "watchlist.yaml"


def user_path(default: Path = CONFIG_PATH) -> Path:
    """MARKETPULSE_WATCHLIST, else config/watchlist.yaml under MARKETPULSE_DATA_DIR,
    else `default` (running from a source checkout)."""
    explicit = os.environ.get("MARKETPULSE_WATCHLIST", "")
    # An unexpanded "${...}" from .mcp.json means the variable was not set.
    if explicit and not explicit.startswith("${"):
        return Path(explicit)
    if data_dir := os.environ.get("MARKETPULSE_DATA_DIR"):
        return Path(data_dir) / "config" / "watchlist.yaml"
    return default


def load_user_config(default: Path = CONFIG_PATH) -> dict[str, Any]:
    """The user's list, or the starter list until they make a first change."""
    path = user_path(default)
    return load_config(path if path.exists() else default)


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load(path.read_text())
    return data


def save_config(config: dict[str, Any], path: Path = CONFIG_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(config, sort_keys=False))
