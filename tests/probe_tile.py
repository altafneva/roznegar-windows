"""Probe (real Windows only): tile mode opened and used in many real ways (real mouse clicks, drags, menus, touch),
then left alone. Reports which ways leave the calendar stuck open. Writes JSON to the path given as argv[1]."""
import ctypes
import json
import os
import sys
import tempfile
import time
import traceback
from ctypes import wintypes
from datetime import date
from pathlib import Path

os.environ["ROZNEGAR_DATA"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QPoint, QPointF, QTimer  # noqa: E402
from PySide6.QtGui import QCursor  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from app.controller import Controller  # noqa: E402

u = ctypes.windll.user32
OUT = sys.argv[1] if len(sys.argv) > 1 else "probe.json"
results = []


def wait(s):
    end = time.monotonic() + s
    while time.monotonic() < end:
        QApplication.processEvents()
        QTest.qWait(3)


def wait_until(cond, limit):
    t0 = time.monotonic()
    while time.monotonic() - t0 < limit:
        if cond():
            return time.monotonic() - t0
        QApplication.processEvents()
        QTest.qWait(3)
    return None


def move(p):
    u.SetCursorPos(int(p.x()), int(p.y()))
    wait(0.03)


def click(p, down=0x2, up=0x4, gap=0.05):
    move(p)
    u.mouse_event(down, 0, 0, 0, 0)
    wait(gap)
    u.mouse_event(up, 0, 0, 0, 0)
    wait(0.05)


def cursor_win():
    pt = wintypes.POINT()
    u.GetCursorPos(ctypes.byref(pt))
    return (pt.x, pt.y)


# ---- touch injection
class POINTER_INFO(ctypes.Structure):
    _fields_ = [("pointerType", ctypes.c_uint32), ("pointerId", ctypes.c_uint32), ("frameId", ctypes.c_uint32),
                ("pointerFlags", ctypes.c_uint32), ("sourceDevice", wintypes.HANDLE), ("hwndTarget", wintypes.HWND),
                ("ptPixelLocation", wintypes.POINT), ("ptHimetricLocation", wintypes.POINT),
                ("ptPixelLocationRaw", wintypes.POINT), ("ptHimetricLocationRaw", wintypes.POINT),
                ("dwTime", wintypes.DWORD), ("historyCount", ctypes.c_uint32), ("InputData", ctypes.c_int32),
                ("dwKeyStates", wintypes.DWORD), ("PerformanceCount", ctypes.c_uint64),
                ("ButtonChangeType", ctypes.c_int)]


class POINTER_TOUCH_INFO(ctypes.Structure):
    _fields_ = [("pointerInfo", POINTER_INFO), ("touchFlags", ctypes.c_uint32), ("touchMask", ctypes.c_uint32),
                ("rcContact", wintypes.RECT), ("rcContactRaw", wintypes.RECT), ("orientation", ctypes.c_uint32),
                ("pressure", ctypes.c_uint32)]


TOUCH_OK = False


def touch_init():
    global TOUCH_OK
    try:
        TOUCH_OK = bool(u.InitializeTouchInjection(1, 3))
    except Exception:  # noqa: BLE001
        TOUCH_OK = False
    return TOUCH_OK


def _touch(p, flags):
    ti = POINTER_TOUCH_INFO()
    ti.pointerInfo.pointerType = 2
    ti.pointerInfo.pointerId = 0
    ti.pointerInfo.pointerFlags = flags
    ti.pointerInfo.ptPixelLocation = wintypes.POINT(int(p.x()), int(p.y()))
    ti.touchMask = 0x7
    ti.rcContact = wintypes.RECT(int(p.x()) - 2, int(p.y()) - 2, int(p.x()) + 2, int(p.y()) + 2)
    ti.orientation = 90
    ti.pressure = 32000
    return bool(u.InjectTouchInput(1, ctypes.byref(ti)))


def tap(p):
    a = _touch(p, 0x2 | 0x4 | 0x10000)
    wait(0.06)
    b = _touch(p, 0x40000)
    wait(0.1)
    return a and b


def main():
    app = QApplication(sys.argv)
    ctrl = Controller(app)
    w = ctrl.widget
    s = ctrl.ss.data
    scr = app.primaryScreen().availableGeometry()
    away = QPoint(scr.left() + 40, scr.bottom() - 40)
    away2 = QPoint(scr.center().x(), scr.bottom() - 60)
    for i in range(20):
        ctrl.store.add(date.today().replace(day=1 + i % 28), f"note {i}")

    def setup(on_bottom):
        s.always_on_bottom = on_bottom
        s.position, s.pos_side = "top", "right"
        s.tile_mode, s.autohide, s.hide_delay = True, False, 1.0
        w._apply_flags()
        ctrl._settings_changed()
        move(away)
        w._tile_close()
        wait_until(lambda: w._tk == 0.0, 3)
        wait(0.3)

    def is_open():
        return w._tk == 1.0

    def is_closed():
        return w._tk == 0.0

    def state():
        dlgs = [type(x).__name__ for x in QApplication.topLevelWidgets() if x.isVisible() and isinstance(x, QDialog)]
        from app import winapi
        return {"tk": w._tk, "tk_target": w._tk_target, "cursor_qt": [QCursor.pos().x(), QCursor.pos().y()],
                "cursor_win": cursor_win(), "geom": [w.x(), w.y(), w.width(), w.height()],
                "press_pos": w._press_pos is not None, "drag_started": w._drag_started,
                "popup": QApplication.activePopupWidget() is not None, "dialogs": dlgs,
                "button_down": w._button_down(), "covered": winapi.covered_by_other_program(),
                "t_away": w._t_away, "visible": w.isVisible(), "user_hidden": w.user_hidden}

    def open_by_hover():
        move(w.geometry().center())
        return wait_until(is_open, 3) is not None

    def empty_spot():
        g = w.geometry()
        for yy in range(8, g.height() - 8, 6):
            for xx in range(8, g.width() - 8, 6):
                if w._hit(w._logical(QPointF(xx, yy))) is None:
                    return w.mapToGlobal(QPoint(xx, yy))
        return None

    def day_spot():
        r, d = w._cells[len(w._cells) // 2]
        return w.mapToGlobal(QPoint(int(r.center().x() * w.sc + w._coff.x()), int(r.center().y() * w.sc + w._coff.y())))

    def run(name, on_bottom, action, leave=lambda: move(away), close_limit=4.0):
        rec = {"name": name, "on_bottom": on_bottom}
        try:
            setup(on_bottom)
            rec["opened"] = bool(action())
            rec["after_action"] = state()
            leave()
            t = wait_until(is_closed, close_limit)
            rec["closed"] = t is not None
            rec["close_s"] = t
            if t is None:
                rec["stuck_state"] = state()
        except Exception:  # noqa: BLE001
            rec["error"] = traceback.format_exc()
        # clean up
        for x in QApplication.topLevelWidgets():
            if isinstance(x, QDialog) and x.isVisible():
                x.close()
        if QApplication.activePopupWidget() is not None:
            QApplication.activePopupWidget().close()
        w._press_pos = None
        w._drag_started = False
        results.append(rec)
        print(json.dumps(rec, default=str))
        sys.stdout.flush()

    def a_hover():
        return open_by_hover()

    def a_click_tile():
        click(w.geometry().center())
        return wait_until(is_open, 3) is not None

    def a_click_day():
        ok = open_by_hover()
        click(day_spot())
        return ok

    def a_click_empty():
        ok = open_by_hover()
        p = empty_spot()
        if p is None:
            return "no empty spot"
        click(p)
        wait(0.3)
        return ok

    def a_drag_calendar():
        ok = open_by_hover()
        p = empty_spot()
        move(p)
        u.mouse_event(0x2, 0, 0, 0, 0)
        wait(0.1)
        for k in range(10):
            u.SetCursorPos(p.x() - 4 * k, p.y() + 3 * k)
            wait(0.03)
        u.mouse_event(0x4, 0, 0, 0, 0)
        wait(0.8)
        return ok

    def a_double_day():
        ok = open_by_hover()
        p = day_spot()
        move(p)
        for _ in range(2):
            u.mouse_event(0x2, 0, 0, 0, 0)
            u.mouse_event(0x4, 0, 0, 0, 0)
            wait(0.04)
        wait(0.6)
        for x in QApplication.topLevelWidgets():
            if isinstance(x, QDialog) and x.isVisible():
                x.close()
        wait(0.2)
        return ok

    def a_wheel():
        ok = open_by_hover()
        move(day_spot())
        u.mouse_event(0x800, 0, 0, 120, 0)
        wait(0.2)
        u.mouse_event(0x800, 0, 0, (-120) & 0xFFFFFFFF, 0)
        wait(0.2)
        return ok

    def a_menu_escape():
        ok = open_by_hover()
        QTimer.singleShot(600, lambda: (u.keybd_event(0x1B, 0, 0, 0), u.keybd_event(0x1B, 0, 2, 0)))
        click(day_spot(), 0x8, 0x10)
        wait(1.0)
        return ok

    def a_menu_click_outside():
        ok = open_by_hover()
        QTimer.singleShot(600, lambda: (u.SetCursorPos(away2.x(), away2.y()), u.mouse_event(0x2, 0, 0, 0, 0),
                                        u.mouse_event(0x4, 0, 0, 0, 0)))
        click(day_spot(), 0x8, 0x10)
        wait(1.0)
        return ok

    def a_converter():
        ok = open_by_hover()
        ctrl.open_date_tools(0) if hasattr(ctrl, "open_date_tools") else w.dateToolsRequested.emit(0)
        wait(0.5)
        for x in QApplication.topLevelWidgets():
            if isinstance(x, QDialog) and x.isVisible():
                x.close()
        wait(0.2)
        return ok

    def a_settings():
        ok = open_by_hover()
        w.settingsRequested.emit()
        wait(0.5)
        for x in QApplication.topLevelWidgets():
            if isinstance(x, QDialog) and x.isVisible():
                x.close()
        wait(0.2)
        return ok

    def a_click_desktop_after():
        ok = open_by_hover()
        return ok

    for on_bottom in (False, True):
        run("hover", on_bottom, a_hover)
        run("click tile", on_bottom, a_click_tile)
        run("click day", on_bottom, a_click_day)
        run("click empty spot", on_bottom, a_click_empty)
        run("drag open calendar", on_bottom, a_drag_calendar)
        run("double-click day + note closed", on_bottom, a_double_day)
        run("wheel", on_bottom, a_wheel)
        run("right-click menu + Esc", on_bottom, a_menu_escape)
        run("right-click menu + click outside", on_bottom, a_menu_click_outside)
        run("converter opened+closed", on_bottom, a_converter)
        run("settings opened+closed", on_bottom, a_settings)
        run("hover then click on desktop", on_bottom, a_click_desktop_after, leave=lambda: click(away))

    rec = {"name": "touch init", "ok": touch_init()}
    results.append(rec)
    print(rec)
    if TOUCH_OK:
        for on_bottom in (False, True):
            def a_tap():
                ok = tap(w.geometry().center())
                r = wait_until(is_open, 3) is not None
                return {"inject": ok, "open": r, "cursor_after_tap": cursor_win()}

            def a_tap_day():
                tap(w.geometry().center())
                r = wait_until(is_open, 3) is not None
                tap(day_spot())
                return {"open": r, "cursor_after_tap": cursor_win()}
            run("touch tap tile, then nothing", on_bottom, a_tap, leave=lambda: None, close_limit=6)
            run("touch tap tile, then tap desktop", on_bottom, a_tap, leave=lambda: tap(away))
            run("touch tap tile+day, then nothing", on_bottom, a_tap_day, leave=lambda: None, close_limit=6)
            run("touch tap tile+day, then tap desktop", on_bottom, a_tap_day, leave=lambda: tap(away))
            run("touch tap tile, then mouse away", on_bottom, a_tap, leave=lambda: move(away))

    Path(OUT).write_text(json.dumps(results, indent=1, default=str), encoding="utf-8")
    bad = [r["name"] + (" (bottom)" if r.get("on_bottom") else "") for r in results
           if "closed" in r and not r["closed"]]
    print("STUCK:", bad)
    return 0


if __name__ == "__main__":
    sys.exit(main())
