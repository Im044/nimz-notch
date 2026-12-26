# nimz-notch (v2.0.0)

An original, **MIT-licensed** Windows Dynamic Island / Floating Notch utility built from scratch in zero-dependency Python (`tkinter` + `ctypes`).

---

## What's New in v2.0.0
- **Rounded Dynamic Island Pill**: True capsule/rounded corners via transparent-key canvas masking (`#0B1120` obsidian shell with `#14B8A6` teal hover/active border).
- **Interruptible Easing Animation**: Smooth `cubic-bezier(0.22, 1, 0.36, 1)` expand/collapse transitions (~220ms at 60 FPS).
- **4-Tab Control Deck**:
  - **Overview**: Media playback controls (`|<<`, `|>`, `>>|`) with equalizer + live **CPU**, **RAM**, **Battery**, and **Disk Free** meter bars.
  - **Focus**: Pomodoro & sprint countdown timer (`25m Focus`, `15m Sprint`, `5m Break`) with live countdown badge in the collapsed pill.
  - **Shelf**: In-memory **Clipboard Shelf** with 1-click re-copy and in-place `"Copied ✓"` feedback.
  - **Controls**: Audio volume (`Mute`, `Vol -`, `Vol +`), **GitHub**, **PowerShell**, **Lock PC**, and **Quit**.
- **100% Original & Open Source (MIT)**: Zero copyrighted assets or external dependencies.

---

## Quick Start (Windows)

```bash
git clone https://github.com/Im044/nimz-notch.git
cd nimz-notch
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

## Branches
- `main` — Stable release branch
- `dev` — Active development branch

## License
MIT — see [LICENSE](./LICENSE).
