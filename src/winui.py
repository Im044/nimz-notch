"""Small Windows helpers shared by the notch, dock and settings windows."""

from __future__ import annotations

import ctypes
import logging
import platform
from pathlib import Path


def scale_px(value: int, dpi: int) -> int:
    """Convert a CSS pixel size to screen pixels at the given DPI."""
    return round(value * (dpi or 96) / 96)


def window_dpi(hwnd: int) -> int:
    if platform.system() != "Windows":
        return 96
    return int(ctypes.windll.user32.GetDpiForWindow(ctypes.c_void_p(hwnd))) or 96


def log_errors_to_file() -> Path:
    """pythonw has no console, so keep errors in ~/.nimz-notch/error.log."""
    target = Path.home() / ".nimz-notch" / "error.log"
    target.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(target, encoding="utf-8", delay=True)
    handler.setLevel(logging.ERROR)
    handler.setFormatter(logging.Formatter("%(asctime)s %(name)s %(message)s"))
    for name in ("", "pywebview"):
        logging.getLogger(name).addHandler(handler)
    return target
