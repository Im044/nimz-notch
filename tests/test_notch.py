"""Unit tests for Nimz Notch Pro."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.clipboard_shelf import ClipboardShelf
from src.config import load_config
from src.focus_timer import FocusTimer
from src.pro_state import ProSettings, ProState, load_pro_state, save_pro_state
from src.telemetry import get_snapshot
from src.winui import scale_px


class TestNotchCore(unittest.TestCase):
    def test_config_defaults_and_bounds(self) -> None:
        cfg = load_config({})
        self.assertEqual(cfg.collapsed_width, 268)
        self.assertEqual(cfg.collapsed_height, 36)
        self.assertEqual(cfg.expanded_width, 480)
        self.assertEqual(cfg.expanded_height, 300)
        self.assertEqual(cfg.clipboard_limit, 6)
        self.assertEqual(cfg.pomodoro_minutes, 25)
        self.assertEqual(cfg.break_minutes, 5)
        self.assertEqual(cfg.animation_ms, 220)

    def test_clipboard_shelf_deduplicates_and_caps_limit(self) -> None:
        shelf = ClipboardShelf(limit=3)
        shelf.add("first")
        shelf.add("second")
        shelf.add("third")
        shelf.add("first")
        self.assertEqual(shelf.items(), ["first", "third", "second"])

        shelf.add("fourth")
        self.assertEqual(shelf.items(), ["fourth", "first", "third"])

    def test_telemetry_snapshot_returns_valid_metrics(self) -> None:
        snap = get_snapshot()
        self.assertGreater(snap.disk_free_gb, 0.0)
        self.assertRegex(snap.time_str, r"^\d{2}:\d{2}:\d{2}$")

    def test_focus_timer_lifecycle(self) -> None:
        timer = FocusTimer(focus_minutes=1, break_minutes=1)
        self.assertEqual(timer.formatted(), "01:00")
        self.assertFalse(timer.running)

        timer.toggle()
        self.assertTrue(timer.running)
        self.assertFalse(timer.tick())
        self.assertEqual(timer.formatted(), "00:59")

        timer.remaining_seconds = 1
        self.assertTrue(timer.tick())
        self.assertFalse(timer.running)
        self.assertEqual(timer.formatted(), "00:00")

        timer.reset()
        self.assertEqual(timer.formatted(), "01:00")

    def test_focus_timer_reports_remaining_fraction(self) -> None:
        timer = FocusTimer(focus_minutes=25, break_minutes=5)
        self.assertEqual(timer.fraction_left(), 1.0)
        timer.set_preset(1, "Focus")
        timer.toggle()
        for _ in range(30):
            timer.tick()
        self.assertEqual(timer.fraction_left(), 0.5)
        timer.reset()
        self.assertEqual(timer.fraction_left(), 1.0)

    def test_new_styles_and_notes_are_saved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            for theme in ("glass", "retro"):
                save_pro_state(ProState(settings=ProSettings(theme=theme), notes="call Sam"), path)
                loaded = load_pro_state(path)
                self.assertEqual(loaded.settings.theme, theme)
                self.assertEqual(loaded.notes, "call Sam")

    def test_new_installs_start_with_glass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            self.assertEqual(load_pro_state(path).settings.theme, "glass")
            path.write_text('{"settings": {"theme": "nope"}}', encoding="utf-8")
            self.assertEqual(load_pro_state(path).settings.theme, "glass")

    def test_sizes_grow_with_screen_scaling(self) -> None:
        self.assertEqual(scale_px(640, 96), 640)
        self.assertEqual(scale_px(640, 144), 960)
        self.assertEqual(scale_px(260, 120), 325)

    def test_pro_state_persistence_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            state = ProState(
                settings=ProSettings(
                    shape="attached",
                    open_mode="click",
                    theme="midnight",
                    dock_enabled=False,
                    minimal_notch=True,
                    fast_animation=True,
                ),
                tasks=[{"text": "Ship v3.0.0", "done": True}],
                file_shelf=["C:/example/notes.txt"],
                water_cups=4,
                teleprompter_text="Hello world",
            )
            save_pro_state(state, state_path)
            loaded = load_pro_state(state_path)
            self.assertEqual(loaded.settings.shape, "attached")
            self.assertEqual(loaded.settings.open_mode, "click")
            self.assertEqual(loaded.settings.theme, "midnight")
            self.assertFalse(loaded.settings.dock_enabled)
            self.assertTrue(loaded.settings.minimal_notch)
            self.assertEqual(loaded.water_cups, 4)
            self.assertEqual(loaded.tasks[0]["text"], "Ship v3.0.0")
            self.assertEqual(loaded.file_shelf, ["C:/example/notes.txt"])


if __name__ == "__main__":
    unittest.main()
