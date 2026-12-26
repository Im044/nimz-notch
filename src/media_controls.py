"""Zero-dependency Windows media, volume, and system actions."""

from __future__ import annotations

import ctypes
import platform
import subprocess
import webbrowser

_VK_VOLUME_MUTE = 0xAD
_VK_VOLUME_DOWN = 0xAE
_VK_VOLUME_UP = 0xAF
_VK_MEDIA_NEXT = 0xB0
_VK_MEDIA_PREV = 0xB1
_VK_MEDIA_PLAY_PAUSE = 0xB3
_KEYEVENTF_KEYUP = 0x0002


def _send_vk(vk_code: int) -> bool:
    if platform.system() != "Windows":
        return False
    user32 = ctypes.windll.user32
    user32.keybd_event(vk_code, 0, 0, 0)
    user32.keybd_event(vk_code, 0, _KEYEVENTF_KEYUP, 0)
    return True


def media_play_pause() -> bool:
    return _send_vk(_VK_MEDIA_PLAY_PAUSE)


def media_next() -> bool:
    return _send_vk(_VK_MEDIA_NEXT)


def media_prev() -> bool:
    return _send_vk(_VK_MEDIA_PREV)


def volume_mute() -> bool:
    return _send_vk(_VK_VOLUME_MUTE)


def volume_down() -> bool:
    return _send_vk(_VK_VOLUME_DOWN)


def volume_up() -> bool:
    return _send_vk(_VK_VOLUME_UP)


def lock_screen() -> bool:
    if platform.system() != "Windows":
        return False
    return bool(ctypes.windll.user32.LockWorkStation())


def open_github_profile(username: str = "Im044") -> None:
    webbrowser.open(f"https://github.com/{username}")


def open_powershell() -> None:
    if platform.system() == "Windows":
        subprocess.Popen(["cmd", "/c", "start", "powershell"])
