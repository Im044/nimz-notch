"""Standalone single-window Aya-style Settings app for Nimz Notch."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import webview

from src.pro_state import load_pro_state, save_pro_state

_WEB_DIR = Path(__file__).resolve().parent / "web_ui"


class SettingsAPI:
    def update_setting(self, key: str, value: object) -> None:
        state = load_pro_state()
        if hasattr(state.settings, key):
            setattr(state.settings, key, value)
            save_pro_state(state)


def main() -> None:
    api = SettingsAPI()
    win = webview.create_window(
        "Nimz Notch — Settings",
        url=str(_WEB_DIR / "settings.html"),
        js_api=api,
        width=760,
        height=540,
        resizable=False,
        on_top=True,
        background_color="#111318",
    )

    def _on_loaded() -> None:
        state = load_pro_state()
        win.evaluate_js(f"window.loadSettings({json.dumps(asdict(state.settings))})")

    win.events.loaded += _on_loaded
    webview.start(gui="edgechromium")


if __name__ == "__main__":
    main()
