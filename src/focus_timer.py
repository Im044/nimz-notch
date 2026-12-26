"""Focus / Pomodoro countdown timer state machine for Nimz Notch."""

from __future__ import annotations


class FocusTimer:
    """Manages Focus and Break countdown sessions."""

    def __init__(self, focus_minutes: int = 25, break_minutes: int = 5) -> None:
        self.focus_seconds = max(60, focus_minutes * 60)
        self.break_seconds = max(60, break_minutes * 60)
        self.mode: str = "Focus"
        self.remaining_seconds: int = self.focus_seconds
        self.total_seconds: int = self.focus_seconds
        self.running: bool = False

    def set_preset(self, minutes: int, label: str = "Focus") -> None:
        self.mode = label
        self.total_seconds = max(60, minutes * 60)
        self.remaining_seconds = self.total_seconds
        self.running = False

    def toggle(self) -> bool:
        if self.remaining_seconds <= 0:
            self.reset()
        self.running = not self.running
        return self.running

    def reset(self) -> None:
        self.running = False
        self.total_seconds = (
            self.break_seconds if self.mode == "Break" else self.focus_seconds
        )
        self.remaining_seconds = self.total_seconds

    def tick(self) -> bool:
        """Advance timer by 1 second when running. Returns True when it hits 0."""
        if not self.running:
            return False
        if self.remaining_seconds > 0:
            self.remaining_seconds -= 1
        if self.remaining_seconds <= 0:
            self.running = False
            return True
        return False

    def fraction_left(self) -> float:
        """Share of the current session still to run, from 1.0 down to 0.0."""
        return max(0.0, min(1.0, self.remaining_seconds / self.total_seconds))

    def formatted(self) -> str:
        mins, secs = divmod(max(0, self.remaining_seconds), 60)
        return f"{mins:02d}:{secs:02d}"
