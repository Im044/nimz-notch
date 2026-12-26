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
    ram_used_pct: float | None
    disk_free_gb: float
    battery_pct: int | None
    charging: bool | None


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
            ("ACLineStatus", ctypes.c_byte),
            ("BatteryFlag", ctypes.c_byte),
            ("BatteryLifePercent", ctypes.c_byte),
            ("SystemStatusFlag", ctypes.c_byte),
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
    ram = _windows_memory_pct()
    bat_pct, charging = _windows_battery()
    return SystemSnapshot(
        time_str=datetime.now().strftime("%H:%M:%S"),
        ram_used_pct=ram,
        disk_free_gb=free_gb,
        battery_pct=bat_pct,
        charging=charging,
    )
