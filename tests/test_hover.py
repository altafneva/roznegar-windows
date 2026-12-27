"""Hover open / close with the app's REAL timers (nothing is called by hand): the mouse is moved like a person would
and the test waits, as on the desktop. Tile mode and auto-hide, many cycles, edge cases.
Usage: python tests/test_hover.py"""
import os
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

if not (sys.platform == "win32" and os.environ.get("ROZNEGAR_REAL_MOUSE") == "1"):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ROZNEGAR_DATA"] = tempfile.mkdtemp()
os.environ["MAWAQIT_NO_FIRSTRUN"] = "1"           # (the 1.5 first-run questions have their own test)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QPoint, QRect, Qt  # noqa: E402
from PySide6.QtGui import QFont, QFontDatabase  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QMenu  # noqa: E402

from app import widget as widget_mod  # noqa: E402
from app.controller import Controller  # noqa: E402
from app.util import resource_path  # noqa: E402

# On Windows with ROZNEGAR_REAL_MOUSE=1 the real mouse pointer is moved (SetCursorPos) and the app reads it as usual
REAL = sys.platform == "win32" and os.environ.get("ROZNEGAR_REAL_MOUSE") == "1"
SCREEN = QRect(0, 0, 1920, 1040)
AWAY = QPoint(900, 900)


class _CursorMeta(type):
    @property
    def p(cls):
        return cls._p

    @p.setter
    def p(cls, value):
        cls._p = QPoint(value)
        if REAL:
            import ctypes
            ctypes.windll.user32.SetCursorPos(int(value.x()), int(value.y()))


class Cursor(metaclass=_CursorMeta):
    _p = QPoint(-5000, -5000)

    @staticmethod
    def pos():
        return Cursor._p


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


def diag(w):
    """What the hover check sees (printed when something fails on a real desktop)."""
    from PySide6.QtGui import QCursor
    from app import winapi
    out = {"cursor_qt": QCursor.pos(), "geometry": w.geometry(), "visible_rect": w._tile_visible_rect(),
           "isVisible": w.isVisible(), "user_hidden": w.user_hidden, "tk": w._tk, "tk_target": w._tk_target,
           "t_hover": w._t_hover, "button_down": w._button_down(), "poll": w._tile_poll.isActive()}
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        pt = wintypes.POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
        out["cursor_win"] = (pt.x, pt.y)
        out["under_cursor"] = winapi.window_under_cursor(int(w.winId()))
        u = winapi._user32()
        h = u.WindowFromPoint(pt)
        root = u.GetAncestor(h, 2) if h else None
        buf = ctypes.create_unicode_buffer(64)
        if root:
            u.GetClassNameW(root, buf, 64)
        out["window_at_point"] = (int(h or 0), int(root or 0), buf.value, "ours=", int(w.winId()))
        out["covered"] = winapi.covered_by_other_program()
        GWL_EXSTYLE = -20
        ex_ours = u.GetWindowLongPtrW(wintypes.HWND(int(w.winId())), GWL_EXSTYLE) or 0
        ex_root = u.GetWindowLongPtrW(wintypes.HWND(root), GWL_EXSTYLE) or 0 if root else 0
        out["topmost_ours"] = bool(int(ex_ours) & 0x8)
        out["topmost_window_at_point"] = bool(int(ex_root) & 0x8)
        out["flags_qt_on_top"] = bool(w.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
    for k, v in out.items():
        print(f"    {k}: {v}")


def must(cond, limit, msg, w):
    t = wait_until(cond, limit)
    if t is None:
        print(f"  FAILED: {msg}")
        diag(w)
        raise AssertionError(msg)
    return t


def main():
    app = QApplication(sys.argv)
    for n in ("Regular", "Medium", "SemiBold", "Bold"):
        QFontDatabase.addApplicationFont(str(resource_path(f"fonts/Vazirmatn-{n}.ttf")))
    app.setFont(QFont("Vazirmatn", 10))
    global SCREEN, AWAY
    if not REAL:
        widget_mod.QCursor = Cursor
        from app import winapi
        winapi.window_under_cursor = lambda hwnd: True
        winapi.covered_by_other_program = lambda *a, **k: False
        winapi.left_button_down = lambda: None
    ctrl = Controller(app)
    w = ctrl.widget
    if REAL:
        SCREEN = app.primaryScreen().availableGeometry()
        AWAY = QPoint(SCREEN.left() + 40, SCREEN.bottom() - 40)
        print(f"  real mouse on a {SCREEN.width()}x{SCREEN.height()} screen")
    else:
        w._avail = lambda: SCREEN
        w._screen_rect = lambda: SCREEN
    s = ctrl.ss.data
    for i in range(40):                                   # a realistic amount of notes
        ctrl.store.add(date.today().replace(day=1 + i % 28), f"note {i}")

    if REAL:
        s.always_on_bottom = False      # the runner's own terminal window would cover a widget kept behind windows
    s.position, s.pos_side = "top", "right"
    s.tile_mode, s.autohide, s.hide_delay = True, False, 1.0
    ctrl._settings_changed()
    wait(0.1)
    assert (w.width(), w.height()) == (96, 96)
    tile = QRect(w.geometry())
    on_tile = tile.center()
    full = (w._full_w, w._full_h)
    assert w._tile_poll.isActive(), "the tile's hover timer must run"

    def is_open():
        # (the height can change with the month shown: Dey 1405 and Bahman 1405 have different numbers of weeks)
        return w._tk == 1.0 and w.width() == full[0] and w.height() > 200

    def is_closed():
        return w._tk == 0.0 and (w.width(), w.height()) == (96, 96)

    # --- many hover / leave cycles, two hide delays
    opens, closes = [], []
    for delay in (1.0, 0.0, 0.5):
        s.hide_delay = delay
        for _ in range(10):
            Cursor.p = on_tile
            t = wait_until(is_open, 2.0)
            if t is None:
                diag(w)
            assert t is not None, f"did not open (delay {delay})"
            opens.append(t)
            # move around inside the open calendar for a while: must stay open
            g = w.geometry()
            for k in range(6):
                Cursor.p = QPoint(g.left() + 20 + k * (g.width() - 40) // 5, g.top() + 20 + k * (g.height() - 40) // 5)
                wait(0.05)
            assert is_open(), "closed while the mouse was on it"
            Cursor.p = AWAY
            t = wait_until(is_closed, delay + 2.0)
            if t is None:
                diag(w)
            assert t is not None, f"did not close after the mouse left (delay {delay})"
            assert t >= delay - 0.05, f"closed too early: {t:.2f}s < {delay}s"
            closes.append(t - delay)
            assert w.geometry().topLeft() == tile.topLeft(), "the tile moved"
    print(f"  opened {len(opens)}x: slowest {max(opens) * 1000:.0f} ms (0.15 s rest + 0.30 s animation)")
    print(f"  closed {len(closes)}x: slowest {max(closes) * 1000:.0f} ms after the hide-delay")
    assert max(opens) < 0.75 and max(closes) < 0.6

    s.hide_delay = 0.4
    # --- a quick pass over the tile does not open it
    Cursor.p = on_tile
    wait(0.07)
    Cursor.p = AWAY
    wait(0.5)
    assert is_closed(), "a quick pass opened it"

    # --- leaving while it is still growing: it finishes opening, then closes
    Cursor.p = on_tile
    must(lambda: w._tk_target == 1.0, 1.0, "no opening started", w)
    wait(0.08)
    Cursor.p = AWAY
    must(is_closed, 3.0, "stuck open after leaving during the opening animation", w)

    # --- coming back while it shrinks opens it again
    Cursor.p = on_tile
    must(is_open, 2.0, "did not open on hover", w)
    Cursor.p = AWAY
    must(lambda: w._tk_target == 0.0 and 0.0 < w._tk < 1.0, 2.0, "no closing started", w)
    Cursor.p = on_tile
    must(is_open, 2.0, "did not re-open when the mouse came back", w)
    Cursor.p = AWAY
    must(is_closed, 3.0, "did not close", w)

    # --- a press whose release never arrives (a popup took the mouse) does not keep it open
    Cursor.p = on_tile
    must(is_open, 2.0, "did not open on hover", w)
    w._press_pos, w._press_t, w._press_hit = QPoint(50, 50).toPointF(), time.monotonic(), "prev"
    real_down = w._button_down
    w._button_down = lambda: False
    Cursor.p = AWAY
    must(is_closed, 3.0, "a lost mouse release kept the calendar open", w)
    w._button_down = real_down
    assert w._press_pos is None

    # --- a quick real click still works (the stale-press cleanup must not eat it)
    Cursor.p = on_tile
    must(is_open, 2.0, "did not open on hover", w)
    rect = w._nav["next"]
    pt = QPoint(int(rect.center().x() * w.sc), int(rect.center().y() * w.sc))
    before = (w.vy, w.vm)
    Cursor.p = w.mapToGlobal(pt)
    QTest.mousePress(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pt)
    wait(0.1)                                          # the hover timer runs between press and release
    QTest.mouseRelease(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pt)
    assert (w.vy, w.vm) != before, "click on the month arrow was lost"
    w.go_today()

    # --- a right-click menu keeps it open while shown, then it closes
    menu = QMenu(w)
    menu.addAction("x")
    menu.popup(w.mapToGlobal(QPoint(30, 30)))
    wait(0.05)
    Cursor.p = AWAY
    wait(0.8)
    if QApplication.activePopupWidget() is not None:
        assert is_open(), "closed while its menu was open"
    menu.close()
    must(is_closed, 3.0, "stuck open after the menu closed", w)

    # --- notes changing (a phone sync) while it is open keeps it open, and it still closes
    Cursor.p = on_tile
    must(is_open, 2.0, "did not open on hover", w)
    ctrl.store.add(date.today(), "from phone")
    ctrl._phone_changed_notes()
    wait(0.1)
    assert is_open()
    Cursor.p = AWAY
    must(is_closed, 3.0, "did not close", w)

    # --- a dialog opened from the calendar keeps it open; closing the dialog lets it close
    Cursor.p = on_tile
    must(is_open, 2.0, "did not open on hover", w)
    ctrl.open_note(date.today())
    Cursor.p = AWAY
    wait(1.0)
    assert is_open(), "closed while the note window was open"
    ctrl._note_dlg.close()
    must(is_closed, 3.0, "stuck open after the note window closed", w)

    # --- a minimised window of ours does not keep it open
    Cursor.p = on_tile
    must(is_open, 2.0, "did not open on hover", w)
    ctrl.open_note(date.today())
    wait(0.2)
    ctrl._note_dlg.showMinimized()
    Cursor.p = AWAY
    must(is_closed, 3.0, "a minimised note window kept the calendar open", w)
    ctrl._note_dlg.close()

    # --- a click somewhere else closes it at once (no waiting for the hide-delay)
    s.hide_delay = 3.0
    Cursor.p = on_tile
    must(is_open, 2.0, "did not open on hover", w)
    Cursor.p = AWAY
    wait(0.1)
    if REAL:
        import ctypes
        ctypes.windll.user32.mouse_event(0x2, 0, 0, 0, 0)
        wait(0.06)
        ctypes.windll.user32.mouse_event(0x4, 0, 0, 0, 0)
    else:
        down = [False]
        real_down = w._button_down
        w._button_down = lambda: down[0]
        wait(0.05)
        down[0] = True
        wait(0.08)
        down[0] = False
    t = must(is_closed, 1.2, "a click elsewhere did not close the calendar", w)
    print(f"  click elsewhere closed it in {t * 1000:.0f} ms")
    if not REAL:
        w._button_down = real_down
    # ...but a click ON the calendar does not
    Cursor.p = on_tile
    must(is_open, 2.0, "did not open on hover", w)
    rect = w._nav["next"]
    pt = QPoint(int(rect.center().x() * w.sc), int(rect.center().y() * w.sc))
    Cursor.p = w.mapToGlobal(pt)
    QTest.mouseClick(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pt)
    wait(0.6)
    assert is_open(), "a click on the calendar closed it"
    w.go_today()
    Cursor.p = AWAY
    must(is_closed, 5.0, "did not close", w)
    s.hide_delay = 0.4

    # --- auto-hide mode: slides away after the delay, comes back at the screen edge
    s.tile_mode, s.autohide, s.hide_delay = False, True, 0.3
    ctrl._settings_changed()
    wait(0.3)
    g = w.geometry()
    inside = g.center()
    edge = QPoint(SCREEN.right(), g.center().y())
    hides, shows = [], []
    for _ in range(8):
        Cursor.p = inside
        wait(0.2)
        Cursor.p = AWAY
        t = wait_until(lambda: w._ah_shown == 0.0, 3.0)
        assert t is not None, "auto-hide did not slide away"
        hides.append(t)
        Cursor.p = edge
        t = wait_until(lambda: w._ah_shown == 1.0, 3.0)
        assert t is not None, "auto-hide did not come back at the edge"
        shows.append(t)
    print(f"  auto-hide: hid 8x (slowest {max(hides) * 1000:.0f} ms), came back 8x (slowest {max(shows) * 1000:.0f} ms)")
    # a waiting reminder popup does not keep the auto-hidden widget out
    from datetime import datetime
    from app.reminder import ReminderPopup
    pop = ReminderPopup(ctrl.store.notes[0], date.today(), datetime.now())
    pop.show()
    Cursor.p = AWAY
    must(lambda: w._ah_shown == 0.0, 3.0, "a reminder popup kept the auto-hide widget out", w)
    pop.close()
    s.autohide = False
    ctrl._settings_changed()
    print("hover test OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
