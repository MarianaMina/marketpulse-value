"""Load and save config/watchlist.yaml. `update_watchlist` is the only writer."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

CONFIG_PATH = Path(__file__).resolve().parent / "config" / "watchlist.yaml"


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    data: dict[str, Any] = yaml.safe_load(path.read_text())
    return data


def save_config(config: dict[str, Any], path: Path = CONFIG_PATH) -> None:
    path.write_text(yaml.safe_dump(config, sort_keys=False))
