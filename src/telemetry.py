"""Cross-platform system telemetry reader (zero external dependencies)."""

from __future__ import annotations

import ctypes
import platform
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class SystemSnapshot:
    time_str: str
    cpu_used_pct: float | None
    ram_used_pct: float | None
    disk_free_gb: float
    battery_pct: int | None
    charging: bool | None


_prev_cpu_times: tuple[int, int, int] | None = None


def _windows_cpu_pct() -> float | None:
    global _prev_cpu_times
    if platform.system() != "Windows":
        return None

    class FILETIME(ctypes.Structure):
        _fields_ = [("dwLowDateTime", ctypes.c_ulong), ("dwHighDateTime", ctypes.c_ulong)]

    def _to_int(ft: FILETIME) -> int:
        return (ft.dwHighDateTime << 32) | ft.dwLowDateTime

    idle_ft, kernel_ft, user_ft = FILETIME(), FILETIME(), FILETIME()
    if not ctypes.windll.kernel32.GetSystemTimes(
        ctypes.byref(idle_ft), ctypes.byref(kernel_ft), ctypes.byref(user_ft)
    ):
        return None

    idle = _to_int(idle_ft)
    kernel = _to_int(kernel_ft)
    user = _to_int(user_ft)

    if _prev_cpu_times is None:
        _prev_cpu_times = (idle, kernel, user)
        return 0.0

    prev_idle, prev_kernel, prev_user = _prev_cpu_times
    _prev_cpu_times = (idle, kernel, user)

    d_idle = idle - prev_idle
    d_total = (kernel - prev_kernel) + (user - prev_user)
    if d_total <= 0:
        return 0.0
    busy = max(0.0, min(100.0, (1.0 - (d_idle / d_total)) * 100.0))
    return round(busy, 1)


def _windows_memory_pct() -> float | None:
    if platform.system() != "Windows":
        return None

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    stat = MEMORYSTATUSEX()
    stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
        return float(stat.dwMemoryLoad)
    return None


def _windows_battery() -> tuple[int | None, bool | None]:
    if platform.system() != "Windows":
        return None, None

    class SYSTEM_POWER_STATUS(ctypes.Structure):
        _fields_ = [
            ("ACLineStatus", ctypes.c_ubyte),
            ("BatteryFlag", ctypes.c_ubyte),
            ("BatteryLifePercent", ctypes.c_ubyte),
            ("SystemStatusFlag", ctypes.c_ubyte),
            ("BatteryLifeTime", ctypes.c_ulong),
            ("BatteryFullLifeTime", ctypes.c_ulong),
        ]

    status = SYSTEM_POWER_STATUS()
    if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
        pct = None if status.BatteryLifePercent == 255 else int(status.BatteryLifePercent)
        charging = bool(status.ACLineStatus == 1)
        return pct, charging
    return None, None


def get_snapshot(root: Path = Path(".")) -> SystemSnapshot:
    disk = shutil.disk_usage(root)
    free_gb = round(disk.free / (1024**3), 1)
    cpu = _windows_cpu_pct()
    ram = _windows_memory_pct()
    bat_pct, charging = _windows_battery()
    return SystemSnapshot(
        time_str=datetime.now().strftime("%H:%M:%S"),
        cpu_used_pct=cpu,
        ram_used_pct=ram,
        disk_free_gb=free_gb,
        battery_pct=bat_pct,
        charging=charging,
    )
