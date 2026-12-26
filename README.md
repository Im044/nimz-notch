# nimz-notch

An original, **MIT-licensed** Windows Dynamic Island / Floating Notch utility built from scratch in zero-dependency Python (`tkinter` + `ctypes`).

---

## Features
- **Always-on-Top Floating Notch Pill**: Sits cleanly at the top-center of your Windows desktop showing live time & battery.
- **Click-to-Expand Control Deck**:
  - **Live Telemetry**: RAM usage, free disk space, and battery/charging status.
  - **Clipboard Shelf**: Tracks your recent copied text snippets with 1-click re-copy.
  - **Quick Launch**: Instant buttons for **GitHub**, **PowerShell**, and **OpenJarvis**.
- **100% Original & Open Source (MIT)**: Written cleanly from scratch with zero copyrighted assets or external dependencies.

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
