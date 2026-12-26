"""Redesigned Dynamic Island / Floating Notch UI for Windows (MIT)."""

from __future__ import annotations

import platform
import time
import tkinter as tk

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
from src.telemetry import get_snapshot

_KEY_COLOR = "#010203"
_BG_SHELL = "#0B1120"
_BG_CARD = "#111827"
_BG_ELEVATED = "#1E293B"
_BORDER_IDLE = "#1E293B"
_BORDER_ACTIVE = "#14B8A6"
_ACCENT = "#14B8A6"
_ACCENT_SKY = "#38BDF8"
_ACCENT_AMBER = "#F59E0B"
_TEXT_PRIMARY = "#F8FAFC"
_TEXT_MUTED = "#94A3B8"
_DANGER = "#EF4444"


def _cubic_bezier_ease_out(t: float) -> float:
    """Approximates cubic-bezier(0.22, 1, 0.36, 1) for snappy UI motion."""
    t = max(0.0, min(1.0, t))
    inv = 1.0 - t
    return 1.0 - (inv * inv * inv * (1.0 - 0.18 * t))


def _rounded_rect_points(
    x1: float, y1: float, x2: float, y2: float, r: float
) -> list[float]:
    r = min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0)
    return [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]


class NimzNotchApp(tk.Tk):
    """Always-on-top rounded Dynamic Island notch with easing & 4-tab deck."""

    def __init__(self) -> None:
        super().__init__()
        self.cfg = load_config()
        self.shelf = ClipboardShelf(limit=self.cfg.clipboard_limit)
        self.timer = FocusTimer(
            focus_minutes=self.cfg.pomodoro_minutes,
            break_minutes=self.cfg.break_minutes,
        )

        self.expanded = False
        self.active_tab = "Overview"
        self.last_clip = ""
        self.media_playing = False
        self._eq_phase = 0

        # Animation state (supports interruptible retargeting)
        self._cur_w = float(self.cfg.collapsed_width)
        self._cur_h = float(self.cfg.collapsed_height)
        self._anim_start_w = self._cur_w
        self._anim_start_h = self._cur_h
        self._anim_target_w = self._cur_w
        self._anim_target_h = self._cur_h
        self._anim_start_ts = 0.0
        self._anim_job: str | None = None
        self._hovered = False

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=_KEY_COLOR)
        if platform.system() == "Windows":
            self.wm_attributes("-transparentcolor", _KEY_COLOR)

        self._build_canvas_shell()
        self._build_top_bar()
        self._build_deck()
        self._apply_geometry(self.cfg.collapsed_width, self.cfg.collapsed_height)
        self._tick()

    def _build_canvas_shell(self) -> None:
        self.canvas = tk.Canvas(
            self, bg=_KEY_COLOR, highlightthickness=0, bd=0
        )
        self.canvas.pack(fill="both", expand=True)
        self.shell_poly = self.canvas.create_polygon(
            _rounded_rect_points(1, 1, 200, 34, 17),
            smooth=True,
            fill=_BG_SHELL,
            outline=_BORDER_IDLE,
            width=1.5,
        )
        self.inner = tk.Frame(self.canvas, bg=_BG_SHELL)
        self.inner_win = self.canvas.create_window(
            10, 4, anchor="nw", window=self.inner
        )
        self.canvas.bind("<Enter>", lambda _e: self._set_hover(True))
        self.canvas.bind("<Leave>", lambda _e: self._set_hover(False))

    def _set_hover(self, hovered: bool) -> None:
        self._hovered = hovered
        outline = _BORDER_ACTIVE if (hovered or self.expanded) else _BORDER_IDLE
        self.canvas.itemconfigure(self.shell_poly, outline=outline)

    def _apply_geometry(self, width: int, height: int) -> None:
        screen_w = self.winfo_screenwidth()
        x = max(0, (screen_w - width) // 2)
        self.geometry(f"{width}x{height}+{x}+8")
        radius = 18 if not self.expanded and height <= 44 else 20
        pts = _rounded_rect_points(1, 1, max(10, width - 2), max(10, height - 2), radius)
        self.canvas.coords(self.shell_poly, *pts)
        self.canvas.itemconfigure(
            self.inner_win,
            width=max(20, width - 20),
            height=max(16, height - 10),
        )

    def _build_top_bar(self) -> None:
        self.top_bar = tk.Frame(self.inner, bg=_BG_SHELL, cursor="hand2")
        self.top_bar.pack(fill="x", pady=(1, 0))

        self.dot_lbl = tk.Label(
            self.top_bar, text="●", fg=_ACCENT, bg=_BG_SHELL,
            font=("Segoe UI", 9), cursor="hand2",
        )
        self.dot_lbl.pack(side="left")

        self.title_lbl = tk.Label(
            self.top_bar, text="NIMZ", fg=_TEXT_PRIMARY, bg=_BG_SHELL,
            font=("Segoe UI", 9, "bold"), cursor="hand2",
        )
        self.title_lbl.pack(side="left", padx=(4, 6))

        self.pill_badge = tk.Label(
            self.top_bar, text="", fg=_ACCENT_AMBER, bg=_BG_SHELL,
            font=("Consolas", 8, "bold"), cursor="hand2",
        )
        self.pill_badge.pack(side="left")

        self.status_lbl = tk.Label(
            self.top_bar, text="--:--", fg=_ACCENT_SKY, bg=_BG_SHELL,
            font=("Consolas", 9), cursor="hand2",
        )
        self.status_lbl.pack(side="right")

        for w in (self.top_bar, self.dot_lbl, self.title_lbl, self.pill_badge, self.status_lbl):
            w.bind("<Button-1>", lambda _e: self.toggle())

    def _build_deck(self) -> None:
        self.deck = tk.Frame(self.inner, bg=_BG_SHELL)

        # Navigation Tabs
        self.nav_bar = tk.Frame(self.deck, bg=_BG_CARD, pady=3, padx=4)
        self.nav_bar.pack(fill="x", pady=(6, 8))
        self.tab_buttons: dict[str, tk.Button] = {}
        for name in ("Overview", "Focus", "Shelf", "Controls"):
            btn = tk.Button(
                self.nav_bar,
                text=name,
                bd=0,
                padx=10,
                pady=3,
                font=("Segoe UI", 8, "bold"),
                cursor="hand2",
                command=lambda n=name: self.switch_tab(n),
            )
            btn.pack(side="left", expand=True, fill="x", padx=2)
            self.tab_buttons[name] = btn

        self.content_host = tk.Frame(self.deck, bg=_BG_SHELL)
        self.content_host.pack(fill="both", expand=True)

        self.tabs: dict[str, tk.Frame] = {}
        self._build_overview_tab()
        self._build_focus_tab()
        self._build_shelf_tab()
        self._build_controls_tab()
        self.switch_tab("Overview")

    def _build_overview_tab(self) -> None:
        frame = tk.Frame(self.content_host, bg=_BG_SHELL)
        self.tabs["Overview"] = frame

        # Media Control Card
        media_card = tk.Frame(frame, bg=_BG_CARD, padx=10, pady=8)
        media_card.pack(fill="x", pady=(0, 8))

        self.media_lbl = tk.Label(
            media_card, text="MEDIA  |  READY", fg=_TEXT_PRIMARY, bg=_BG_CARD,
            font=("Segoe UI", 8, "bold"), anchor="w",
        )
        self.media_lbl.pack(side="left", fill="x", expand=True)

        self.eq_lbl = tk.Label(
            media_card, text="▁ ▂ ▁", fg=_ACCENT, bg=_BG_CARD,
            font=("Consolas", 9),
        )
        self.eq_lbl.pack(side="left", padx=(0, 8))

        for label, cmd in (("|<<", media_prev), ("|>", self._on_play_pause), (">>|", media_next)):
            tk.Button(
                media_card, text=label, bg=_BG_ELEVATED, fg=_TEXT_PRIMARY,
                activebackground=_ACCENT, activeforeground="#000000",
                bd=0, padx=8, pady=3, font=("Consolas", 8, "bold"), cursor="hand2",
                command=cmd,
            ).pack(side="left", padx=2)

        # Telemetry Bars Card
        telem_card = tk.Frame(frame, bg=_BG_CARD, padx=10, pady=8)
        telem_card.pack(fill="both", expand=True)

        self.cpu_bar, self.cpu_val = self._make_meter(telem_card, "CPU", _ACCENT_SKY)
        self.ram_bar, self.ram_val = self._make_meter(telem_card, "RAM", _ACCENT)
        self.bat_bar, self.bat_val = self._make_meter(telem_card, "BAT", _ACCENT_AMBER)

        self.disk_lbl = tk.Label(
            telem_card, text="Disk Free: -- GB", fg=_TEXT_MUTED, bg=_BG_CARD,
            font=("Consolas", 8), anchor="w",
        )
        self.disk_lbl.pack(fill="x", pady=(6, 0))

    def _make_meter(self, parent: tk.Frame, label: str, color: str) -> tuple[tk.Canvas, tk.Label]:
        row = tk.Frame(parent, bg=_BG_CARD)
        row.pack(fill="x", pady=3)
        tk.Label(
            row, text=label, fg=_TEXT_MUTED, bg=_BG_CARD,
            font=("Consolas", 8, "bold"), width=4, anchor="w",
        ).pack(side="left")

        bar = tk.Canvas(row, height=8, bg=_BG_ELEVATED, highlightthickness=0)
        bar.pack(side="left", fill="x", expand=True, padx=(6, 8))
        bar.create_rectangle(0, 0, 0, 8, fill=color, width=0, tags="fill")

        val_lbl = tk.Label(
            row, text="--%", fg=_TEXT_PRIMARY, bg=_BG_CARD,
            font=("Consolas", 8), width=7, anchor="e",
        )
        val_lbl.pack(side="right")
        return bar, val_lbl

    def _update_meter(self, bar: tk.Canvas, val_lbl: tk.Label, pct: float | None, suffix: str = "%") -> None:
        w = max(1, bar.winfo_width() or 220)
        ratio = 0.0 if pct is None else max(0.0, min(1.0, pct / 100.0))
        bar.coords("fill", 0, 0, int(w * ratio), 8)
        val_lbl.config(text="--" if pct is None else f"{int(round(pct))}{suffix}")

    def _build_focus_tab(self) -> None:
        frame = tk.Frame(self.content_host, bg=_BG_SHELL)
        self.tabs["Focus"] = frame

        card = tk.Frame(frame, bg=_BG_CARD, padx=12, pady=12)
        card.pack(fill="both", expand=True)

        self.focus_mode_lbl = tk.Label(
            card, text="FOCUS SESSION", fg=_ACCENT, bg=_BG_CARD,
            font=("Segoe UI", 8, "bold"),
        )
        self.focus_mode_lbl.pack()

        self.focus_clock_lbl = tk.Label(
            card, text=self.timer.formatted(), fg=_TEXT_PRIMARY, bg=_BG_CARD,
            font=("Consolas", 26, "bold"),
        )
        self.focus_clock_lbl.pack(pady=(4, 8))

        ctrl_row = tk.Frame(card, bg=_BG_CARD)
        ctrl_row.pack(pady=(0, 8))
        self.focus_toggle_btn = tk.Button(
            ctrl_row, text="Start", bg=_ACCENT, fg="#000000",
            bd=0, padx=14, pady=5, font=("Segoe UI", 8, "bold"), cursor="hand2",
            command=self._toggle_focus,
        )
        self.focus_toggle_btn.pack(side="left", padx=4)
        tk.Button(
            ctrl_row, text="Reset", bg=_BG_ELEVATED, fg=_TEXT_PRIMARY,
            bd=0, padx=12, pady=5, font=("Segoe UI", 8, "bold"), cursor="hand2",
            command=self._reset_focus,
        ).pack(side="left", padx=4)

        preset_row = tk.Frame(card, bg=_BG_CARD)
        preset_row.pack()
        for mins, label in ((25, "25m Focus"), (15, "15m Sprint"), (5, "5m Break")):
            mode = "Break" if mins == 5 else "Focus"
            tk.Button(
                preset_row, text=label, bg=_BG_ELEVATED, fg=_TEXT_MUTED,
                bd=0, padx=8, pady=3, font=("Segoe UI", 8), cursor="hand2",
                command=lambda m=mins, md=mode: self._set_focus_preset(m, md),
            ).pack(side="left", padx=3)

    def _build_shelf_tab(self) -> None:
        frame = tk.Frame(self.content_host, bg=_BG_SHELL)
        self.tabs["Shelf"] = frame

        header = tk.Frame(frame, bg=_BG_SHELL)
        header.pack(fill="x", pady=(0, 4))
        tk.Label(
            header, text="CLIPBOARD SHELF (Click to re-copy)", fg=_TEXT_MUTED,
            bg=_BG_SHELL, font=("Segoe UI", 8, "bold"),
        ).pack(side="left")

        self.copy_feedback_lbl = tk.Label(
            header, text="", fg=_ACCENT, bg=_BG_SHELL,
            font=("Segoe UI", 8, "bold"),
        )
        self.copy_feedback_lbl.pack(side="right")

        self.clip_list = tk.Listbox(
            frame, bg=_BG_CARD, fg=_TEXT_PRIMARY, bd=0, highlightthickness=0,
            selectbackground=_ACCENT, selectforeground="#000000",
            font=("Consolas", 8), activestyle="none",
        )
        self.clip_list.pack(fill="both", expand=True)
        self.clip_list.bind("<<ListboxSelect>>", self._copy_selected_clip)

    def _build_controls_tab(self) -> None:
        frame = tk.Frame(self.content_host, bg=_BG_SHELL)
        self.tabs["Controls"] = frame

        vol_card = tk.Frame(frame, bg=_BG_CARD, padx=10, pady=8)
        vol_card.pack(fill="x", pady=(0, 8))
        tk.Label(
            vol_card, text="AUDIO", fg=_TEXT_MUTED, bg=_BG_CARD,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left")
        for label, cmd in (("Vol +", volume_up), ("Vol -", volume_down), ("Mute", volume_mute)):
            tk.Button(
                vol_card, text=label, bg=_BG_ELEVATED, fg=_TEXT_PRIMARY,
                bd=0, padx=10, pady=4, font=("Segoe UI", 8, "bold"), cursor="hand2",
                command=cmd,
            ).pack(side="right", padx=3)

        actions_card = tk.Frame(frame, bg=_BG_CARD, padx=10, pady=10)
        actions_card.pack(fill="both", expand=True)
        row1 = tk.Frame(actions_card, bg=_BG_CARD)
        row1.pack(fill="x", pady=(0, 6))
        for label, fg, cmd in (
            ("GitHub", _ACCENT_SKY, open_github_profile),
            ("PowerShell", _TEXT_PRIMARY, open_powershell),
            ("Lock PC", _ACCENT_AMBER, lock_screen),
        ):
            tk.Button(
                row1, text=label, bg=_BG_ELEVATED, fg=fg,
                bd=0, padx=10, pady=6, font=("Segoe UI", 8, "bold"), cursor="hand2",
                command=cmd,
            ).pack(side="left", expand=True, fill="x", padx=3)

        tk.Button(
            actions_card, text="Quit Nimz Notch", bg="#450A0A", fg="#FCA5A5",
            bd=0, pady=6, font=("Segoe UI", 8, "bold"), cursor="hand2",
            command=self.destroy,
        ).pack(fill="x", padx=3)

    def switch_tab(self, name: str) -> None:
        self.active_tab = name
        for tab_name, frame in self.tabs.items():
            if tab_name == name:
                frame.pack(fill="both", expand=True)
                self.tab_buttons[tab_name].config(bg=_ACCENT, fg="#000000")
            else:
                frame.pack_forget()
                self.tab_buttons[tab_name].config(bg=_BG_CARD, fg=_TEXT_MUTED)

    def toggle(self) -> None:
        self.expanded = not self.expanded
        if self.expanded:
            self.deck.pack(fill="both", expand=True)
            target_w, target_h = self.cfg.expanded_width, self.cfg.expanded_height
        else:
            self.deck.pack_forget()
            target_w, target_h = self.cfg.collapsed_width, self.cfg.collapsed_height
        self._set_hover(self._hovered)
        self._animate_to(target_w, target_h)

    def _animate_to(self, target_w: int, target_h: int) -> None:
        if self._anim_job is not None:
            self.after_cancel(self._anim_job)
            self._anim_job = None
        if self.cfg.animation_ms <= 0:
            self._cur_w, self._cur_h = float(target_w), float(target_h)
            self._apply_geometry(target_w, target_h)
            return
        self._anim_start_w = self._cur_w
        self._anim_start_h = self._cur_h
        self._anim_target_w = float(target_w)
        self._anim_target_h = float(target_h)
        self._anim_start_ts = time.perf_counter()
        self._step_animation()

    def _step_animation(self) -> None:
        elapsed_ms = (time.perf_counter() - self._anim_start_ts) * 1000.0
        progress = min(1.0, elapsed_ms / max(1, self.cfg.animation_ms))
        eased = _cubic_bezier_ease_out(progress)
        self._cur_w = self._anim_start_w + (self._anim_target_w - self._anim_start_w) * eased
        self._cur_h = self._anim_start_h + (self._anim_target_h - self._anim_start_h) * eased
        self._apply_geometry(int(round(self._cur_w)), int(round(self._cur_h)))
        if progress < 1.0:
            self._anim_job = self.after(16, self._step_animation)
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
                preview = item.replace("\n", " ")[:54]
                self.clip_list.insert(tk.END, preview)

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
