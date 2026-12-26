"""Nimz Notch v4.0.0 — Modern WebView2 Glassmorphism Dynamic Island & Dock."""

from __future__ import annotations

import ctypes
import json
import os
import platform
import subprocess
import threading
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
from src.pro_state import ProState, load_pro_state, save_pro_state
from src.telemetry import get_snapshot

_WEB_DIR = Path(__file__).resolve().parent / "web_ui"


def _screen_size() -> tuple[int, int]:
    if platform.system() == "Windows":
        user32 = ctypes.windll.user32
        return int(user32.GetSystemMetrics(0)), int(user32.GetSystemMetrics(1))
    return 1920, 1080


def _get_clipboard_text() -> str:
    if platform.system() != "Windows":
        return ""
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    if not user32.OpenClipboard(0):
        return ""
    try:
        handle = user32.GetClipboardData(13)  # CF_UNICODETEXT
        if not handle:
            return ""
        ptr = kernel32.GlobalLock(handle)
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
    subprocess.run(["clip"], input=text.encode("utf-16-le"), check=False)


class NotchAPI:
    """JS-to-Python bridge for Notch, Dock, and Settings windows."""

    def __init__(self) -> None:
        self.cfg = load_config()
        self.state: ProState = load_pro_state()
        self.shelf = ClipboardShelf(limit=self.cfg.clipboard_limit)
        self.timer = FocusTimer(
            focus_minutes=self.cfg.pomodoro_minutes,
            break_minutes=self.cfg.break_minutes,
        )
        self.expanded = False
        self.last_clip = ""
        self._stop_event = threading.Event()
        self.notch_win: webview.Window | None = None
        self.dock_win: webview.Window | None = None
        self.settings_win: webview.Window | None = None

    def _notch_geometry(self, expanded: bool) -> tuple[int, int, int, int]:
        sw, _ = _screen_size()
        if expanded:
            w, h = 548, 294
        else:
            w = 204 if self.state.settings.minimal_notch else 258
            h = 46
        x = max(0, (sw - w) // 2)
        y = 0 if self.state.settings.shape == "attached" else 8
        return w, h, x, y

    def set_expanded(self, val: bool) -> None:
        self.expanded = bool(val)
        if self.notch_win is not None:
            w, h, x, y = self._notch_geometry(self.expanded)
            if self.expanded:
                self.notch_win.resize(w, h)
                self.notch_win.move(x, y)
            else:
                def _shrink() -> None:
                    time.sleep(0.24)
                    if not self.expanded and self.notch_win is not None:
                        cw, ch, cx, cy = self._notch_geometry(False)
                        self.notch_win.resize(cw, ch)
                        self.notch_win.move(cx, cy)

                threading.Thread(target=_shrink, daemon=True).start()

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

    def focus_action(self, act: str) -> None:
        if act == "toggle":
            self.timer.toggle()
        elif act == "reset":
            self.timer.reset()
        elif act == "preset_25":
            self.timer.set_preset(25, "Focus")
        elif act == "preset_15":
            self.timer.set_preset(15, "Focus")
        elif act == "preset_5":
            self.timer.set_preset(5, "Break")
        self.push_state()

    def water_action(self, act: str) -> None:
        if act == "add":
            self.state.water_cups += 1
        elif act == "reset":
            self.state.water_cups = 0
        save_pro_state(self.state)
        self.push_state()

    def task_action(self, act: str, arg: object = None) -> None:
        if act == "add" and isinstance(arg, str) and arg.strip():
            self.state.tasks.append({"text": arg.strip(), "done": False})
        elif act == "toggle" and isinstance(arg, int) and 0 <= arg < len(self.state.tasks):
            self.state.tasks[arg]["done"] = not bool(self.state.tasks[arg]["done"])
        elif act == "clear_done":
            self.state.tasks = [t for t in self.state.tasks if not t.get("done")]
        save_pro_state(self.state)
        self.push_state()

    def shelf_action(self, act: str, arg: str = "") -> None:
        if act == "add_file" and self.notch_win is not None:
            chosen = self.notch_win.create_file_dialog(webview.OPEN_DIALOG)
            if chosen:
                path = chosen[0]
                if path not in self.state.file_shelf:
                    self.state.file_shelf.insert(0, path)
                    self.state.file_shelf = self.state.file_shelf[:8]
                    save_pro_state(self.state)
                    self.push_state()
        elif act == "open_file" and arg and Path(arg).exists() and platform.system() == "Windows":
            os.startfile(arg)

    def clipboard_copy(self, text: str) -> None:
        self.last_clip = text
        _set_clipboard_text(text)

    def save_prompter(self, text: str) -> None:
        self.state.teleprompter_text = text
        save_pro_state(self.state)

    def update_setting(self, key: str, value: object) -> None:
        if hasattr(self.state.settings, key):
            setattr(self.state.settings, key, value)
            save_pro_state(self.state)
            if key in ("shape", "minimal_notch"):
                w, h, x, y = self._notch_geometry(self.expanded)
                if self.notch_win is not None:
                    self.notch_win.resize(w, h)
                    self.notch_win.move(x, y)
            if key == "dock_enabled":
                self._sync_dock()
            if key == "theme" and self.dock_win is not None:
                self.dock_win.evaluate_js(f"window.setDockTheme({json.dumps(str(value))})")
            self.push_state()

    def toggle_dock(self) -> None:
        self.update_setting("dock_enabled", not self.state.settings.dock_enabled)

    def _sync_dock(self) -> None:
        if self.dock_win is None:
            return
        if self.state.settings.dock_enabled:
            self.dock_win.show()
        else:
            self.dock_win.hide()

    def open_settings(self) -> None:
        if self.settings_win is not None:
            self.settings_win.show()
            self.settings_win.evaluate_js(
                f"window.loadSettings({json.dumps(asdict(self.state.settings))})"
            )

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
        self._stop_event.set()
        for w in list(webview.windows):
            try:
                w.destroy()
            except Exception:
                pass

    def _payload(self) -> dict[str, object]:
        snap = get_snapshot()
        return {
            "settings": asdict(self.state.settings),
            "snap": asdict(snap),
            "timer": {
                "formatted": self.timer.formatted(),
                "running": self.timer.running,
                "mode": self.timer.mode,
            },
            "water_cups": self.state.water_cups,
            "tasks": self.state.tasks,
            "files": self.state.file_shelf,
            "clipboard": self.shelf.items(),
            "teleprompter_text": self.state.teleprompter_text,
        }

    def push_state(self) -> None:
        if self.notch_win is None:
            return
        try:
            self.notch_win.evaluate_js(f"window.updateState({json.dumps(self._payload())})")
        except Exception:
            pass

    def start_loop(self) -> None:
        def _run() -> None:
            time.sleep(0.6)
            if self.dock_win is not None:
                self.dock_win.evaluate_js(
                    f"window.setDockTheme({json.dumps(self.state.settings.theme)})"
                )
                self._sync_dock()
            while not self._stop_event.is_set():
                self.timer.tick()
                clip = _get_clipboard_text()
                if clip and clip != self.last_clip:
                    self.last_clip = clip
                    self.shelf.add(clip)
                self.push_state()
                time.sleep(1.0)

        threading.Thread(target=_run, daemon=True).start()


def main() -> None:
    api = NotchAPI()
    sw, sh = _screen_size()
    nw, nh, nx, ny = api._notch_geometry(False)

    notch_win = webview.create_window(
        "Nimz Notch",
        url=str(_WEB_DIR / "notch.html"),
        js_api=api,
        width=nw,
        height=nh,
        x=nx,
        y=ny,
        frameless=True,
        transparent=True,
        on_top=True,
        resizable=False,
    )
    dw, dh = 420, 88
    dock_win = webview.create_window(
        "Nimz Dock",
        url=str(_WEB_DIR / "dock.html"),
        js_api=api,
        width=dw,
        height=dh,
        x=max(0, (sw - dw) // 2),
        y=max(0, sh - dh - 52),
        frameless=True,
        transparent=True,
        on_top=True,
        resizable=False,
        hidden=not api.state.settings.dock_enabled,
    )
    settings_win = webview.create_window(
        "Nimz Notch — Settings",
        url=str(_WEB_DIR / "settings.html"),
        js_api=api,
        width=760,
        height=540,
        resizable=False,
        on_top=True,
        hidden=True,
    )

    api.notch_win = notch_win
    api.dock_win = dock_win
    api.settings_win = settings_win

    def _hide_settings() -> bool:
        settings_win.hide()
        return False

    settings_win.events.closing += _hide_settings

    webview.start(api.start_loop, gui="edgechromium")


if __name__ == "__main__":
    main()
