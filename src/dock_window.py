"""Floating glass Bottom Dock window for Nimz Notch Pro."""

from __future__ import annotations

import platform
import subprocess
import tkinter as tk
import webbrowser
from typing import Callable

from src.pro_state import THEMES

_KEY_COLOR = "#010203"


def _pill_points(x1: float, y1: float, x2: float, y2: float, r: float) -> list[float]:
    r = min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0)
    return [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]


def _launch(cmd: list[str]) -> None:
    if platform.system() == "Windows":
        subprocess.Popen(cmd)


class FloatingDock(tk.Toplevel):
    """Always-on-top rounded bottom Dock with quick app launchers."""

    def __init__(
        self,
        master: tk.Tk,
        theme_name: str,
        on_open_settings: Callable[[], None],
    ) -> None:
        super().__init__(master)
        self.on_open_settings = on_open_settings
        self.theme = THEMES.get(theme_name, THEMES["obsidian"])
        self.width = 430
        self.height = 48

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=_KEY_COLOR)
        if platform.system() == "Windows":
            self.wm_attributes("-transparentcolor", _KEY_COLOR)

        self.canvas = tk.Canvas(self, bg=_KEY_COLOR, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.poly = self.canvas.create_polygon(
            _pill_points(1, 1, self.width - 2, self.height - 2, 22),
            smooth=True,
            fill=self.theme["shell"],
            outline=self.theme["border_idle"],
            width=1.5,
        )
        self.row = tk.Frame(self.canvas, bg=self.theme["shell"])
        self.canvas.create_window(12, 7, anchor="nw", window=self.row, width=self.width - 24, height=self.height - 14)

        self.buttons: list[tk.Button] = []
        items = (
            ("Files", lambda: _launch(["explorer"])),
            ("Browser", lambda: webbrowser.open("https://www.google.com")),
            ("Terminal", lambda: _launch(["cmd", "/c", "start", "powershell"])),
            ("GitHub", lambda: webbrowser.open("https://github.com/Im044")),
            ("Settings", self.on_open_settings),
        )
        for label, cmd in items:
            btn = tk.Button(
                self.row,
                text=label,
                bg=self.theme["elevated"],
                fg=self.theme["text"],
                activebackground=self.theme["accent"],
                activeforeground="#000000",
                bd=0,
                padx=10,
                pady=4,
                font=("Segoe UI", 8, "bold"),
                cursor="hand2",
                command=cmd,
            )
            btn.pack(side="left", expand=True, fill="x", padx=3)
            self.buttons.append(btn)

        self.canvas.bind("<Enter>", lambda _e: self.canvas.itemconfigure(self.poly, outline=self.theme["border_active"]))
        self.canvas.bind("<Leave>", lambda _e: self.canvas.itemconfigure(self.poly, outline=self.theme["border_idle"]))
        self.reposition()

    def reposition(self) -> None:
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = max(0, (sw - self.width) // 2)
        y = max(0, sh - self.height - 54)
        self.geometry(f"{self.width}x{self.height}+{x}+{y}")

    def apply_theme(self, theme_name: str) -> None:
        self.theme = THEMES.get(theme_name, THEMES["obsidian"])
        self.canvas.itemconfigure(self.poly, fill=self.theme["shell"], outline=self.theme["border_idle"])
        self.row.config(bg=self.theme["shell"])
        for btn in self.buttons:
            btn.config(
                bg=self.theme["elevated"],
                fg=self.theme["text"],
                activebackground=self.theme["accent"],
            )
