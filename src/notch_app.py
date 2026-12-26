"""Nimz Notch v4.0.0 — Single-window Edge WebView2 Dynamic Island with native WinForms capsule clipping."""

from __future__ import annotations

import ctypes
import os
import platform
import subprocess
import sys
import time
import webbrowser
from dataclasses import asdict
from pathlib import Path

import webview

from src.clipboard_shelf import ClipboardShelf
from src.config import load_config
from src.focus_timer import FocusTimer
from src.media_controls import (
    lock_screen,
    media_next,
    media_play_pause,
    media_prev,
    open_github_profile,
    open_powershell,
    volume_down,
    volume_mute,
    volume_up,
)
from src.pro_state import THEMES, ProState, load_pro_state, save_pro_state
from src.telemetry import get_snapshot
from src.winui import log_errors_to_file, scale_px, window_dpi

_WEB_DIR = Path(__file__).resolve().parent / "web_ui"
_ROOT_DIR = Path(__file__).resolve().parent.parent


def _apply_native_capsule(
    win: webview.Window, w: int, h: int, radius: int, flat_top: bool = False
) -> None:
    if platform.system() != "Windows":
        return
    import clr
    clr.AddReference("System.Drawing")
    clr.AddReference("System.Windows.Forms")
    from System import Action
    from System.Drawing import Point, Size
    from System.Windows.Forms import Screen

    native = win.native
    if native is None:
        return

    def _update() -> None:
        bounds = Screen.PrimaryScreen.Bounds
        dpi = window_dpi(native.Handle.ToInt64())
        pw, ph = scale_px(w, dpi), scale_px(h, dpi)
        x = max(0, (bounds.Width - pw) // 2)
        y = 0 if flat_top else scale_px(8, dpi)
        native.MinimumSize = Size(10, 10)
        native.Size = Size(pw, ph)
        native.Location = Point(x, y)
        hwnd = native.Handle.ToInt64()
        gdi32 = ctypes.windll.gdi32
        user32 = ctypes.windll.user32
        pw, ph = native.Width, native.Height
        r = scale_px(radius, dpi)
        d = r * 2
        if flat_top:
            rgn = gdi32.CreateRoundRectRgn(0, -r, pw + 1, ph + 1, d, d)
            clip = gdi32.CreateRectRgn(0, 0, pw + 1, ph + 1)
            gdi32.CombineRgn(rgn, rgn, clip, 1)
            gdi32.DeleteObject(clip)
        else:
            rgn = gdi32.CreateRoundRectRgn(0, 0, pw + 1, ph + 1, d, d)
        user32.SetWindowRgn(hwnd, rgn, True)

    if native.InvokeRequired:
        native.Invoke(Action(_update))
    else:
        _update()


def _get_clipboard_text() -> str:
    if platform.system() != "Windows":
        return ""
    user32 = ctypes.WinDLL("user32")
    kernel32 = ctypes.WinDLL("kernel32")
    # Handles are pointer sized; without these types they are cut to 32 bits.
    user32.OpenClipboard.argtypes = [ctypes.c_void_p]
    user32.GetClipboardData.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    if not user32.OpenClipboard(None):
        return ""
    try:
        handle = user32.GetClipboardData(13)  # CF_UNICODETEXT
        ptr = kernel32.GlobalLock(handle) if handle else None
        if not ptr:
            return ""
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def _set_clipboard_text(text: str) -> None:
    if platform.system() != "Windows":
        return
    user32 = ctypes.WinDLL("user32")
    kernel32 = ctypes.WinDLL("kernel32")
    user32.OpenClipboard.argtypes = [ctypes.c_void_p]
    user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
    user32.SetClipboardData.restype = ctypes.c_void_p
    kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalFree.argtypes = [ctypes.c_void_p]
    data = ctypes.create_unicode_buffer(text)
    if not user32.OpenClipboard(None):
        return
    try:
        user32.EmptyClipboard()
        handle = kernel32.GlobalAlloc(0x0002, ctypes.sizeof(data))  # GMEM_MOVEABLE
        ptr = kernel32.GlobalLock(handle) if handle else None
        if not ptr:
            return
        ctypes.memmove(ptr, data, ctypes.sizeof(data))
        kernel32.GlobalUnlock(handle)
        if not user32.SetClipboardData(13, handle):  # Windows owns it on success
            kernel32.GlobalFree(handle)
    finally:
        user32.CloseClipboard()


class NotchAPI:
    def __init__(self) -> None:
        self._cfg = load_config()
        self._state: ProState = load_pro_state()
        self._shelf = ClipboardShelf(limit=self._cfg.clipboard_limit)
        self._timer = FocusTimer(
            focus_minutes=self._cfg.pomodoro_minutes,
            break_minutes=self._cfg.break_minutes,
        )
        self._expanded = False
        self._last_clip = ""
        self._applied: tuple[object, ...] | None = None
        self._last_tick_ts = time.monotonic()
        self._notch_win: webview.Window | None = None
        self._dock_proc: subprocess.Popen[bytes] | None = None

    def _notch_dimensions(self, expanded: bool) -> tuple[int, int]:
        if expanded:
            return 640, 260
        w = 210 if self._state.settings.minimal_notch else 260
        return w, 40

    def _apply_notch_bounds(self, expanded: bool) -> None:
        if self._notch_win is None:
            return
        w, h = self._notch_dimensions(expanded)
        radius = 24 if expanded else 20
        _apply_native_capsule(
            self._notch_win, w, h, radius,
            flat_top=(self._state.settings.shape == "attached"),
        )

    def set_expanded(self, val: bool) -> None:
        self._expanded = bool(val)
        self._apply_notch_bounds(self._expanded)

    def get_state(self) -> dict[str, object]:
        now = time.monotonic()
        if now - self._last_tick_ts >= 0.95:
            self._last_tick_ts = now
            self._state = load_pro_state()
            self._timer.tick()
            clip = _get_clipboard_text()
            if clip and clip != self._last_clip:
                self._last_clip = clip
                self._shelf.add(clip)
            self._apply_setting_changes()
        snap = get_snapshot()
        return {
            "settings": asdict(self._state.settings),
            "snap": asdict(snap),
            "timer": {
                "formatted": self._timer.formatted(),
                "running": self._timer.running,
                "mode": self._timer.mode,
                "fraction_left": self._timer.fraction_left(),
            },
            "water_cups": self._state.water_cups,
            "tasks": self._state.tasks,
            "files": self._state.file_shelf,
            "clipboard": self._shelf.items(),
            "teleprompter_text": self._state.teleprompter_text,
            "notes": self._state.notes,
        }

    def _apply_setting_changes(self) -> None:
        """Resize the notch and start or stop the dock when settings change."""
        s = self._state.settings
        current = (s.shape, s.minimal_notch, s.dock_enabled)
        if current == self._applied:
            return
        self._applied = current
        self._apply_notch_bounds(self._expanded)
        self.sync_dock()

    def media_action(self, act: str) -> None:
        if act == "play_pause":
            media_play_pause()
        elif act == "next":
            media_next()
        elif act == "prev":
            media_prev()

    def volume_action(self, act: str) -> None:
        if act == "up":
            volume_up()
        elif act == "down":
            volume_down()
        elif act == "mute":
            volume_mute()

    def focus_action(self, act: str) -> dict[str, object]:
        if act == "toggle":
            self._timer.toggle()
        elif act == "reset":
            self._timer.reset()
        elif act == "preset_25":
            self._timer.set_preset(25, "Focus")
        elif act == "preset_15":
            self._timer.set_preset(15, "Focus")
        elif act == "preset_5":
            self._timer.set_preset(5, "Break")
        return self.get_state()

    def water_action(self, act: str) -> dict[str, object]:
        if act == "add":
            self._state.water_cups += 1
        elif act == "reset":
            self._state.water_cups = 0
        save_pro_state(self._state)
        return self.get_state()

    def task_action(self, act: str, arg: object = None) -> dict[str, object]:
        if act == "add" and isinstance(arg, str) and arg.strip():
            self._state.tasks.append({"text": arg.strip(), "done": False})
        elif act == "toggle" and isinstance(arg, int) and 0 <= arg < len(self._state.tasks):
            self._state.tasks[arg]["done"] = not bool(self._state.tasks[arg]["done"])
        elif act == "clear_done":
            self._state.tasks = [t for t in self._state.tasks if not t.get("done")]
        save_pro_state(self._state)
        return self.get_state()

    def shelf_action(self, act: str, arg: str = "") -> dict[str, object]:
        if act == "add_file" and self._notch_win is not None:
            chosen = self._notch_win.create_file_dialog(webview.OPEN_DIALOG)
            if chosen:
                path = chosen[0]
                if path not in self._state.file_shelf:
                    self._state.file_shelf.insert(0, path)
                    self._state.file_shelf = self._state.file_shelf[:8]
                    save_pro_state(self._state)
        elif act == "open_file" and arg and Path(arg).exists() and platform.system() == "Windows":
            os.startfile(arg)
        return self.get_state()

    def clipboard_copy(self, text: str) -> None:
        self._last_clip = text
        _set_clipboard_text(text)

    def save_prompter(self, text: str) -> None:
        self._state.teleprompter_text = text
        save_pro_state(self._state)

    def save_notes(self, text: str) -> None:
        self._state.notes = text
        save_pro_state(self._state)

    def next_style(self) -> dict[str, object]:
        names = list(THEMES)
        current = names.index(self._state.settings.theme)
        self._state.settings.theme = names[(current + 1) % len(names)]
        save_pro_state(self._state)
        return self.get_state()

    def toggle_dock(self) -> None:
        self._state.settings.dock_enabled = not self._state.settings.dock_enabled
        save_pro_state(self._state)
        self.sync_dock()

    def sync_dock(self) -> None:
        if self._state.settings.dock_enabled:
            if self._dock_proc is None or self._dock_proc.poll() is not None:
                pyw = str(Path(sys.executable).with_name("pythonw.exe"))
                if not Path(pyw).exists():
                    pyw = sys.executable
                self._dock_proc = subprocess.Popen([pyw, "-m", "src.dock_app"], cwd=str(_ROOT_DIR))
        elif self._dock_proc is not None and self._dock_proc.poll() is None:
            self._dock_proc.terminate()
            self._dock_proc = None

    def open_settings(self) -> None:
        pyw = str(Path(sys.executable).with_name("pythonw.exe"))
        if not Path(pyw).exists():
            pyw = sys.executable
        subprocess.Popen([pyw, "-m", "src.settings_app"], cwd=str(_ROOT_DIR))

    def launch_app(self, name: str) -> None:
        if name == "explorer" and platform.system() == "Windows":
            subprocess.Popen(["explorer"])
        elif name == "browser":
            webbrowser.open("https://www.google.com")
        elif name == "powershell":
            open_powershell()
        elif name == "vscode" and platform.system() == "Windows":
            subprocess.Popen(["cmd", "/c", "start", "code"])
        elif name == "github":
            open_github_profile()

    def lock_pc(self) -> None:
        lock_screen()

    def quit_app(self) -> None:
        if self._dock_proc is not None and self._dock_proc.poll() is None:
            self._dock_proc.terminate()
        if self._notch_win is not None:
            self._notch_win.destroy()


def main() -> None:
    log_errors_to_file()
    api = NotchAPI()
    nw, nh = api._notch_dimensions(False)

    notch_win = webview.create_window(
        "Nimz Notch",
        url=str(_WEB_DIR / "notch.html"),
        js_api=api,
        width=nw,
        height=nh,
        frameless=True,
        on_top=True,
        resizable=False,
        background_color="#000000",
    )
    api._notch_win = notch_win

    def _on_loaded() -> None:
        api._apply_notch_bounds(False)
        api.sync_dock()

    notch_win.events.loaded += _on_loaded
    webview.start(gui="edgechromium")


if __name__ == "__main__":
    main()
