"""Configuration loader for Nimz Notch."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class NotchConfig:
    collapsed_width: int
    collapsed_height: int
    expanded_width: int
    expanded_height: int
    clipboard_limit: int


def load_config(env: dict[str, str] | None = None) -> NotchConfig:
    source = env if env is not None else os.environ
    return NotchConfig(
        collapsed_width=max(160, int(source.get("NOTCH_WIDTH_COLLAPSED", "240"))),
        collapsed_height=max(28, int(source.get("NOTCH_HEIGHT_COLLAPSED", "34"))),
        expanded_width=max(320, int(source.get("NOTCH_WIDTH_EXPANDED", "460"))),
        expanded_height=max(160, int(source.get("NOTCH_HEIGHT_EXPANDED", "230"))),
        clipboard_limit=max(1, int(source.get("CLIPBOARD_HISTORY_LIMIT", "6"))),
    )
