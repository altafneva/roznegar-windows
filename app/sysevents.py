"""Windows notifications the widget reacts to at once: wallpaper changed, wake from sleep, display changed.

A native event filter looks at the messages Windows sends to the app's windows. The callbacks are queued on the Qt
event loop (never run inside the filter). Does nothing on other systems.
"""
from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QTimer

IS_WIN = sys.platform == "win32"

WM_DISPLAYCHANGE = 0x007E
WM_SETTINGCHANGE = 0x001A
WM_POWERBROADCAST = 0x0218
SPI_SETDESKWALLPAPER = 0x0014
PBT_APMRESUMESUSPEND = 0x0007
PBT_APMRESUMEAUTOMATIC = 0x0012


class _MSG(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("message", wintypes.UINT), ("wParam", wintypes.WPARAM),
                ("lParam", wintypes.LPARAM), ("time", wintypes.DWORD), ("pt", wintypes.POINT)]


def classify(message: int, wparam: int):
    """'wallpaper' | 'wake' | 'display' | None for a Windows message (kept separate so it can be tested anywhere)."""
    if message == WM_SETTINGCHANGE and wparam == SPI_SETDESKWALLPAPER:
        return "wallpaper"
    if message == WM_POWERBROADCAST and wparam in (PBT_APMRESUMEAUTOMATIC, PBT_APMRESUMESUSPEND):
        return "wake"
    if message == WM_DISPLAYCHANGE:
        return "display"
    return None


class SystemEvents(QAbstractNativeEventFilter):
    def __init__(self, on_wallpaper, on_wake, on_display=None):
        super().__init__()
        self._cb = {"wallpaper": on_wallpaper, "wake": on_wake, "display": on_display or on_wallpaper}

    def nativeEventFilter(self, event_type, message):
        if IS_WIN:
            try:
                if bytes(event_type) in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                    msg = ctypes.cast(int(message), ctypes.POINTER(_MSG)).contents
                    kind = classify(int(msg.message), int(msg.wParam))
                    if kind:
                        QTimer.singleShot(0, self._cb[kind])
            except Exception:  # noqa: BLE001 - a filter must never raise
                pass
        return False, 0
