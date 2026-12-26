"""Borderless always-on-top Dynamic Island / Notch UI for Windows."""

from __future__ import annotations

import subprocess
import tkinter as tk
import webbrowser

from src.clipboard_shelf import ClipboardShelf
from src.config import load_config
from src.telemetry import get_snapshot


class NimzNotchApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.cfg = load_config()
        self.shelf = ClipboardShelf(limit=self.cfg.clipboard_limit)
        self.expanded = False
        self.last_clip = ""

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg="#090d16")

        self._build_ui()
        self._position_top_center(self.cfg.collapsed_width, self.cfg.collapsed_height)
        self._tick()

    def _position_top_center(self, width: int, height: int) -> None:
        screen_w = self.winfo_screenwidth()
        x = max(0, (screen_w - width) // 2)
        self.geometry(f"{width}x{height}+{x}+6")

    def _build_ui(self) -> None:
        self.pill = tk.Frame(self, bg="#090d16", highlightbackground="#38bdf8", highlightthickness=1)
        self.pill.pack(fill="both", expand=True)

        # Compact Top Bar
        self.top_bar = tk.Frame(self.pill, bg="#090d16", padx=10, pady=4)
        self.top_bar.pack(fill="x")

        self.dot_lbl = tk.Label(self.top_bar, text="●", fg="#22c55e", bg="#090d16", font=("Segoe UI", 9))
        self.dot_lbl.pack(side="left")

        self.title_lbl = tk.Label(
            self.top_bar, text="NIMZ NOTCH", fg="#f8fafc", bg="#090d16", font=("Segoe UI", 9, "bold")
        )
        self.title_lbl.pack(side="left", padx=(4, 8))

        self.status_lbl = tk.Label(
            self.top_bar, text="--:--", fg="#38bdf8", bg="#090d16", font=("Consolas", 9)
        )
        self.status_lbl.pack(side="right")

        for w in (self.top_bar, self.title_lbl, self.status_lbl, self.dot_lbl):
            w.bind("<Button-1>", lambda _e: self.toggle())

        # Expanded Drawer
        self.drawer = tk.Frame(self.pill, bg="#0f172a", padx=10, pady=8)

        self.telem_lbl = tk.Label(
            self.drawer, text="", fg="#cbd5e1", bg="#0f172a", font=("Consolas", 9), anchor="w"
        )
        self.telem_lbl.pack(fill="x", pady=(0, 6))

        btn_row = tk.Frame(self.drawer, bg="#0f172a")
        btn_row.pack(fill="x", pady=(0, 6))
        tk.Button(btn_row, text="GitHub", bg="#1e293b", fg="#38bdf8", bd=0, padx=8, pady=3,
                  command=lambda: webbrowser.open("https://github.com/Im044")).pack(side="left", padx=(0, 4))
        tk.Button(btn_row, text="PowerShell", bg="#1e293b", fg="#e2e8f0", bd=0, padx=8, pady=3,
                  command=lambda: subprocess.Popen(["cmd", "/c", "start", "powershell"])).pack(side="left", padx=4)
        tk.Button(btn_row, text="Jarvis", bg="#1e293b", fg="#22c55e", bd=0, padx=8, pady=3,
                  command=lambda: subprocess.Popen(["cmd", "/c", "start", "jarvis"])).pack(side="left", padx=4)
        tk.Button(btn_row, text="Quit", bg="#7f1d1d", fg="#fecaca", bd=0, padx=8, pady=3,
                  command=self.destroy).pack(side="right")

        tk.Label(self.drawer, text="Clipboard Shelf (click to copy):", fg="#94a3b8", bg="#0f172a",
                 font=("Segoe UI", 8), anchor="w").pack(fill="x")
        self.clip_list = tk.Listbox(
            self.drawer, bg="#090d16", fg="#e2e8f0", bd=0, height=4, font=("Consolas", 8),
            selectbackground="#0284c7"
        )
        self.clip_list.pack(fill="both", expand=True, pady=(2, 0))
        self.clip_list.bind("<<ListboxSelect>>", self._copy_selected_clip)

    def toggle(self) -> None:
        self.expanded = not self.expanded
        if self.expanded:
            self.drawer.pack(fill="both", expand=True)
            self._position_top_center(self.cfg.expanded_width, self.cfg.expanded_height)
        else:
            self.drawer.pack_forget()
            self._position_top_center(self.cfg.collapsed_width, self.cfg.collapsed_height)

    def _copy_selected_clip(self, _event: object) -> None:
        sel = self.clip_list.curselection()
        if not sel:
            return
        items = self.shelf.items()
        if sel[0] < len(items):
            text = items[sel[0]]
            self.clipboard_clear()
            self.clipboard_append(text)
            self.last_clip = text

    def _poll_clipboard(self) -> None:
        try:
            current = self.clipboard_get()
        except tk.TclError:
            return
        if current != self.last_clip and self.shelf.add(current):
            self.last_clip = current
            self.clip_list.delete(0, tk.END)
            for item in self.shelf.items():
                preview = item.replace("\n", " ")[:54]
                self.clip_list.insert(tk.END, preview)

    def _tick(self) -> None:
        snap = get_snapshot()
        bat = f"{snap.battery_pct}%{'⚡' if snap.charging else ''}" if snap.battery_pct is not None else "AC"
        ram = f"{int(snap.ram_used_pct)}%" if snap.ram_used_pct is not None else "--"
        self.status_lbl.config(text=f"{snap.time_str} | {bat}")
        self.telem_lbl.config(text=f"RAM: {ram}  •  Disk Free: {snap.disk_free_gb} GB  •  Battery: {bat}")
        self._poll_clipboard()
        self.after(1000, self._tick)


if __name__ == "__main__":
    NimzNotchApp().mainloop()
