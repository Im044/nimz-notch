"""Standalone single-window WebView2 Floating Dock for Nimz Notch."""

from __future__ import annotations

import ctypes
import json
import platform
import subprocess
import webbrowser
from pathlib import Path

import webview

from src.pro_state import load_pro_state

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
        x = max(0, (bounds.Width - w) // 2)
        y = max(0, bounds.Height - h - 68)
        native.MinimumSize = Size(10, 10)
        native.Size = Size(w, h)
        native.Location = Point(x, y)
        hwnd = native.Handle.ToInt64()
        gdi32 = ctypes.windll.gdi32
        user32 = ctypes.windll.user32
        rgn = gdi32.CreateRoundRectRgn(0, 0, native.Width + 1, native.Height + 1, radius * 2, radius * 2)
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
            ["pythonw", "-m", "src.settings_app"],
            cwd=str(Path(__file__).resolve().parent.parent),
        )


def main() -> None:
    dw, dh = 360, 56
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
        background_color="#0e1118",
    )

    def _on_loaded() -> None:
        _apply_native_capsule(win, dw, dh, 22)
        win.evaluate_js(f"window.setDockTheme({json.dumps(st.settings.theme)})")

    win.events.loaded += _on_loaded
    webview.start(gui="edgechromium")


if __name__ == "__main__":
    main()
