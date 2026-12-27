"""Headless test of tile mode (96 / 256 px tile, hover/click opening, closing, corners, settings) and of the
Windows wallpaper / wake notifications. Usage: python tests/test_tile.py [output_dir_for_preview_pngs]"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ROZNEGAR_DATA"] = tempfile.mkdtemp()
os.environ["MAWAQIT_NO_FIRSTRUN"] = "1"           # (the 1.5 first-run questions have their own test)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QPoint, QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from app import sysevents, widget as widget_mod  # noqa: E402
from app.controller import Controller  # noqa: E402
from app.dialogs import SettingsDialog  # noqa: E402
from app.util import resource_path  # noqa: E402

SCREEN = QRect(0, 0, 1920, 1040)


class FakeCursor:
    pos_value = QPoint(-5000, -5000)

    @staticmethod
    def pos():
        return FakeCursor.pos_value


def wait(app, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        QTest.qWait(5)


def main(outdir=None):
    app = QApplication(sys.argv)
    for n in ("Regular", "Medium", "SemiBold", "Bold"):
        QFontDatabase.addApplicationFont(str(resource_path(f"fonts/Vazirmatn-{n}.ttf")))
    app.setFont(QFont("Vazirmatn", 10))
    widget_mod.QCursor = FakeCursor
    # the pointer is simulated here, so Windows must not be asked where the real one is (test_hover.py does that)
    from app import winapi
    winapi.window_under_cursor = lambda hwnd: True
    winapi.covered_by_other_program = lambda *a, **k: False
    winapi.left_button_down = lambda: None
    ctrl = Controller(app)
    w = ctrl.widget
    w._avail = lambda: SCREEN
    w._screen_rect = lambda: SCREEN
    s = ctrl.ss.data

    # --- the Windows notifications are recognised
    assert sysevents.classify(0x001A, 0x0014) == "wallpaper"
    assert sysevents.classify(0x001A, 0) is None
    assert sysevents.classify(0x0218, 0x0012) == "wake" and sysevents.classify(0x0218, 0x0007) == "wake"
    assert sysevents.classify(0x0218, 0x0004) is None
    assert sysevents.classify(0x007E, 0) == "display"
    w.wallpaper_changed()
    w.woke_from_sleep()                       # must not fail on any system

    # --- turning tile mode on switches auto-hide off, window becomes the 96 px tile
    s.autohide = True
    s.position = "custom"
    w.move(1300, 80)
    app.processEvents()
    s.tile_mode, s.autohide = True, False
    ctrl._settings_changed()
    app.processEvents()
    assert (w.width(), w.height()) == (96, 96), (w.width(), w.height())
    assert w._tk == 0.0 and not w._ah_active()
    full_w, full_h = w._full_w, w._full_h
    assert full_w > 400 and full_h > 500

    # --- hover for 0.15 s opens it, a quick pass does not
    FakeCursor.pos_value = QPoint(w.x() + 10, w.y() + 10)
    w._tile_check()
    wait(app, 0.05)
    w._tile_check()
    assert w._tk_target == 0.0, "opened before 0.15 s"
    FakeCursor.pos_value = QPoint(-5000, -5000)
    w._tile_check()
    assert w._t_hover is None
    FakeCursor.pos_value = QPoint(w.x() + 10, w.y() + 10)
    w._tile_check()
    wait(app, 0.2)
    w._tile_check()
    assert w._tk_target == 1.0
    wait(app, 0.15)
    assert 0.0 < w._tk < 1.0 or w._tk == 1.0
    wait(app, 0.5)
    assert w._tk == 1.0 and (w.width(), w.height()) == (full_w, full_h), (w.width(), w.height())
    # the tile sat at the top right: the calendar grew down and to the left from the same corner
    assert w._anc == (1, 0)
    tile = w._tile_rect()
    assert w.geometry().right() == tile.right() and w.geometry().top() == tile.top()
    # the full calendar works normally while open
    before = (w.vy, w.vm)
    from PySide6.QtCore import QEvent
    rect = w._nav["next"]
    QTest.mouseClick(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(int(rect.center().x() * w.sc), int(rect.center().y() * w.sc)))
    assert (w.vy, w.vm) != before

    # --- stays open while the mouse is on it or while a dialog is open; closes after the hide-delay
    s.hide_delay = 0.2
    FakeCursor.pos_value = QPoint(w.x() + 100, w.y() + 200)
    for _ in range(20):
        w._tile_check()
        wait(app, 0.03)
    assert w._tk_target == 1.0
    FakeCursor.pos_value = QPoint(-5000, -5000)
    dlg = QDialog()
    dlg.show()
    app.processEvents()
    for _ in range(25):
        w._tile_check()
        wait(app, 0.03)
    assert w._tk_target == 1.0, "closed while a dialog was open"
    dlg.close()
    dlg.deleteLater()
    app.processEvents()
    w._tile_check()
    wait(app, 0.1)
    w._tile_check()
    assert w._tk_target == 1.0, "closed before the hide-delay"
    wait(app, 0.15)
    w._tile_check()
    assert w._tk_target == 0.0
    wait(app, 0.5)
    assert w._tk == 0.0 and (w.width(), w.height()) == (96, 96)

    def open_then_leave():
        w._tile_open()
        wait(app, 0.5)
        assert w._tk == 1.0
        FakeCursor.pos_value = QPoint(-5000, -5000)
        for _ in range(12):
            w._tile_check()
            wait(app, 0.03)

    # --- a click on an empty spot of the open calendar (no drag) must not keep it open
    open_then_leave_pt = QPoint(int(w._full_w / 2), int(8 * w.sc))
    w._tile_open()
    wait(app, 0.5)
    assert w._hit(w._logical(open_then_leave_pt)) is None
    QTest.mousePress(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, open_then_leave_pt)
    assert w._drag_started
    QTest.mouseRelease(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, open_then_leave_pt)
    FakeCursor.pos_value = QPoint(-5000, -5000)
    for _ in range(12):
        w._tile_check()
        wait(app, 0.03)
    assert not w._drag_started and w._tk_target == 0.0, "a plain click kept the calendar open"
    wait(app, 0.5)

    # --- a waiting reminder popup does not keep it open; an open Settings window does
    from datetime import date as _date, datetime as _dt
    from app.reminder import ReminderPopup
    pop = ReminderPopup(ctrl.store.add(_date.today(), "r"), _date.today(), _dt.now())
    pop.show()
    open_then_leave()
    assert w._tk_target == 0.0, "a reminder popup kept the calendar open"
    pop.close()
    wait(app, 0.5)
    sdlg = SettingsDialog(ctrl)
    sdlg.show()
    open_then_leave()
    assert w._tk_target == 1.0, "Settings is open: the calendar should stay open"
    sdlg.close()
    for _ in range(12):
        w._tile_check()
        wait(app, 0.03)
    assert w._tk_target == 0.0
    wait(app, 0.5)

    # --- a click opens at once (no 0.15 s wait)
    s.hide_delay = 5.0                        # (the mouse is not really over the window in this headless test)
    QTest.mouseClick(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(40, 40))
    assert w._tk_target == 1.0
    wait(app, 0.5)
    assert w._tk == 1.0
    w._tile_close()
    wait(app, 0.5)

    # --- 256 px tile, bottom-left corner: grows up and to the right
    s.tile_size = "xlarge"
    s.position = "custom"
    ctrl._settings_changed()
    app.processEvents()
    assert (w.width(), w.height()) == (256, 256)
    w._tile_pos = QPoint(30, SCREEN.bottom() + 1 - 256 - 30)
    w._tile_set_anchor()
    w._tile_apply_geometry()
    assert w._anc == (0, 1)
    w._tile_open()
    wait(app, 0.6)
    g, tr = w.geometry(), w._tile_rect()
    assert g.left() == tr.left() and g.bottom() == tr.bottom() and g.height() == w._full_h, (g, tr, w._full_h, w._tk, w._anc)
    # dragging the open calendar moves the tile with it
    w.move(w.x() + 100, w.y() - 50)
    app.processEvents()
    assert w._tile_pos == QPoint(tr.x() + 100, tr.y() - 50), (w._tile_pos, tr)
    w._tile_close()
    wait(app, 0.5)
    assert w.geometry().topLeft() == w._tile_pos and w.width() == 256

    # --- settings dialog: tile and auto-hide exclude each other, size choice only active in tile mode
    dlg = SettingsDialog(ctrl)
    dlg.changed.connect(ctrl._settings_changed)        # (the controller does this when it opens the dialog)
    dlg.cb_tile.setChecked(False)
    assert not s.tile_mode and not dlg.tile_size.isEnabled()
    dlg._cbs["autohide"].setChecked(True)
    assert s.autohide and not s.tile_mode
    dlg.cb_tile.setChecked(True)
    assert s.tile_mode and not s.autohide and not dlg._cbs["autohide"].isChecked() and dlg.tile_size.isEnabled()
    dlg.tile_size.setCurrentIndex(0)
    assert s.tile_size == "large" and w.width() == 96, (s.tile_size, w.geometry(), w._tk, w._tk_target, w._tile_active, s.tile_mode)
    dlg._cbs["autohide"].setChecked(True)
    assert s.autohide and not s.tile_mode and not dlg.cb_tile.isChecked()
    app.processEvents()
    assert (w.width(), w.height()) == (w._full_w, w._full_h), "tile mode off: full size again"
    dlg._cbs["autohide"].setChecked(False)
    dlg.close()

    # --- previews
    if outdir:
        out = Path(outdir)
        out.mkdir(parents=True, exist_ok=True)
        wall = QImage(1920, 1040, QImage.Format.Format_RGB32)
        pa = QPainter(wall)
        from PySide6.QtGui import QLinearGradient
        gr = QLinearGradient(0, 0, 1920, 1040)
        gr.setColorAt(0, QColor("#2b6cb0"))
        gr.setColorAt(1, QColor("#d69e2e"))
        pa.fillRect(wall.rect(), gr)
        pa.end()
        wp = out / "wall.png"
        wall.save(str(wp))
        os.environ["ROZNEGAR_WALLPAPER"] = str(wp)
        s.tile_mode, s.theme = True, "dark_glass"
        for lang, cal, size, name in (("fa", "solar", "large", "fa_large"), ("fa", "solar", "xlarge", "fa_xlarge"),
                                      ("en", "gregorian", "large", "en_large"), ("en", "gregorian", "xlarge", "en_xlarge"),
                                      ("fa", "hijri", "large", "hijri_large")):
            s.language, s.primary_cal, s.tile_size = lang, cal, size
            ctrl._settings_changed()
            w._tile_pos = QPoint(100, 100)
            w._tile_apply_geometry()
            app.processEvents()
            w.grab().save(str(out / f"tile_{name}.png"))
        s.language, s.primary_cal, s.tile_size, s.theme = "fa", "solar", "xlarge", "light_solid"
        ctrl._settings_changed()
        w._tile_pos = QPoint(100, 100)
        w._tile_apply_geometry()
        w.grab().save(str(out / "tile_light_xlarge.png"))
        s.theme, s.tile_size = "dark_glass", "large"
        ctrl._settings_changed()
        w._tile_pos = QPoint(1500, 60)
        w._tile_set_anchor()
        w._tile_apply_geometry()
        for k in (0.3, 0.6):
            w._tk = k
            w._tile_apply_geometry()
            w.grab().save(str(out / f"grow_{int(k * 100)}.png"))
        w._tk = 1.0
        w._tile_apply_geometry()
        w.grab().save(str(out / "open_full.png"))
    print("tile test OK")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
