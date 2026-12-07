"""Global show/hide shortcut (Windows RegisterHotKey)."""
from __future__ import annotations

import sys

from PySide6.QtCore import QAbstractNativeEventFilter

IS_WIN = sys.platform == "win32"
WM_HOTKEY = 0x0312
MOD = {"alt": 0x1, "ctrl": 0x2, "shift": 0x4, "meta": 0x8, "win": 0x8}
HOTKEY_ID = 0x5A11


def parse(seq: str):
    """'Ctrl+Alt+C' -> (modifiers, virtual-key) or None."""
    parts = [p.strip() for p in seq.split("+") if p.strip()]
    if len(parts) < 2:
        return None
    mods = 0
    for m in parts[:-1]:
        v = MOD.get(m.lower())
        if v is None:
            return None
        mods |= v
    key = parts[-1].upper()
    if len(key) == 1 and (key.isalpha() or key.isdigit()):
        return mods, ord(key)
    if key.startswith("F") and key[1:].isdigit() and 1 <= int(key[1:]) <= 12:
        return mods, 0x70 + int(key[1:]) - 1
    named = {"SPACE": 0x20, "HOME": 0x24, "END": 0x23, "INS": 0x2D, "DEL": 0x2E, "PGUP": 0x21, "PGDOWN": 0x22}
    return (mods, named[key]) if key in named else None


class _Filter(QAbstractNativeEventFilter):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def nativeEventFilter(self, event_type, message):
        if event_type == b"windows_generic_MSG":
            import ctypes
            from ctypes import wintypes
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                self.callback()
                return True, 0
        return False, 0


class GlobalHotkey:
    def __init__(self, app, callback):
        self.app = app
        self.filter = _Filter(callback)
        app.installNativeEventFilter(self.filter)
        self.active = False

    def set(self, seq: str):
        """(ok, message). An empty sequence just switches the shortcut off."""
        from .i18n import tr
        self.clear()
        if not seq:
            return True, tr("کلید میان‌بر خاموش است.", "Shortcut is off.")
        parsed = parse(seq)
        if not parsed:
            return False, tr("این ترکیب کلید پشتیبانی نمی‌شود. مثلاً Ctrl+Alt+C را امتحان کنید.",
                             "This key combination is not supported. Try something like Ctrl+Alt+C.")
        if not IS_WIN:
            return False, tr("کلید میان‌بر سراسری فقط در ویندوز کار می‌کند.", "The global shortcut only works on Windows.")
        import ctypes
        if not ctypes.windll.user32.RegisterHotKey(None, HOTKEY_ID, parsed[0] | 0x4000, parsed[1]):  # MOD_NOREPEAT
            return False, tr("این کلید میان‌بر را برنامه‌ی دیگری استفاده می‌کند؛ ترکیب دیگری انتخاب کنید.",
                             "Another program already uses this shortcut; choose a different one.")
        self.active = True
        return True, tr("کلید میان‌بر فعال شد: ", "Shortcut active: ") + seq

    def clear(self):
        if self.active and IS_WIN:
            import ctypes
            ctypes.windll.user32.UnregisterHotKey(None, HOTKEY_ID)
        self.active = False

    def shutdown(self):
        """Unregister and detach from the application (call before the app is destroyed)."""
        self.clear()
        try:
            self.app.removeNativeEventFilter(self.filter)
        except RuntimeError:
            pass
