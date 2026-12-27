"""Windows helpers: reading the current wallpaper (for the glass look) and start-with-Windows. No-ops elsewhere."""
import sys

IS_WIN = sys.platform == "win32"

SPI_SETDESKWALLPAPER = 0x0014
SPI_GETDESKWALLPAPER = 0x0073
SPIF_UPDATEINIFILE = 0x01
SPIF_SENDCHANGE = 0x02
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "Mawaqit"
OLD_APP_NAMES = ("Roznegar", "IranCalendarWidget")


def get_current_wallpaper() -> str:
    if not IS_WIN:
        return ""
    import ctypes
    buf = ctypes.create_unicode_buffer(520)
    ctypes.windll.user32.SystemParametersInfoW(SPI_GETDESKWALLPAPER, 520, buf, 0)
    return buf.value


def set_autostart(enable: bool, command: str) -> bool:
    if not IS_WIN:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                            winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as k:
            for old in OLD_APP_NAMES:     # remove the entries of the older, renamed versions
                try:
                    winreg.DeleteValue(k, old)
                except FileNotFoundError:
                    pass
            if enable:
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, command)
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def keep_visible(hwnd: int, bottom: bool) -> None:
    """If "Show desktop" (Win+D) minimised/cloaked the widget, bring it back without stealing focus."""
    if not IS_WIN:
        return
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    h = wintypes.HWND(hwnd)
    cloaked = ctypes.c_int(0)
    try:
        ctypes.windll.dwmapi.DwmGetWindowAttribute(h, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
    except Exception:  # noqa: BLE001
        pass
    if u.IsIconic(h) or not u.IsWindowVisible(h) or cloaked.value:
        u.ShowWindow(h, 4)                                   # SW_SHOWNOACTIVATE
        # HWND_BOTTOM = 1, HWND_TOPMOST = -1; NOSIZE|NOMOVE|NOACTIVATE|SHOWWINDOW
        u.SetWindowPos(h, wintypes.HWND(1 if bottom else -1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010 | 0x0040)
    elif not bottom:
        # "Keep on top": Windows can drop the topmost flag (seen after the widget's own right-click menu closed,
        # since the desktop owns the widget). Put it back without activating the widget.
        try:
            ex = int(_user32().GetWindowLongPtrW(h, -20) or 0)  # GWL_EXSTYLE
            if not ex & 0x8:                                    # WS_EX_TOPMOST
                u.SetWindowPos(h, wintypes.HWND(-1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
        except Exception:  # noqa: BLE001
            pass


def attach_to_desktop(hwnd: int) -> bool:
    """Make the desktop (Progman) the *owner* of the widget window. Owned windows are not minimised by
    "Show desktop" (Win+D) and stay above the wallpaper/icons. Returns True if the owner is set."""
    if not IS_WIN:
        return False
    try:
        from ctypes import wintypes
        u = _user32()
        prog = u.FindWindowW("Progman", None)
        if not prog:
            return False
        GWLP_HWNDPARENT = -8
        if u.GetWindowLongPtrW(wintypes.HWND(hwnd), GWLP_HWNDPARENT) != prog:
            u.SetWindowLongPtrW(wintypes.HWND(hwnd), GWLP_HWNDPARENT, prog)
        return True
    except Exception:  # noqa: BLE001
        return False


def set_dark_titlebar(hwnd: int, dark: bool) -> None:
    """Dark / light caption of a window (Windows 10 1809+ / 11)."""
    if not IS_WIN:
        return
    import ctypes
    val = ctypes.c_int(1 if dark else 0)
    for attr in (20, 19):                    # DWMWA_USE_IMMERSIVE_DARK_MODE (new / old value)
        try:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attr, ctypes.byref(val), ctypes.sizeof(val))
        except Exception:  # noqa: BLE001
            pass


def set_caption_colors(hwnd: int, caption: str, text: str, border: str) -> None:
    """Title bar, title text and window edge in the theme's colours ('#RRGGBB'). Windows 11; Windows 10 ignores it."""
    if not IS_WIN:
        return
    import ctypes
    for attr, col in ((35, caption), (36, text), (34, border)):    # DWMWA_CAPTION_COLOR, _TEXT_COLOR, _BORDER_COLOR
        h = col.lstrip("#")
        val = ctypes.c_uint32(int(h[4:6] + h[2:4] + h[0:2], 16))   # COLORREF = 0x00BBGGRR
        try:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attr, ctypes.byref(val), ctypes.sizeof(val))
        except Exception:  # noqa: BLE001
            pass


_U32 = None


def _user32():
    """user32 with the function signatures set up once (they used to be set on every call, many times a second)."""
    global _U32
    if _U32 is None:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        u.WindowFromPoint.argtypes = [wintypes.POINT]
        u.WindowFromPoint.restype = wintypes.HWND
        u.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        u.GetAncestor.restype = wintypes.HWND
        u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        u.FindWindowW.restype = wintypes.HWND
        u.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
        u.GetWindowLongPtrW.restype = ctypes.c_void_p
        u.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        u.SetWindowLongPtrW.restype = ctypes.c_void_p
        _U32 = u
    return _U32


def window_under_cursor(hwnd: int) -> bool:
    """True if `hwnd` is the top-level window directly under the mouse pointer (not covered by another program's
    window). Used so a tile hidden behind other windows does not open when the mouse passes over that spot."""
    if not IS_WIN:
        return True
    try:
        import ctypes
        from ctypes import wintypes
        u = _user32()
        pt = wintypes.POINT()
        if not u.GetCursorPos(ctypes.byref(pt)):
            return True
        h = u.WindowFromPoint(pt)
        if not h:
            return True
        root = u.GetAncestor(h, 2)                   # GA_ROOT
        return int(root or h) == int(hwnd)
    except Exception:  # noqa: BLE001 - when in doubt, behave as if it is under the pointer
        return True


def covered_by_other_program(taskbar_covers: bool = False) -> bool:
    """True if the window right under the mouse pointer is a normal window of ANOTHER program (so the pointer is not
    really on our calendar even if it is inside its rectangle). The desktop, the taskbar and our own windows
    (tooltips, menus, dialogs) do not count; the taskbar counts only with taskbar_covers. False whenever unsure."""
    if not IS_WIN:
        return False
    try:
        import ctypes
        import os
        from ctypes import wintypes
        u = _user32()
        pt = wintypes.POINT()
        if not u.GetCursorPos(ctypes.byref(pt)):
            return False
        h = u.WindowFromPoint(pt)
        if not h:
            return False
        root = u.GetAncestor(h, 2) or h                # GA_ROOT
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(wintypes.HWND(root), ctypes.byref(pid))
        if pid.value == 0 or pid.value == os.getpid():
            return False
        buf = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(wintypes.HWND(root), buf, 64)
        if buf.value in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            return taskbar_covers              # the taskbar is above a calendar kept behind windows / reaching under it
        return buf.value not in ("Progman", "WorkerW")
    except Exception:  # noqa: BLE001
        return False


def left_button_down():
    """Is the primary mouse button held down right now, asked from Windows itself (None on other systems).
    Qt can miss the button's release after a window drag started with startSystemMove, so it is not used here."""
    if not IS_WIN:
        return None
    try:
        u = _user32()
        vk = 0x02 if u.GetSystemMetrics(23) else 0x01         # SM_SWAPBUTTON -> VK_RBUTTON, else VK_LBUTTON
        v = u.GetAsyncKeyState(vk)
        if v & 0x0001:                     # (each read clears this "pressed since" bit: keep it for left_pressed_since)
            global _PRESSED_SINCE
            _PRESSED_SINCE = True
        return bool(v & 0x8000)
    except Exception:  # noqa: BLE001
        return None



def left_pressed_since() -> bool:
    """Was the primary button pressed since the last call (catches a click shorter than the hover check's 30 ms)?
    Windows keeps this per thread and calls it unreliable, so it is only a hint. False on other systems."""
    global _PRESSED_SINCE
    if not IS_WIN:
        return False
    left_button_down()
    v, _PRESSED_SINCE = _PRESSED_SINCE, False
    return v


_PRESSED_SINCE = False

FIREWALL_RULE = "Mawaqit phone sync"
OLD_FIREWALL_RULE = "Roznegar phone sync"


def firewall_commands(port: int, program: str = "") -> str:
    """netsh commands that let the phone reach the sync server on the local network (any network profile, local subnet only).
    When the app runs as Mawaqit.exe, Windows' own block rules for it (made when its firewall question was cancelled) are removed first."""
    cmds = [f'netsh advfirewall firewall delete rule name="{FIREWALL_RULE}"',
            f'netsh advfirewall firewall delete rule name="{OLD_FIREWALL_RULE}"']
    prog = ""
    if program and program.lower().endswith((APP_NAME.lower() + ".exe", "roznegar.exe")):
        cmds.append(f'netsh advfirewall firewall delete rule name=all dir=in program="{program}"')
        prog = f' program="{program}"'     # a rule for the program also stops Windows asking again
    cmds.append(f'netsh advfirewall firewall add rule name="{FIREWALL_RULE}" dir=in action=allow{prog} protocol=TCP '
                f'localport={int(port)} remoteip=localsubnet profile=any')
    return " & ".join(cmds)


def allow_through_firewall(port: int, program: str = "") -> bool:
    """Asks Windows (UAC prompt) to add the firewall rule. False if not on Windows or the user said no."""
    if not IS_WIN:
        return False
    import ctypes
    args = "/c " + firewall_commands(port, program)
    r = ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", args, None, 0)
    return int(r) > 32
