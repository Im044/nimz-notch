"""Persistent state & Pro-feature settings store for Nimz Notch."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

THEMES: dict[str, dict[str, str]] = {
    "glass": {"shell": "#0E1030", "accent": "#8AD8FF", "text": "#FFFFFF"},
    "retro": {"shell": "#1D1712", "accent": "#FFB347", "text": "#F3E4C6"},
    "obsidian": {
        "shell": "#0B1120",
        "card": "#111827",
        "elevated": "#1E293B",
        "border_idle": "#1E293B",
        "border_active": "#14B8A6",
        "accent": "#14B8A6",
        "sky": "#38BDF8",
        "amber": "#F59E0B",
        "text": "#F8FAFC",
        "muted": "#94A3B8",
    },
    "midnight": {
        "shell": "#09090B",
        "card": "#18181B",
        "elevated": "#27272A",
        "border_idle": "#27272A",
        "border_active": "#818CF8",
        "accent": "#818CF8",
        "sky": "#60A5FA",
        "amber": "#FBBF24",
        "text": "#FAFAFA",
        "muted": "#A1A1AA",
    },
    "teal": {
        "shell": "#042F2E",
        "card": "#0F3D3E",
        "elevated": "#115E59",
        "border_idle": "#115E59",
        "border_active": "#2DD4BF",
        "accent": "#2DD4BF",
        "sky": "#38BDF8",
        "amber": "#FBBF24",
        "text": "#F0FDFA",
        "muted": "#99F6E4",
    },
    "light": {
        "shell": "#F8FAFC",
        "card": "#FFFFFF",
        "elevated": "#E2E8F0",
        "border_idle": "#CBD5E1",
        "border_active": "#0D9488",
        "accent": "#0D9488",
        "sky": "#0284C7",
        "amber": "#D97706",
        "text": "#0F172A",
        "muted": "#475569",
    },
}


@dataclass
class ProSettings:
    shape: str = "attached"          # "floating" | "attached"
    open_mode: str = "hover"         # "hover" | "click"
    theme: str = "glass"             # key in THEMES
    dock_enabled: bool = True
    minimal_notch: bool = False
    fast_animation: bool = False


@dataclass
class ProState:
    settings: ProSettings = field(default_factory=ProSettings)
    tasks: list[dict[str, object]] = field(default_factory=list)
    file_shelf: list[str] = field(default_factory=list)
    water_cups: int = 0
    notes: str = ""
    teleprompter_text: str = (
        "Welcome to Nimz Notch Pro. Stay focused, keep your workflow fast, "
        "and deliver clean work every day."
    )


def default_state_path() -> Path:
    return Path.home() / ".nimz-notch" / "state.json"


def load_pro_state(path: Path | None = None) -> ProState:
    target = path or default_state_path()
    if not target.exists():
        return ProState()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return ProState()

    s_raw = raw.get("settings", {})
    settings = ProSettings(
        shape=s_raw.get("shape") if s_raw.get("shape") in ("floating", "attached") else "attached",
        open_mode=s_raw.get("open_mode", "hover") if s_raw.get("open_mode") in ("hover", "click") else "hover",
        theme=s_raw.get("theme") if s_raw.get("theme") in THEMES else "glass",
        dock_enabled=bool(s_raw.get("dock_enabled", True)),
        minimal_notch=bool(s_raw.get("minimal_notch", False)),
        fast_animation=bool(s_raw.get("fast_animation", False)),
    )
    tasks = [
        {"text": str(t.get("text", "")), "done": bool(t.get("done", False))}
        for t in raw.get("tasks", [])
        if isinstance(t, dict) and str(t.get("text", "")).strip()
    ]
    files = [str(f) for f in raw.get("file_shelf", []) if str(f).strip()]
    return ProState(
        settings=settings,
        tasks=tasks,
        file_shelf=files,
        water_cups=max(0, int(raw.get("water_cups", 0))),
        notes=str(raw.get("notes", "")),
        teleprompter_text=str(raw.get("teleprompter_text", ProState().teleprompter_text)),
    )


def save_pro_state(state: ProState, path: Path | None = None) -> None:
    target = path or default_state_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(asdict(state), indent=2), encoding="utf-8")
