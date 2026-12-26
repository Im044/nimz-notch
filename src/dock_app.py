"""Standalone single-window WebView2 Floating Dock for Nimz Notch."""

from __future__ import annotations

import ctypes
import json
import platform
import subprocess
import sys
import webbrowser
from pathlib import Path

import webview

from src.pro_state import load_pro_state
from src.winui import log_errors_to_file, scale_px, window_dpi

_WEB_DIR = Path(__file__).resolve().parent / "web_ui"


def _apply_native_capsule(win: webview.Window, w: int, h: int, radius: int) -> None:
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
        y = max(0, bounds.Height - ph - scale_px(68, dpi))
        native.MinimumSize = Size(10, 10)
        native.Size = Size(pw, ph)
        native.Location = Point(x, y)
        hwnd = native.Handle.ToInt64()
        gdi32 = ctypes.windll.gdi32
        user32 = ctypes.windll.user32
        rgn = gdi32.CreateRoundRectRgn(0, 0, native.Width + 1, native.Height + 1, scale_px(radius * 2, dpi), scale_px(radius * 2, dpi))
        user32.SetWindowRgn(hwnd, rgn, True)

    if native.InvokeRequired:
        native.Invoke(Action(_update))
    else:
        _update()


class DockAPI:
    def get_state(self) -> dict[str, object]:
        st = load_pro_state()
        return {"settings": {"theme": st.settings.theme}}

    def launch_app(self, name: str) -> None:
        if name == "explorer" and platform.system() == "Windows":
            subprocess.Popen(["explorer"])
        elif name == "browser":
            webbrowser.open("https://www.google.com")
        elif name == "powershell" and platform.system() == "Windows":
            subprocess.Popen(["cmd", "/c", "start", "powershell"])
        elif name == "vscode" and platform.system() == "Windows":
            subprocess.Popen(["cmd", "/c", "start", "code"])
        elif name == "github":
            webbrowser.open("https://github.com/Im044")

    def open_settings(self) -> None:
        subprocess.Popen(
            [sys.executable, "-m", "src.settings_app"],
            cwd=str(Path(__file__).resolve().parent.parent),
        )


def main() -> None:
    log_errors_to_file()
    dw, dh = 400, 72
    st = load_pro_state()
    api = DockAPI()
    win = webview.create_window(
        "Nimz Dock",
        url=str(_WEB_DIR / "dock.html"),
        js_api=api,
        width=dw,
        height=dh,
        frameless=True,
        on_top=True,
        resizable=False,
        background_color="#0c0c0e",
    )

    def _on_loaded() -> None:
        _apply_native_capsule(win, dw, dh, 18)
        win.evaluate_js(f"window.setDockTheme({json.dumps(st.settings.theme)})")

    win.events.loaded += _on_loaded
    webview.start(gui="edgechromium")


if __name__ == "__main__":
    main()
