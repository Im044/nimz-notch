"""Start the real app on Windows, open it, and fail on any error. Run: python tests/smoke_windows.py"""

import faulthandler
import json
import logging
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["USERPROFILE"] = tempfile.mkdtemp()  # keep the real settings untouched

import webview
from PIL import ImageGrab

from src import notch_app

problems: list[str] = []
shots = ROOT / "smoke-shots"
shots.mkdir(exist_ok=True)


class Collect(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        if record.levelno >= logging.ERROR:
            problems.append("log: " + record.getMessage()[:300])


logging.getLogger("pywebview").addHandler(Collect())


def check(name: str, ok: bool, detail: object = "") -> None:
    if not ok:
        problems.append(name)
    print(("PASS " if ok else "FAIL ") + name, ascii(detail), flush=True)


def run() -> None:
    try:
        win = webview.windows[0]
        check("page loaded", win.events.loaded.wait(60))
        time.sleep(6)
        size = lambda: json.loads(win.evaluate_js("JSON.stringify([innerWidth, innerHeight])"))
        check("closed size", abs(size()[0] - 260) <= 4, size())
        battery = win.evaluate_js("document.getElementById('pillBat').textContent")
        check("battery text", "-" not in battery, battery)
        ImageGrab.grab().save(shots / "closed.png")
        win.evaluate_js("setExpanded(true)")
        time.sleep(4)
        check("open size", abs(size()[0] - 640) <= 4 and abs(size()[1] - 260) <= 4, size())
        ImageGrab.grab().save(shots / "open.png")
        text = "nimz \u2713 copy test"
        notch_app._set_clipboard_text(text)
        time.sleep(1)
        got = notch_app._get_clipboard_text()
        check("clipboard round trip", got == text, repr(got))
        settings = subprocess.Popen([sys.executable, "-m", "src.settings_app"], cwd=ROOT, stderr=subprocess.PIPE, text=True)
        time.sleep(10)
        check("settings window stays open", settings.poll() is None)
        ImageGrab.grab().save(shots / "settings.png")
        settings.terminate()
        err = settings.communicate(timeout=20)[1]
        check("settings has no errors", "Traceback" not in err and "[pywebview] Error" not in err, err[-600:])
        global finished
        finished = True
    except Exception as exc:  # report, then still close the app
        check("smoke run", False, repr(exc))
    finally:
        for w in list(webview.windows):
            w.destroy()


def watchdog() -> None:
    print("FAIL app hung", flush=True)
    os._exit(2)


timer = threading.Timer(150, watchdog)
timer.daemon = True
timer.start()
faulthandler.dump_traceback_later(170, exit=True)
finished = False
real_start = webview.start
webview.start = lambda *a, **kw: real_start(run, **kw)
notch_app.main()
if not finished:
    problems.append("test did not reach the end")
print("problems:", problems, flush=True)
os._exit(1 if problems else 0)
