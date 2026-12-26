"""Nimz Notch Pro — Original MIT-licensed Dynamic Island & Dock for Windows."""

from __future__ import annotations

import os
import platform
import subprocess
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog

from src.clipboard_shelf import ClipboardShelf
from src.config import load_config
from src.dock_window import FloatingDock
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

_KEY_COLOR = "#010203"


def _cubic_bezier_ease_out(t: float) -> float:
    """Approximates cubic-bezier(0.22, 1, 0.36, 1) for snappy UI motion."""
    t = max(0.0, min(1.0, t))
    inv = 1.0 - t
    return 1.0 - (inv * inv * inv * (1.0 - 0.18 * t))


def _rounded_rect_points(
    x1: float, y1: float, x2: float, y2: float, r: float, flat_top: bool = False
) -> list[float]:
    r = min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0)
    if flat_top:
        return [
            x1, y1, x2, y1,
            x2, y2 - r, x2, y2, x2 - r, y2,
            x1 + r, y2, x1, y2, x1, y2 - r,
        ]
    return [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]


class SettingsWindow(tk.Toplevel):
    """Clean Pro Settings modal inspired by modern desktop notch preferences."""

    def __init__(self, master: NimzNotchApp) -> None:
        super().__init__(master)
        self.app = master
        t = self.app.theme
        self.title("Nimz Notch — Settings")
        self.geometry("430x420")
        self.resizable(False, False)
        self.configure(bg=t["shell"])
        self.attributes("-topmost", True)

        hdr = tk.Label(
            self, text="NIMZ NOTCH PRO SETTINGS", fg=t["accent"], bg=t["shell"],
            font=("Segoe UI", 11, "bold"), anchor="w", padx=16, pady=12,
        )
        hdr.pack(fill="x")

        body = tk.Frame(self, bg=t["card"], padx=16, pady=12)
        body.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self._add_choice_row(
            body, "Notch Shape", ("floating", "attached"),
            self.app.state.settings.shape, self._set_shape, t,
        )
        self._add_choice_row(
            body, "How to Open", ("hover", "click"),
            self.app.state.settings.open_mode, self._set_open_mode, t,
        )
        self._add_choice_row(
            body, "Theme", ("obsidian", "midnight", "teal", "light"),
            self.app.state.settings.theme, self._set_theme, t,
        )
        self._add_bool_row(
            body, "Floating Bottom Dock", self.app.state.settings.dock_enabled,
            self._set_dock, t,
        )
        self._add_bool_row(
            body, "Minimal Compact Pill", self.app.state.settings.minimal_notch,
            self._set_minimal, t,
        )
        self._add_bool_row(
            body, "Fast Animation (110ms)", self.app.state.settings.fast_animation,
            self._set_fast_anim, t,
        )

        tk.Button(
            body, text="Done", bg=t["accent"], fg="#000000", bd=0,
            padx=16, pady=6, font=("Segoe UI", 9, "bold"), cursor="hand2",
            command=self.destroy,
        ).pack(side="bottom", anchor="e", pady=(12, 0))

    def _add_choice_row(
        self, parent: tk.Frame, title: str, options: tuple[str, ...],
        current: str, on_change, t: dict[str, str],
    ) -> None:
        row = tk.Frame(parent, bg=t["card"])
        row.pack(fill="x", pady=6)
        tk.Label(
            row, text=title, fg=t["text"], bg=t["card"],
            font=("Segoe UI", 9, "bold"), anchor="w",
        ).pack(side="left")
        btn_box = tk.Frame(row, bg=t["card"])
        btn_box.pack(side="right")
        btns: dict[str, tk.Button] = {}

        def _pick(val: str) -> None:
            on_change(val)
            for k, b in btns.items():
                b.config(
                    bg=t["accent"] if k == val else t["elevated"],
                    fg="#000000" if k == val else t["text"],
                )

        for opt in options:
            b = tk.Button(
                btn_box, text=opt.title(), bd=0, padx=9, pady=4,
                font=("Segoe UI", 8, "bold"), cursor="hand2",
                bg=t["accent"] if opt == current else t["elevated"],
                fg="#000000" if opt == current else t["text"],
                command=lambda v=opt: _pick(v),
            )
            b.pack(side="left", padx=2)
            btns[opt] = b

    def _add_bool_row(
        self, parent: tk.Frame, title: str, current: bool, on_toggle, t: dict[str, str]
    ) -> None:
        row = tk.Frame(parent, bg=t["card"])
        row.pack(fill="x", pady=6)
        tk.Label(
            row, text=title, fg=t["text"], bg=t["card"],
            font=("Segoe UI", 9, "bold"), anchor="w",
        ).pack(side="left")
        state_var = [current]
        btn = tk.Button(
            row, text="ON" if current else "OFF", bd=0, padx=14, pady=4,
            font=("Segoe UI", 8, "bold"), cursor="hand2",
            bg=t["accent"] if current else t["elevated"],
            fg="#000000" if current else t["muted"],
        )

        def _flip() -> None:
            state_var[0] = not state_var[0]
            on_toggle(state_var[0])
            btn.config(
                text="ON" if state_var[0] else "OFF",
                bg=t["accent"] if state_var[0] else t["elevated"],
                fg="#000000" if state_var[0] else t["muted"],
            )

        btn.config(command=_flip)
        btn.pack(side="right")

    def _set_shape(self, val: str) -> None:
        self.app.state.settings.shape = val
        save_pro_state(self.app.state)
        self.app.refresh_geometry()

    def _set_open_mode(self, val: str) -> None:
        self.app.state.settings.open_mode = val
        save_pro_state(self.app.state)

    def _set_theme(self, val: str) -> None:
        self.app.state.settings.theme = val
        save_pro_state(self.app.state)
        self.app.apply_theme()

    def _set_dock(self, val: bool) -> None:
        self.app.state.settings.dock_enabled = val
        save_pro_state(self.app.state)
        self.app.sync_dock()

    def _set_minimal(self, val: bool) -> None:
        self.app.state.settings.minimal_notch = val
        save_pro_state(self.app.state)
        self.app.refresh_geometry()

    def _set_fast_anim(self, val: bool) -> None:
        self.app.state.settings.fast_animation = val
        save_pro_state(self.app.state)


class NimzNotchApp(tk.Tk):
    """Always-on-top rounded Dynamic Island notch with Pro Deck & Floating Dock."""

    def __init__(self) -> None:
        super().__init__()
        self.cfg = load_config()
        self.state: ProState = load_pro_state()
        self.theme = THEMES.get(self.state.settings.theme, THEMES["obsidian"])
        self.shelf = ClipboardShelf(limit=self.cfg.clipboard_limit)
        self.timer = FocusTimer(
            focus_minutes=self.cfg.pomodoro_minutes,
            break_minutes=self.cfg.break_minutes,
        )

        self.expanded = False
        self.active_tab = "Home"
        self.last_clip = ""
        self.media_playing = False
        self._eq_phase = 0
        self._hovered = False
        self._hover_leave_job: str | None = None
        self._settings_win: SettingsWindow | None = None

        # Teleprompter state
        self._prompter_running = False
        self._prompter_speed = 1

        # Animation state
        cw, ch = self._target_dimensions(False)
        self._cur_w = float(cw)
        self._cur_h = float(ch)
        self._anim_start_w = self._cur_w
        self._anim_start_h = self._cur_h
        self._anim_target_w = self._cur_w
        self._anim_target_h = self._cur_h
        self._anim_start_ts = 0.0
        self._anim_job: str | None = None

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=_KEY_COLOR)
        if platform.system() == "Windows":
            self.wm_attributes("-transparentcolor", _KEY_COLOR)

        self._build_canvas_shell()
        self._build_top_bar()
        self._build_deck()
        self.dock: FloatingDock | None = None
        self.sync_dock()
        self._apply_geometry(cw, ch)
        self._tick()

    def _target_dimensions(self, expanded: bool) -> tuple[int, int]:
        if expanded:
            return self.cfg.expanded_width + 40, self.cfg.expanded_height + 24
        w = 196 if self.state.settings.minimal_notch else self.cfg.collapsed_width
        return w, self.cfg.collapsed_height

    def _build_canvas_shell(self) -> None:
        self.canvas = tk.Canvas(self, bg=_KEY_COLOR, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.shell_poly = self.canvas.create_polygon(
            _rounded_rect_points(1, 1, 200, 34, 17),
            smooth=True,
            fill=self.theme["shell"],
            outline=self.theme["border_idle"],
            width=1.5,
        )
        self.inner = tk.Frame(self.canvas, bg=self.theme["shell"])
        self.inner_win = self.canvas.create_window(10, 4, anchor="nw", window=self.inner)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _on_enter(self, _event: object) -> None:
        if self._hover_leave_job is not None:
            self.after_cancel(self._hover_leave_job)
            self._hover_leave_job = None
        self._hovered = True
        self.canvas.itemconfigure(self.shell_poly, outline=self.theme["border_active"])
        if self.state.settings.open_mode == "hover" and not self.expanded:
            self.set_expanded(True)

    def _on_leave(self, _event: object) -> None:
        self._hovered = False
        if not self.expanded:
            self.canvas.itemconfigure(self.shell_poly, outline=self.theme["border_idle"])
        if self.state.settings.open_mode == "hover" and self.expanded:
            if self._hover_leave_job is not None:
                self.after_cancel(self._hover_leave_job)
            self._hover_leave_job = self.after(320, self._collapse_if_unhovered)

    def _collapse_if_unhovered(self) -> None:
        self._hover_leave_job = None
        if not self._hovered and self.expanded and self.state.settings.open_mode == "hover":
            self.set_expanded(False)

    def _apply_geometry(self, width: int, height: int) -> None:
        screen_w = self.winfo_screenwidth()
        x = max(0, (screen_w - width) // 2)
        attached = self.state.settings.shape == "attached"
        y = 0 if attached else 8
        self.geometry(f"{width}x{height}+{x}+{y}")
        radius = 16 if not self.expanded and height <= 44 else 20
        pts = _rounded_rect_points(
            1, 1, max(10, width - 2), max(10, height - 2), radius, flat_top=attached
        )
        self.canvas.coords(self.shell_poly, *pts)
        self.canvas.itemconfigure(
            self.inner_win,
            width=max(20, width - 20),
            height=max(16, height - 10),
        )

    def refresh_geometry(self) -> None:
        w, h = self._target_dimensions(self.expanded)
        self._cur_w, self._cur_h = float(w), float(h)
        self._apply_geometry(w, h)

    def _build_top_bar(self) -> None:
        t = self.theme
        self.top_bar = tk.Frame(self.inner, bg=t["shell"], cursor="hand2")
        self.top_bar.pack(fill="x", pady=(1, 0))

        self.dot_lbl = tk.Label(
            self.top_bar, text="●", fg=t["accent"], bg=t["shell"],
            font=("Segoe UI", 9), cursor="hand2",
        )
        self.dot_lbl.pack(side="left")

        self.title_lbl = tk.Label(
            self.top_bar, text="NIMZ", fg=t["text"], bg=t["shell"],
            font=("Segoe UI", 9, "bold"), cursor="hand2",
        )
        self.title_lbl.pack(side="left", padx=(4, 6))

        self.pill_badge = tk.Label(
            self.top_bar, text="", fg=t["amber"], bg=t["shell"],
            font=("Consolas", 8, "bold"), cursor="hand2",
        )
        self.pill_badge.pack(side="left")

        self.status_lbl = tk.Label(
            self.top_bar, text="--:--", fg=t["sky"], bg=t["shell"],
            font=("Consolas", 9), cursor="hand2",
        )
        self.status_lbl.pack(side="right")

        for w in (self.top_bar, self.dot_lbl, self.title_lbl, self.pill_badge, self.status_lbl):
            w.bind("<Button-1>", lambda _e: self.toggle())

    def _build_deck(self) -> None:
        t = self.theme
        self.deck = tk.Frame(self.inner, bg=t["shell"])

        self.nav_bar = tk.Frame(self.deck, bg=t["card"], pady=3, padx=4)
        self.nav_bar.pack(fill="x", pady=(6, 8))
        self.tab_buttons: dict[str, tk.Button] = {}
        for name in ("Home", "Focus", "Daily", "Shelf", "Prompt", "More"):
            btn = tk.Button(
                self.nav_bar, text=name, bd=0, padx=6, pady=3,
                font=("Segoe UI", 8, "bold"), cursor="hand2",
                command=lambda n=name: self.switch_tab(n),
            )
            btn.pack(side="left", expand=True, fill="x", padx=1)
            self.tab_buttons[name] = btn

        self.content_host = tk.Frame(self.deck, bg=t["shell"])
        self.content_host.pack(fill="both", expand=True)

        self.tabs: dict[str, tk.Frame] = {}
        self._build_home_tab()
        self._build_focus_tab()
        self._build_daily_tab()
        self._build_shelf_tab()
        self._build_prompt_tab()
        self._build_more_tab()
        self.switch_tab("Home")

    def _build_home_tab(self) -> None:
        t = self.theme
        frame = tk.Frame(self.content_host, bg=t["shell"])
        self.tabs["Home"] = frame

        media_card = tk.Frame(frame, bg=t["card"], padx=10, pady=8)
        media_card.pack(fill="x", pady=(0, 8))

        self.media_lbl = tk.Label(
            media_card, text="MEDIA  |  READY", fg=t["text"], bg=t["card"],
            font=("Segoe UI", 8, "bold"), anchor="w",
        )
        self.media_lbl.pack(side="left", fill="x", expand=True)

        self.eq_lbl = tk.Label(
            media_card, text="▁ ▁ ▁", fg=t["accent"], bg=t["card"],
            font=("Consolas", 9),
        )
        self.eq_lbl.pack(side="left", padx=(0, 8))

        for label, cmd in (("|<<", media_prev), ("|>", self._on_play_pause), (">>|", media_next)):
            tk.Button(
                media_card, text=label, bg=t["elevated"], fg=t["text"],
                activebackground=t["accent"], activeforeground="#000000",
                bd=0, padx=8, pady=3, font=("Consolas", 8, "bold"), cursor="hand2",
                command=cmd,
            ).pack(side="left", padx=2)

        telem_card = tk.Frame(frame, bg=t["card"], padx=10, pady=8)
        telem_card.pack(fill="both", expand=True)

        self.cpu_bar, self.cpu_val = self._make_meter(telem_card, "CPU", t["sky"])
        self.ram_bar, self.ram_val = self._make_meter(telem_card, "RAM", t["accent"])
        self.bat_bar, self.bat_val = self._make_meter(telem_card, "BAT", t["amber"])

        self.disk_lbl = tk.Label(
            telem_card, text="Disk Free: -- GB", fg=t["muted"], bg=t["card"],
            font=("Consolas", 8), anchor="w",
        )
        self.disk_lbl.pack(fill="x", pady=(6, 0))

    def _make_meter(self, parent: tk.Frame, label: str, color: str) -> tuple[tk.Canvas, tk.Label]:
        t = self.theme
        row = tk.Frame(parent, bg=t["card"])
        row.pack(fill="x", pady=3)
        tk.Label(
            row, text=label, fg=t["muted"], bg=t["card"],
            font=("Consolas", 8, "bold"), width=4, anchor="w",
        ).pack(side="left")

        bar = tk.Canvas(row, height=8, bg=t["elevated"], highlightthickness=0)
        bar.pack(side="left", fill="x", expand=True, padx=(6, 8))
        bar.create_rectangle(0, 0, 0, 8, fill=color, width=0, tags="fill")

        val_lbl = tk.Label(
            row, text="--%", fg=t["text"], bg=t["card"],
            font=("Consolas", 8), width=7, anchor="e",
        )
        val_lbl.pack(side="right")
        return bar, val_lbl

    def _update_meter(self, bar: tk.Canvas, val_lbl: tk.Label, pct: float | None) -> None:
        w = max(1, bar.winfo_width() or 220)
        ratio = 0.0 if pct is None else max(0.0, min(1.0, pct / 100.0))
        bar.coords("fill", 0, 0, int(w * ratio), 8)
        val_lbl.config(text="--" if pct is None else f"{int(round(pct))}%")

    def _build_focus_tab(self) -> None:
        t = self.theme
        frame = tk.Frame(self.content_host, bg=t["shell"])
        self.tabs["Focus"] = frame

        card = tk.Frame(frame, bg=t["card"], padx=12, pady=10)
        card.pack(fill="both", expand=True)

        self.focus_mode_lbl = tk.Label(
            card, text="FOCUS SESSION", fg=t["accent"], bg=t["card"],
            font=("Segoe UI", 8, "bold"),
        )
        self.focus_mode_lbl.pack()

        self.focus_clock_lbl = tk.Label(
            card, text=self.timer.formatted(), fg=t["text"], bg=t["card"],
            font=("Consolas", 24, "bold"),
        )
        self.focus_clock_lbl.pack(pady=(2, 6))

        ctrl_row = tk.Frame(card, bg=t["card"])
        ctrl_row.pack(pady=(0, 8))
        self.focus_toggle_btn = tk.Button(
            ctrl_row, text="Start", bg=t["accent"], fg="#000000",
            bd=0, padx=14, pady=4, font=("Segoe UI", 8, "bold"), cursor="hand2",
            command=self._toggle_focus,
        )
        self.focus_toggle_btn.pack(side="left", padx=4)
        tk.Button(
            ctrl_row, text="Reset", bg=t["elevated"], fg=t["text"],
            bd=0, padx=12, pady=4, font=("Segoe UI", 8, "bold"), cursor="hand2",
            command=self._reset_focus,
        ).pack(side="left", padx=4)

        preset_row = tk.Frame(card, bg=t["card"])
        preset_row.pack(pady=(0, 8))
        for mins, label in ((25, "25m Focus"), (15, "15m Sprint"), (5, "5m Break")):
            mode = "Break" if mins == 5 else "Focus"
            tk.Button(
                preset_row, text=label, bg=t["elevated"], fg=t["muted"],
                bd=0, padx=8, pady=3, font=("Segoe UI", 8), cursor="hand2",
                command=lambda m=mins, md=mode: self._set_focus_preset(m, md),
            ).pack(side="left", padx=3)

        # Water Tracker row (Pro Daily tool)
        water_row = tk.Frame(card, bg=t["elevated"], padx=8, pady=5)
        water_row.pack(fill="x")
        self.water_lbl = tk.Label(
            water_row, text=f"Hydration: {self.state.water_cups} / 8 cups",
            fg=t["sky"], bg=t["elevated"], font=("Segoe UI", 8, "bold"),
        )
        self.water_lbl.pack(side="left")
        tk.Button(
            water_row, text="+1 Cup", bg=t["accent"], fg="#000000",
            bd=0, padx=8, pady=2, font=("Segoe UI", 8, "bold"), cursor="hand2",
            command=self._add_water,
        ).pack(side="right", padx=2)
        tk.Button(
            water_row, text="Reset", bg=t["card"], fg=t["muted"],
            bd=0, padx=6, pady=2, font=("Segoe UI", 8), cursor="hand2",
            command=self._reset_water,
        ).pack(side="right", padx=2)

    def _build_daily_tab(self) -> None:
        t = self.theme
        frame = tk.Frame(self.content_host, bg=t["shell"])
        self.tabs["Daily"] = frame

        add_row = tk.Frame(frame, bg=t["shell"])
        add_row.pack(fill="x", pady=(0, 6))
        self.task_entry = tk.Entry(
            add_row, bg=t["card"], fg=t["text"], insertbackground=t["text"],
            bd=0, font=("Segoe UI", 9),
        )
        self.task_entry.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 6))
        self.task_entry.bind("<Return>", lambda _e: self._add_task())
        tk.Button(
            add_row, text="Add Task", bg=t["accent"], fg="#000000",
            bd=0, padx=10, pady=4, font=("Segoe UI", 8, "bold"), cursor="hand2",
            command=self._add_task,
        ).pack(side="right")

        self.task_list = tk.Listbox(
            frame, bg=t["card"], fg=t["text"], bd=0, highlightthickness=0,
            selectbackground=t["accent"], selectforeground="#000000",
            font=("Segoe UI", 9), activestyle="none",
        )
        self.task_list.pack(fill="both", expand=True)
        self.task_list.bind("<Double-Button-1>", self._toggle_task)

        foot = tk.Frame(frame, bg=t["shell"])
        foot.pack(fill="x", pady=(4, 0))
        tk.Label(
            foot, text="Double-click task to toggle done", fg=t["muted"],
            bg=t["shell"], font=("Segoe UI", 7),
        ).pack(side="left")
        tk.Button(
            foot, text="Clear Done", bg=t["elevated"], fg=t["muted"],
            bd=0, padx=8, pady=2, font=("Segoe UI", 8), cursor="hand2",
            command=self._clear_done_tasks,
        ).pack(side="right")
        self._render_tasks()

    def _build_shelf_tab(self) -> None:
        t = self.theme
        frame = tk.Frame(self.content_host, bg=t["shell"])
        self.tabs["Shelf"] = frame

        # File Shelf (Pro)
        fh = tk.Frame(frame, bg=t["shell"])
        fh.pack(fill="x", pady=(0, 2))
        tk.Label(
            fh, text="FILE SHELF (Double-click to open)", fg=t["muted"],
            bg=t["shell"], font=("Segoe UI", 7, "bold"),
        ).pack(side="left")
        tk.Button(
            fh, text="+ Add File", bg=t["accent"], fg="#000000",
            bd=0, padx=8, pady=1, font=("Segoe UI", 7, "bold"), cursor="hand2",
            command=self._add_file_to_shelf,
        ).pack(side="right")

        self.file_list = tk.Listbox(
            frame, bg=t["card"], fg=t["sky"], bd=0, highlightthickness=0,
            height=3, selectbackground=t["accent"], selectforeground="#000000",
            font=("Consolas", 8), activestyle="none",
        )
        self.file_list.pack(fill="x", pady=(0, 6))
        self.file_list.bind("<Double-Button-1>", self._open_shelf_file)
        self._render_files()

        # Clipboard Shelf
        ch = tk.Frame(frame, bg=t["shell"])
        ch.pack(fill="x", pady=(0, 2))
        tk.Label(
            ch, text="CLIPBOARD SHELF (Click to re-copy)", fg=t["muted"],
            bg=t["shell"], font=("Segoe UI", 7, "bold"),
        ).pack(side="left")
        self.copy_feedback_lbl = tk.Label(
            ch, text="", fg=t["accent"], bg=t["shell"], font=("Segoe UI", 7, "bold"),
        )
        self.copy_feedback_lbl.pack(side="right")

        self.clip_list = tk.Listbox(
            frame, bg=t["card"], fg=t["text"], bd=0, highlightthickness=0,
            selectbackground=t["accent"], selectforeground="#000000",
            font=("Consolas", 8), activestyle="none",
        )
        self.clip_list.pack(fill="both", expand=True)
        self.clip_list.bind("<<ListboxSelect>>", self._copy_selected_clip)

    def _build_prompt_tab(self) -> None:
        t = self.theme
        frame = tk.Frame(self.content_host, bg=t["shell"])
        self.tabs["Prompt"] = frame

        bar = tk.Frame(frame, bg=t["shell"])
        bar.pack(fill="x", pady=(0, 4))
        tk.Label(
            bar, text="TELEPROMPTER (Camera-aligned)", fg=t["muted"],
            bg=t["shell"], font=("Segoe UI", 8, "bold"),
        ).pack(side="left")
        self.prompter_btn = tk.Button(
            bar, text="Play", bg=t["accent"], fg="#000000",
            bd=0, padx=10, pady=2, font=("Segoe UI", 8, "bold"), cursor="hand2",
            command=self._toggle_prompter,
        )
        self.prompter_btn.pack(side="right", padx=2)
        tk.Button(
            bar, text="Top", bg=t["elevated"], fg=t["text"],
            bd=0, padx=8, pady=2, font=("Segoe UI", 8), cursor="hand2",
            command=self._reset_prompter,
        ).pack(side="right", padx=2)
        self.speed_btn = tk.Button(
            bar, text="1x", bg=t["elevated"], fg=t["sky"],
            bd=0, padx=8, pady=2, font=("Consolas", 8, "bold"), cursor="hand2",
            command=self._cycle_prompter_speed,
        )
        self.speed_btn.pack(side="right", padx=2)

        self.prompter_text = tk.Text(
            frame, bg=t["card"], fg=t["text"], insertbackground=t["text"],
            bd=0, wrap="word", font=("Segoe UI", 11), padx=10, pady=8,
        )
        self.prompter_text.insert("1.0", self.state.teleprompter_text)
        self.prompter_text.pack(fill="both", expand=True)
        self.prompter_text.bind("<KeyRelease>", self._save_prompter_text)

    def _build_more_tab(self) -> None:
        t = self.theme
        frame = tk.Frame(self.content_host, bg=t["shell"])
        self.tabs["More"] = frame

        vol_card = tk.Frame(frame, bg=t["card"], padx=10, pady=8)
        vol_card.pack(fill="x", pady=(0, 8))
        tk.Label(
            vol_card, text="AUDIO", fg=t["muted"], bg=t["card"],
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left")
        for label, cmd in (("Vol +", volume_up), ("Vol -", volume_down), ("Mute", volume_mute)):
            tk.Button(
                vol_card, text=label, bg=t["elevated"], fg=t["text"],
                bd=0, padx=10, pady=4, font=("Segoe UI", 8, "bold"), cursor="hand2",
                command=cmd,
            ).pack(side="right", padx=3)

        actions_card = tk.Frame(frame, bg=t["card"], padx=10, pady=10)
        actions_card.pack(fill="both", expand=True)
        row1 = tk.Frame(actions_card, bg=t["card"])
        row1.pack(fill="x", pady=(0, 6))
        for label, fg, cmd in (
            ("Settings", t["accent"], self.open_settings),
            ("Toggle Dock", t["sky"], self._toggle_dock_btn),
            ("GitHub", t["text"], open_github_profile),
        ):
            tk.Button(
                row1, text=label, bg=t["elevated"], fg=fg,
                bd=0, padx=8, pady=6, font=("Segoe UI", 8, "bold"), cursor="hand2",
                command=cmd,
            ).pack(side="left", expand=True, fill="x", padx=2)

        row2 = tk.Frame(actions_card, bg=t["card"])
        row2.pack(fill="x")
        for label, fg, cmd in (
            ("PowerShell", t["text"], open_powershell),
            ("Lock PC", t["amber"], lock_screen),
            ("Quit", "#FCA5A5", self.destroy),
        ):
            bg = "#450A0A" if label == "Quit" else t["elevated"]
            tk.Button(
                row2, text=label, bg=bg, fg=fg,
                bd=0, padx=8, pady=6, font=("Segoe UI", 8, "bold"), cursor="hand2",
                command=cmd,
            ).pack(side="left", expand=True, fill="x", padx=2)

    def open_settings(self) -> None:
        if self._settings_win is not None and self._settings_win.winfo_exists():
            self._settings_win.lift()
            return
        self._settings_win = SettingsWindow(self)

    def sync_dock(self) -> None:
        if self.state.settings.dock_enabled:
            if self.dock is None or not self.dock.winfo_exists():
                self.dock = FloatingDock(self, self.state.settings.theme, self.open_settings)
            else:
                self.dock.apply_theme(self.state.settings.theme)
                self.dock.deiconify()
        elif self.dock is not None and self.dock.winfo_exists():
            self.dock.withdraw()

    def _toggle_dock_btn(self) -> None:
        self.state.settings.dock_enabled = not self.state.settings.dock_enabled
        save_pro_state(self.state)
        self.sync_dock()

    def apply_theme(self) -> None:
        self.theme = THEMES.get(self.state.settings.theme, THEMES["obsidian"])
        t = self.theme
        self.canvas.itemconfigure(
            self.shell_poly,
            fill=t["shell"],
            outline=t["border_active"] if (self._hovered or self.expanded) else t["border_idle"],
        )
        self.inner.config(bg=t["shell"])
        self.top_bar.config(bg=t["shell"])
        self.dot_lbl.config(fg=t["accent"], bg=t["shell"])
        self.title_lbl.config(fg=t["text"], bg=t["shell"])
        self.pill_badge.config(fg=t["amber"], bg=t["shell"])
        self.status_lbl.config(fg=t["sky"], bg=t["shell"])
        self.deck.config(bg=t["shell"])
        self.nav_bar.config(bg=t["card"])
        self.content_host.config(bg=t["shell"])
        self.switch_tab(self.active_tab)
        self.sync_dock()

    def switch_tab(self, name: str) -> None:
        self.active_tab = name
        t = self.theme
        for tab_name, frame in self.tabs.items():
            if tab_name == name:
                frame.pack(fill="both", expand=True)
                self.tab_buttons[tab_name].config(bg=t["accent"], fg="#000000")
            else:
                frame.pack_forget()
                self.tab_buttons[tab_name].config(bg=t["card"], fg=t["muted"])

    def set_expanded(self, expand: bool) -> None:
        if self.expanded == expand:
            return
        self.expanded = expand
        if self.expanded:
            self.deck.pack(fill="both", expand=True)
        else:
            self.deck.pack_forget()
        target_w, target_h = self._target_dimensions(self.expanded)
        self.canvas.itemconfigure(
            self.shell_poly,
            outline=self.theme["border_active"] if (self._hovered or self.expanded) else self.theme["border_idle"],
        )
        self._animate_to(target_w, target_h)

    def toggle(self) -> None:
        self.set_expanded(not self.expanded)

    def _animate_to(self, target_w: int, target_h: int) -> None:
        if self._anim_job is not None:
            self.after_cancel(self._anim_job)
            self._anim_job = None
        anim_ms = 110 if self.state.settings.fast_animation else self.cfg.animation_ms
        if anim_ms <= 0:
            self._cur_w, self._cur_h = float(target_w), float(target_h)
            self._apply_geometry(target_w, target_h)
            return
        self._anim_start_w = self._cur_w
        self._anim_start_h = self._cur_h
        self._anim_target_w = float(target_w)
        self._anim_target_h = float(target_h)
        self._anim_start_ts = time.perf_counter()
        self._step_animation(anim_ms)

    def _step_animation(self, anim_ms: int) -> None:
        elapsed_ms = (time.perf_counter() - self._anim_start_ts) * 1000.0
        progress = min(1.0, elapsed_ms / max(1, anim_ms))
        eased = _cubic_bezier_ease_out(progress)
        self._cur_w = self._anim_start_w + (self._anim_target_w - self._anim_start_w) * eased
        self._cur_h = self._anim_start_h + (self._anim_target_h - self._anim_start_h) * eased
        self._apply_geometry(int(round(self._cur_w)), int(round(self._cur_h)))
        if progress < 1.0:
            self._anim_job = self.after(16, lambda: self._step_animation(anim_ms))
        else:
            self._anim_job = None

    def _on_play_pause(self) -> None:
        media_play_pause()
        self.media_playing = not self.media_playing
        self.media_lbl.config(text="MEDIA  |  PLAYING" if self.media_playing else "MEDIA  |  PAUSED")

    def _toggle_focus(self) -> None:
        running = self.timer.toggle()
        self.focus_toggle_btn.config(text="Pause" if running else "Start")

    def _reset_focus(self) -> None:
        self.timer.reset()
        self.focus_toggle_btn.config(text="Start")
        self.focus_clock_lbl.config(text=self.timer.formatted())

    def _set_focus_preset(self, minutes: int, mode: str) -> None:
        self.timer.set_preset(minutes, mode)
        self.focus_mode_lbl.config(text=f"{mode.upper()} SESSION")
        self.focus_toggle_btn.config(text="Start")
        self.focus_clock_lbl.config(text=self.timer.formatted())

    def _add_water(self) -> None:
        self.state.water_cups += 1
        save_pro_state(self.state)
        self.water_lbl.config(text=f"Hydration: {self.state.water_cups} / 8 cups")

    def _reset_water(self) -> None:
        self.state.water_cups = 0
        save_pro_state(self.state)
        self.water_lbl.config(text="Hydration: 0 / 8 cups")

    def _add_task(self) -> None:
        txt = self.task_entry.get().strip()
        if not txt:
            return
        self.state.tasks.append({"text": txt, "done": False})
        save_pro_state(self.state)
        self.task_entry.delete(0, tk.END)
        self._render_tasks()

    def _toggle_task(self, _event: object) -> None:
        sel = self.task_list.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx < len(self.state.tasks):
            self.state.tasks[idx]["done"] = not bool(self.state.tasks[idx]["done"])
            save_pro_state(self.state)
            self._render_tasks()

    def _clear_done_tasks(self) -> None:
        self.state.tasks = [t for t in self.state.tasks if not t.get("done")]
        save_pro_state(self.state)
        self._render_tasks()

    def _render_tasks(self) -> None:
        self.task_list.delete(0, tk.END)
        for t in self.state.tasks:
            mark = "[x]" if t.get("done") else "[ ]"
            self.task_list.insert(tk.END, f"{mark} {t.get('text', '')}")

    def _add_file_to_shelf(self) -> None:
        chosen = filedialog.askopenfilename(title="Park File on Nimz Notch Shelf")
        if chosen and chosen not in self.state.file_shelf:
            self.state.file_shelf.insert(0, chosen)
            self.state.file_shelf = self.state.file_shelf[:8]
            save_pro_state(self.state)
            self._render_files()

    def _open_shelf_file(self, _event: object) -> None:
        sel = self.file_list.curselection()
        if not sel:
            return
        idx = sel[0]
        if idx < len(self.state.file_shelf):
            target = self.state.file_shelf[idx]
            if Path(target).exists() and platform.system() == "Windows":
                os.startfile(target)

    def _render_files(self) -> None:
        self.file_list.delete(0, tk.END)
        for f in self.state.file_shelf:
            self.file_list.insert(tk.END, Path(f).name)

    def _toggle_prompter(self) -> None:
        self._prompter_running = not self._prompter_running
        self.prompter_btn.config(text="Pause" if self._prompter_running else "Play")
        if self._prompter_running:
            self._step_prompter()

    def _reset_prompter(self) -> None:
        self._prompter_running = False
        self.prompter_btn.config(text="Play")
        self.prompter_text.yview_moveto(0.0)

    def _cycle_prompter_speed(self) -> None:
        self._prompter_speed = (self._prompter_speed % 3) + 1
        self.speed_btn.config(text=f"{self._prompter_speed}x")

    def _step_prompter(self) -> None:
        if not self._prompter_running:
            return
        self.prompter_text.yview_scroll(1, "units")
        delay = max(120, 420 // self._prompter_speed)
        self.after(delay, self._step_prompter)

    def _save_prompter_text(self, _event: object) -> None:
        self.state.teleprompter_text = self.prompter_text.get("1.0", "end-1c")
        save_pro_state(self.state)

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
            self.copy_feedback_lbl.config(text="Copied ✓")
            self.after(1200, lambda: self.copy_feedback_lbl.config(text=""))

    def _poll_clipboard(self) -> None:
        try:
            current = self.clipboard_get()
        except tk.TclError:
            return
        if current != self.last_clip and self.shelf.add(current):
            self.last_clip = current
            self.clip_list.delete(0, tk.END)
            for item in self.shelf.items():
                self.clip_list.insert(tk.END, item.replace("\n", " ")[:54])

    def _tick(self) -> None:
        snap = get_snapshot()
        bat = f"{snap.battery_pct}%{'+' if snap.charging else ''}" if snap.battery_pct is not None else "AC"
        self.status_lbl.config(text=f"{snap.time_str} | {bat}")

        finished = self.timer.tick()
        if self.timer.running:
            self.pill_badge.config(text=f"[{self.timer.formatted()}]")
        elif finished:
            self.pill_badge.config(text="[DONE]")
            self.focus_toggle_btn.config(text="Start")
        else:
            self.pill_badge.config(text="")
        self.focus_clock_lbl.config(text=self.timer.formatted())

        if self.media_playing:
            frames = ("▂ ▆ ▄", "▅ ▃ ▇", "▃ ▇ ▂", "▆ ▄ ▅")
            self._eq_phase = (self._eq_phase + 1) % len(frames)
            self.eq_lbl.config(text=frames[self._eq_phase])
        else:
            self.eq_lbl.config(text="▁ ▁ ▁")

        self._update_meter(self.cpu_bar, self.cpu_val, snap.cpu_used_pct)
        self._update_meter(self.ram_bar, self.ram_val, snap.ram_used_pct)
        self._update_meter(self.bat_bar, self.bat_val, float(snap.battery_pct) if snap.battery_pct is not None else None)
        self.disk_lbl.config(text=f"Disk Free: {snap.disk_free_gb} GB")

        self._poll_clipboard()
        self.after(1000, self._tick)


if __name__ == "__main__":
    NimzNotchApp().mainloop()
