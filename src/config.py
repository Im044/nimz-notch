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
    pomodoro_minutes: int
    break_minutes: int
    animation_ms: int


def load_config(env: dict[str, str] | None = None) -> NotchConfig:
    source = env if env is not None else os.environ
    return NotchConfig(
        collapsed_width=max(180, int(source.get("NOTCH_WIDTH_COLLAPSED", "268"))),
        collapsed_height=max(30, int(source.get("NOTCH_HEIGHT_COLLAPSED", "36"))),
        expanded_width=max(360, int(source.get("NOTCH_WIDTH_EXPANDED", "480"))),
        expanded_height=max(220, int(source.get("NOTCH_HEIGHT_EXPANDED", "300"))),
        clipboard_limit=max(1, int(source.get("CLIPBOARD_HISTORY_LIMIT", "6"))),
        pomodoro_minutes=max(1, int(source.get("POMODORO_MINUTES", "25"))),
        break_minutes=max(1, int(source.get("BREAK_MINUTES", "5"))),
        animation_ms=max(0, int(source.get("NOTCH_ANIMATION_MS", "220"))),
    )
