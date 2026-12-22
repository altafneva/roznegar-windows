"""Real Windows only: the tile-mode calendar is opened and used in many real ways (real mouse clicks, drags, menus,
wheel, dialogs, touch taps), then the mouse goes away. Every way must let it shrink back to the tile.
Usage: python tests/test_tile_real.py [results.json]   (exit code 1 if any way leaves it stuck open)"""
import ctypes
import faulthandler
import threading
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
os.environ["MAWAQIT_NO_FIRSTRUN"] = "1"           # (the 1.5 first-run questions have their own test)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QObject, QPoint, QPointF, QRect, QTimer, Qt, Signal  # noqa: E402
from PySide6.QtGui import QCursor  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from app.controller import Controller  # noqa: E402

u = ctypes.windll.user32
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.gettempdir(), "tile_real.json")
results = []


def wait(s):
    time.sleep(s)


def wait_until(cond, limit):
    t0 = time.monotonic()
    while time.monotonic() - t0 < limit:
        if M(cond):
            return time.monotonic() - t0
        time.sleep(0.01)
    return None


class _Main(QObject):
    sig = Signal(object)

    def __init__(self):
        super().__init__()
        self.sig.connect(self._run, Qt.ConnectionType.QueuedConnection)

    def _run(self, job):
        fn, box, ev = job
        try:
            box.append(fn())
        except Exception:  # noqa: BLE001
            box.append(None)
            traceback.print_exc()
        ev.set()


_MAIN = None


def M(fn, timeout=10):
    """Run fn on the Qt (main) thread and return its result."""
    box, ev = [], threading.Event()
    _MAIN.sig.emit((fn, box, ev))
    if not ev.wait(timeout):
        return "TIMEOUT(main thread busy)"
    return box[0]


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


class Skip(Exception):
    pass


def winapi_under(p):
    """Is our widget the window Windows finds at screen point p?"""
    from app import winapi
    w32 = winapi._user32()
    h = w32.WindowFromPoint(wintypes.POINT(int(p.x()), int(p.y())))
    root = w32.GetAncestor(h, 2) if h else None
    return int(root or h or 0) == int(_WIDGET.winId())


_WIDGET = None


def touch_hold(p, secs, to=None):
    """Finger down at p, held (and moved to `to` if given) for secs, then lifted."""
    _touch(p, 0x2 | 0x4 | 0x10000)
    steps = max(1, int(secs / 0.03))
    for k in range(steps):
        q = p if to is None else QPoint(p.x() + (to.x() - p.x()) * (k + 1) // steps,
                                        p.y() + (to.y() - p.y()) * (k + 1) // steps)
        _touch(q, 0x2 | 0x4 | 0x20000)
        time.sleep(0.03)
    _touch(p if to is None else to, 0x40000)
    time.sleep(0.1)


def tap(p):
    a = _touch(p, 0x2 | 0x4 | 0x10000)
    wait(0.06)
    b = _touch(p, 0x40000)
    wait(0.1)
    return a and b


def main():
    global _MAIN
    faulthandler.dump_traceback_later(900, exit=True)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    _MAIN = _Main()
    global _WIDGET
    ctrl = Controller(app)
    w = ctrl.widget
    _WIDGET = w
    s = ctrl.ss.data
    scr = app.primaryScreen().availableGeometry()
    away = QPoint(scr.left() + 40, scr.bottom() - 40)
    away2 = QPoint(scr.center().x(), scr.bottom() - 60)
    for i in range(20):
        ctrl.store.add(date.today().replace(day=1 + i % 28), f"note {i}")

    def close_all():
        for x in QApplication.topLevelWidgets():
            if isinstance(x, QDialog) and x.isVisible():
                x.close()
        if QApplication.activePopupWidget() is not None:
            QApplication.activePopupWidget().close()

    def setup(on_bottom):
        def f():
            s.always_on_bottom = on_bottom
            s.position, s.pos_side = "top", "right"
            s.tile_mode, s.autohide, s.hide_delay = True, False, 1.0
            w._apply_flags()
            ctrl._settings_changed()
        M(f)
        move(away)
        M(w._tile_close)
        wait_until(lambda: w._tk == 0.0, 3)
        wait(0.3)

    def is_open():
        return w._tk == 1.0

    def is_closed():
        return w._tk == 0.0

    def state():
        def f():
            dlgs = [type(x).__name__ for x in QApplication.topLevelWidgets() if x.isVisible() and isinstance(x, QDialog)]
            from app import winapi
            return {"tk": w._tk, "tk_target": w._tk_target, "cursor_qt": [QCursor.pos().x(), QCursor.pos().y()],
                    "cursor_win": cursor_win(), "geom": [w.x(), w.y(), w.width(), w.height()],
                    "press_pos": w._press_pos is not None, "drag_started": w._drag_started,
                    "popup": QApplication.activePopupWidget() is not None, "dialogs": dlgs,
                    "button_down": w._button_down(), "covered": winapi.covered_by_other_program(),
                    "t_away": w._t_away, "visible": w.isVisible(), "user_hidden": w.user_hidden,
                    "active_window": type(QApplication.activeWindow()).__name__}
        return M(f)

    def geom():
        return M(lambda: QRect(w.geometry()))

    def force_open():
        """The runner's desktop sometimes has an invisible window over the tile when the widget is kept behind
        windows, so hover / click cannot open it there; open it directly then (closing is what is tested)."""
        M(w._tile_open)
        return "forced" if wait_until(is_open, 3) is not None else False

    def open_by_hover():
        move(geom().center())
        return True if wait_until(is_open, 3) is not None else force_open()

    def empty_spot():
        def f():
            g = w.geometry()
            for yy in range(8, g.height() - 8, 6):
                for xx in range(8, g.width() - 8, 6):
                    if w._hit(w._logical(QPointF(xx, yy))) is None:
                        return w.mapToGlobal(QPoint(xx, yy))
            return None
        return M(f)

    def day_spot():
        def f():
            r, d = w._cells[len(w._cells) // 2]
            return w.mapToGlobal(QPoint(int(r.center().x() * w.sc + w._coff.x()),
                                        int(r.center().y() * w.sc + w._coff.y())))
        return M(f)

    def run(name, on_bottom, action, leave=lambda: move(away), close_limit=4.0, must_close=True, min_open=0.0):
        rec = {"name": name, "on_bottom": on_bottom, "must_close": must_close}
        try:
            setup(on_bottom)
            rec["opened"] = action()
            if not rec["opened"] or (isinstance(rec["opened"], dict) and not rec["opened"].get("ok", rec["opened"].get("open", True))):
                rec["error"] = "did not open"
            rec["after_action"] = state()
            leave()
            t = wait_until(is_closed, close_limit)
            rec["closed"] = t is not None
            rec["close_s"] = t
            if t is not None and t < min_open:
                rec["error"] = f"closed too soon ({t:.1f} s < {min_open} s)"
            if t is not None:
                wait(1.5)
                if not M(is_closed):
                    rec["error"] = "opened again by itself after closing"
            if t is None:
                rec["stuck_state"] = state()
                rec["geom_after"] = str(geom())
        except Skip as ex:
            rec["skipped"] = str(ex)
            rec.pop("error", None)
            rec.pop("closed", None)
        except Exception:  # noqa: BLE001
            rec["error"] = traceback.format_exc()
        u.mouse_event(0x4, 0, 0, 0, 0)
        u.keybd_event(0x1B, 0, 0, 0)
        u.keybd_event(0x1B, 0, 2, 0)
        wait(0.2)
        M(close_all)
        def clean():
            w._press_pos = None
            w._drag_started = False
        M(clean)
        results.append(rec)
        print(json.dumps(rec, default=str))
        sys.stdout.flush()
        Path(OUT).write_text(json.dumps(results, indent=1, default=str), encoding="utf-8")

    def a_hover():
        return open_by_hover()

    def a_click_tile():
        click(geom().center())
        return True if wait_until(is_open, 3) is not None else force_open()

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
        wait(0.5)
        return ok

    def a_click_empty_slow():
        ok = open_by_hover()
        p = empty_spot()
        click(p, gap=0.25)
        wait(0.5)
        return ok

    def a_drag_calendar():
        ok = open_by_hover()
        p = empty_spot()
        move(p)
        u.mouse_event(0x2, 0, 0, 0, 0)
        wait(0.15)
        for k in range(10):
            u.SetCursorPos(p.x() - 4 * k, p.y() + 3 * k)
            wait(0.03)
        u.mouse_event(0x4, 0, 0, 0, 0)
        wait(0.8)
        return ok

    def a_double_day():
        ok = open_by_hover()
        move(day_spot())
        for _ in range(2):
            u.mouse_event(0x2, 0, 0, 0, 0)
            wait(0.02)
            u.mouse_event(0x4, 0, 0, 0, 0)
            wait(0.04)
        wait(0.6)
        st = state()
        M(close_all)
        wait(0.2)
        return {"ok": ok, "dialogs_before_close": st.get("dialogs") if isinstance(st, dict) else st}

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
        click(day_spot(), 0x8, 0x10)
        wait(0.6)
        st = state()
        u.keybd_event(0x1B, 0, 0, 0)
        u.keybd_event(0x1B, 0, 2, 0)
        wait(0.3)
        return {"ok": ok, "popup_was": st.get("popup") if isinstance(st, dict) else st}

    def a_menu_click_outside():
        ok = open_by_hover()
        click(day_spot(), 0x8, 0x10)
        wait(0.6)

        def outside():
            # a spot on the desktop that is neither the calendar nor the menu (a tall month pushes the menu down to
            # where away2 is)
            pop = QApplication.activePopupWidget()
            left = min(w.geometry().left(), pop.geometry().left() if pop is not None else 10 ** 6)
            return QPoint(max(scr.left() + 20, left - 60), away2.y())
        click(M(outside))
        wait(0.3)
        return ok

    def a_menu_converter():
        ok = open_by_hover()
        M(lambda: ctrl.open_date_tools(0))
        wait(0.5)
        M(close_all)
        wait(0.2)
        return ok

    def a_settings():
        ok = open_by_hover()
        M(ctrl.open_settings)
        wait(0.5)
        M(close_all)
        wait(0.2)
        return ok

    def a_settings_x():
        """open settings, close it with a real click on its X button"""
        ok = open_by_hover()
        M(ctrl.open_settings)
        wait(0.7)
        g = M(lambda: QRect(ctrl._settings_dlg.frameGeometry()) if ctrl._settings_dlg else None)
        if g is not None:
            click(QPoint(g.right() - 20, g.top() + 15))
            wait(0.5)
        return {"ok": ok, "dlg_left": M(lambda: ctrl._settings_dlg is not None)}

    def a_click_desktop_after():
        return open_by_hover()

    def a_hover_long():
        ok = open_by_hover()
        g = geom()
        for k in range(30):
            move(QPoint(g.left() + 30 + (k * 37) % (g.width() - 60), g.top() + 30 + (k * 53) % (g.height() - 60)))
            wait(0.1)
        return ok

    def a_move_out_slowly():
        ok = open_by_hover()
        return ok

    def leave_slowly():
        g = geom()
        p = g.center()
        while p.x() > away.x():
            p = QPoint(p.x() - 15, min(p.y() + 10, away.y()))
            move(p)
        move(away)

    def leave_offscreen():
        move(QPoint(scr.right() + 1, scr.top() + 5))    # top-right corner, beyond the available area

    def leave_taskbar():
        g, full = geom(), M(lambda: QRect(app.primaryScreen().geometry()))
        move(QPoint(g.center().x(), full.bottom() - 5))      # under the calendar if it reaches the taskbar

    scen = [
        ("hover", a_hover, None),
        ("hover long inside", a_hover_long, None),
        ("leave slowly", a_move_out_slowly, leave_slowly),
        ("leave to top-right corner", a_hover, leave_offscreen),
        ("click tile", a_click_tile, None),
        ("click day", a_click_day, None),
        ("click empty spot", a_click_empty, None),
        ("click empty spot slow", a_click_empty_slow, None),
        ("drag open calendar", a_drag_calendar, None),
        ("double-click day + note closed", a_double_day, None),
        ("wheel", a_wheel, None),
        ("right-click menu + Esc", a_menu_escape, None),
        ("right-click menu + click outside", a_menu_click_outside, None),
        ("converter opened+closed", a_menu_converter, None),
        ("settings opened+closed", a_settings, None),
        ("settings closed with X", a_settings_x, None),
        ("hover then click on desktop", a_click_desktop_after, lambda: click(away)),
    ]

    def click_away_fast():
        M(lambda: setattr(s, "hide_delay", 4.0))
        click(away)

    def worker():
        try:
            results.append({"screen": str(M(lambda: QRect(app.primaryScreen().geometry()))), "avail": str(scr)})
            for on_bottom in (False, True):
                for name, act, lv in scen:
                    run(name, on_bottom, act, **({"leave": lv} if lv else {}))
                # the mouse on the taskbar under a tall calendar (kept behind windows, so the taskbar is on top)
                if on_bottom:
                    run("leave to the taskbar under the calendar", on_bottom, a_hover, leave=leave_taskbar)
                # a click elsewhere closes it without waiting for the (here 4 s) hide-delay
                run("click elsewhere closes at once", on_bottom, a_click_tile, leave=click_away_fast, close_limit=1.2)
            rec = {"name": "touch init", "ok": touch_init()}
            results.append(rec)
            print(rec)
            if TOUCH_OK:
                def a_tap():
                    c = geom().center()
                    ok = tap(c)
                    r = wait_until(is_open, 3) is not None
                    if not r and not M(lambda: winapi_under(c)):
                        # the runner's desktop sometimes has an invisible window over a widget kept behind windows:
                        # the finger then never reaches the tile (checked: the tile is not the window under it)
                        raise Skip("the tap did not reach the tile (another window is over it on this runner)")
                    return {"inject": ok, "open": r, "cursor_after_tap": cursor_win()}
                def a_tap_day():
                    r = a_tap()
                    tap(day_spot())
                    wait(0.3)
                    return {**r, "open_after_day_tap": M(is_open)}

                def a_tap_hold_menu():
                    r = a_tap()
                    touch_hold(day_spot(), 1.4)
                    wait(0.6)
                    r["menu"] = M(lambda: QApplication.activePopupWidget() is not None)
                    return r

                def a_touch_drag():
                    r = a_tap()
                    p = empty_spot()
                    g0 = geom()
                    touch_hold(p, 0.6, QPoint(p.x() + 30, p.y() + 30))
                    wait(0.5)
                    r["moved_by"] = str(geom().topLeft() - g0.topLeft())
                    r["open_after_drag"] = M(is_open)
                    return r

                def a_tap_then_mouse():
                    r = a_tap()
                    g = geom()
                    for k in range(20):
                        move(QPoint(g.left() + 40 + k * 9, g.top() + 60 + k * 11))
                        wait(0.1)
                    r["open_while_mouse_on_it"] = M(is_open)
                    return r

                for on_bottom in (False, True):
                    run("touch: tap tile, then nothing (shrinks after 8 s)", on_bottom, a_tap,
                        leave=lambda: None, close_limit=12, min_open=6.5)
                    run("touch: tap tile, tap a day, then nothing", on_bottom, a_tap_day,
                        leave=lambda: None, close_limit=12, min_open=6.5)
                    run("touch: tap tile, then tap desktop (at once)", on_bottom, a_tap, leave=lambda: tap(away),
                        close_limit=1.2)
                    run("touch: press-and-hold menu, then tap desktop", on_bottom, a_tap_hold_menu,
                        leave=lambda: (tap(away), wait(0.3), tap(away)), close_limit=3)
                    run("touch: drag the open calendar, then nothing", on_bottom, a_touch_drag,
                        leave=lambda: None, close_limit=12)
                    run("touch: tap tile, then mouse on it, then mouse away", on_bottom, a_tap_then_mouse)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        finally:
            Path(OUT).write_text(json.dumps(results, indent=1, default=str), encoding="utf-8")
            bad = [r["name"] + (" (on desktop)" if r.get("on_bottom") else "") for r in results
                   if ("closed" in r and not r["closed"] and r.get("must_close")) or "error" in r]
            skipped = [r["name"] + (" (on desktop)" if r.get("on_bottom") else "") for r in results if "skipped" in r]
            if skipped:
                print("SKIPPED (runner desktop blocked the input):", skipped)
            print("STUCK OPEN:", bad)
            print("tile real mouse/touch test", "FAILED" if bad else "OK")
            sys.stdout.flush()
            os._exit(1 if bad else 0)

    QTimer.singleShot(500, lambda: threading.Thread(target=worker, daemon=True).start())
    app.exec()
    return 0


if __name__ == "__main__":
    sys.exit(main())
