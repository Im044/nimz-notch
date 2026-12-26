# nimz-notch (v3.0.0 Pro Edition)

An original, **MIT-licensed** Windows Dynamic Island & Floating Dock utility built from scratch in zero-dependency Python (`tkinter` + `ctypes`).

---

## Features (All Unlocked, Free & Open Source)
- **Attached or Floating Notch Shape**: Flush with the top screen edge (`Attached`) or pill-style (`Floating`), switchable live in Settings.
- **Hover or Click to Open**: Hover-to-expand with smooth debounce or click-to-toggle, with `cubic-bezier(0.22, 1, 0.36, 1)` easing (plus optional `110ms` Fast Animation & Minimal Pill).
- **Floating Bottom Glass Dock**: Always-on-top rounded bottom Dock with quick launchers (**Files**, **Browser**, **Terminal**, **GitHub**, **Settings**).
- **7-Tab Control Deck** (icon tabs along the top, with media, calendar and system widgets):
  - **Now**: Media playback controls (`|<<`, `|>`, `>>|`) + equalizer and live **CPU**, **RAM**, **Battery**, & **Disk Free** bars.
  - **Focus**: Pomodoro (`25m Focus`, `15m Sprint`, `5m Break`) + **Hydration Tracker** (`+1 Cup`).
  - **Daily**: Persistent **Task List** (add, double-click to toggle done, clear completed).
  - **Shelf**: **File Shelf** (park & launch files) + **Clipboard Shelf** with 1-click re-copy (`Copied ✓`).
  - **Tools**: Calculator, stopwatch and saved notes.
  - **Prompt**: Camera-aligned **Teleprompter** with Play/Pause, Top reset, and `1x`–`3x` scroll speed.
  - **More**: Audio volume (`Mute`, `Vol -`, `Vol +`), **Dock toggle**, **Settings**, **GitHub**, **PowerShell**, **Lock PC**, and **Quit**.
- **Themes**: `Glass`, `Retro`, `Black`, `Night`, `Lagoon`, and `Paper` — persisted in `~/.nimz-notch/state.json`.

---

## Quick Start (Windows)

Download and double-click `Update-Nimz-Notch.bat` to install or update (needs Git and Python 3.10+).
Errors are written to `~/.nimz-notch/error.log`.

Or set it up by hand:

```bash
git clone https://github.com/Im044/nimz-notch.git
cd nimz-notch
pip install pywebview
```

Double-click `Launch-Nimz-Notch.bat` or run:
```bash
python -m src.notch_app
```

### Run Tests
```bash
python -m unittest discover -s tests -v
```

---

## License
MIT — see [LICENSE](./LICENSE).
