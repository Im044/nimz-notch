"""Unit tests for Nimz Notch."""

from __future__ import annotations

import unittest

from src.clipboard_shelf import ClipboardShelf
from src.config import load_config
from src.telemetry import get_snapshot


class TestNotchCore(unittest.TestCase):
    def test_config_defaults_and_bounds(self) -> None:
        cfg = load_config({})
        self.assertEqual(cfg.collapsed_width, 240)
        self.assertEqual(cfg.expanded_width, 460)
        self.assertEqual(cfg.clipboard_limit, 6)

    def test_clipboard_shelf_deduplicates_and_caps_limit(self) -> None:
        shelf = ClipboardShelf(limit=3)
        shelf.add("first")
        shelf.add("second")
        shelf.add("third")
        shelf.add("first")  # moves to top without duplicating
        self.assertEqual(shelf.items(), ["first", "third", "second"])

        shelf.add("fourth")
        self.assertEqual(shelf.items(), ["fourth", "first", "third"])

    def test_telemetry_snapshot_returns_valid_metrics(self) -> None:
        snap = get_snapshot()
        self.assertGreater(snap.disk_free_gb, 0.0)
        self.assertRegex(snap.time_str, r"^\d{2}:\d{2}:\d{2}$")


if __name__ == "__main__":
    unittest.main()
