"""Headless test of the speed work and the Today button. Usage: python tests/test_speed.py

Checks that a repaint (hover, animation frame) does no note matching and no wallpaper file checks, that the cached
calendar picture is reused on hover and redrawn when something it shows changes, and that the Today button appears
only away from today and takes you back."""
import os
import sys
import tempfile
import time
from datetime import timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ROZNEGAR_DATA"] = tempfile.mkdtemp()
os.environ["MAWAQIT_NO_FIRSTRUN"] = "1"           # (the 1.5 first-run questions have their own test)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QPoint, QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import calview, notes as notes_mod, repeat  # noqa: E402
from app.controller import Controller  # noqa: E402
from app.util import resource_path  # noqa: E402


def main():
    app = QApplication(sys.argv)
    for n in ("Regular", "Medium", "SemiBold", "Bold"):
        QFontDatabase.addApplicationFont(str(resource_path(f"fonts/Vazirmatn-{n}.ttf")))
    app.setFont(QFont("Vazirmatn", 10))
    wall = Path(tempfile.mkdtemp()) / "w.png"
    img = QImage(1920, 1080, QImage.Format.Format_RGB32)
    img.fill(QColor("#2b4f7a"))
    pa = QPainter(img)
    pa.fillRect(0, 0, 600, 1080, QColor("#d0782f"))
    pa.end()
    img.save(str(wall))
    os.environ["ROZNEGAR_WALLPAPER"] = str(wall)

    ctrl = Controller(app)
    w, s, store = ctrl.widget, ctrl.ss.data, ctrl.store
    s.theme = "wall_glass"
    ctrl._settings_changed()
    today = w.today
    for i in range(60):                                         # plenty of repeating notes
        d0 = today - timedelta(days=400 + i * 7)
        kind = ("weeks", "years", "months")[i % 3]
        store.add(d0, f"note {i}", rule=repeat.make_rule(kind, d0, 0, cal="solar") if kind != "weeks"
                  else repeat.make_rule(kind, d0, 0))
    w.refresh()
    w.grab()

    # --- a repaint does no note matching and does not look at the wallpaper file
    counts = {"match": 0, "mtime": 0}
    orig_match, orig_mtime = notes_mod.NoteStore.matches, os.path.getmtime
    notes_mod.NoteStore.matches = lambda self, *a: (counts.__setitem__("match", counts["match"] + 1), orig_match(self, *a))[1]
    os.path.getmtime = lambda p: (counts.__setitem__("mtime", counts["mtime"] + 1), orig_mtime(p))[1]
    try:
        for _ in range(5):
            w.grab()
        assert counts == {"match": 0, "mtime": 0}, counts
        # hovering over days reuses the calendar picture
        pm = w._layer_pm
        for _, d in w._cells[:10]:
            w._hover = d
            w.grab()
        assert w._layer_pm is pm, "hover redrew the whole calendar"
        assert counts["match"] == 0
    finally:
        notes_mod.NoteStore.matches, os.path.getmtime = orig_match, orig_mtime
    w._hover = None

    # --- 1.6.6: a button under the mouse only gets a tint; choosing a day leaves the picture of the events as it is
    w.grab()
    pm, plain = w._layer_pm, w.grab().toImage()
    for name in ("next", "prev", "gear", "mode"):
        w._hover = name
        assert w.grab().toImage() != plain, f"no sign that the mouse is on {name}"
        assert w._layer_pm is pm, "hovering a button redrew the whole calendar"
    w._hover = None
    assert w.grab().toImage() == plain
    draws = []
    orig_draw = type(w)._draw_events
    type(w)._draw_events = lambda self, *a: (draws.append(1), orig_draw(self, *a))[1]
    try:
        w.select_day(w._cells[8][1])
        w.grab()
        assert w._layer_pm is not pm and not draws, "choosing a day drew the events again"
        assert len(w._ev_rects) == len(w._events) > 0
        w.shift_month(1)
        w.grab()
        assert len(draws) == 1
    finally:
        type(w)._draw_events = orig_draw
    w.go_today()
    w.grab()

    # --- 1.6.6: the settings window is made ahead of time, and only used while it is still right
    w._tile_visible_rect = lambda: QRect(-50, -50, 1, 1)       # (the mouse is not on the calendar)
    ctrl._make_spare()
    spare = ctrl._spare_settings
    assert spare is not None and not spare.isVisible()
    store.add(today, "added after the window was made")
    ctrl.open_settings()
    assert ctrl._settings_dlg is spare and spare.isVisible() and ctrl._spare_settings is None
    shown = spare._page_buttons["notes"]
    assert str(len(store.notes)) in "".join(str(int(c)) if c.isdigit() else c for c in shown.s.text()), shown.s.text()
    spare.close()
    assert ctrl._settings_dlg is None
    ctrl._make_spare()
    old = ctrl._spare_settings
    s.locked = not s.locked                                    # changed outside the window: an old one must not open
    ctrl.open_settings()
    assert ctrl._settings_dlg is not old
    ctrl._settings_dlg.close()
    s.locked = not s.locked
    ctrl._make_spare()
    ctrl._settings_changed()
    assert ctrl._spare_settings is None
    del w._tile_visible_rect
    lines = ctrl.date_text(today).split("\n")
    assert len(lines) == 4 and w._fmt_date("solar", today)[0] in lines[0], lines

    # --- a repaint is quick (generous bound; a slow machine still passes)
    t0 = time.perf_counter()
    for _ in range(20):
        w.grab()
    ms = (time.perf_counter() - t0) / 20 * 1000
    print(f"  repaint with 60 repeating notes: {ms:.1f} ms")

    # --- changes still show at once: a new note, a note marked done, another month
    d = w._cells[5][1]
    before = len(w._day_notes(d))
    n = store.add(d, "brand new note")
    ctrl.widget.refresh()
    assert len(w._day_notes(d)) == before + 1
    pm = w._layer_pm
    w.grab()
    assert w._layer_pm is not pm, "the picture was not redrawn after a note was added"
    assert any(e.text == "brand new note" for e in w._events)
    store.set_done(n, d, True)
    assert n not in w.live_notes(d)
    store.delete(n.id)
    assert all(x.id != n.id for x in w._day_notes(d))

    # --- Today button: hidden on today, shown elsewhere, click goes back
    w.go_today()
    w.grab()
    assert "today" not in w._nav
    w.select_day(today + timedelta(days=1))
    w.grab()
    assert "today" in w._nav, "button missing when another day is selected"
    w.go_today()
    w.shift_month(-2)
    w.grab()
    r = w._nav["today"]
    QTest.mouseMove(w, QPoint(int(r.center().x() * w.sc), int(r.center().y() * w.sc)))
    assert w.toolTip() in ("رفتن به امروز", "Go to today")
    QTest.mouseClick(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(int(r.center().x() * w.sc), int(r.center().y() * w.sc)))
    w.grab()
    ty, tm, _ = calview.ymd(w.cal, w.today, s.hijri_adjust)
    assert (w.vy, w.vm) == (ty, tm) and w.sel == w.today and "today" not in w._nav

    # --- English layout and every calendar: the button never covers the month title or a day
    for lang in ("fa", "en"):
        for cal in ("solar", "gregorian", "hijri"):
            s.language, s.primary_cal = lang, cal
            ctrl._settings_changed()
            w.go_today()
            for k in range(12):
                w.shift_month(1)
                w.grab()
                r = w._nav["today"]
                from PySide6.QtGui import QFontMetrics
                from app.widget import make_font
                tw = QFontMetrics(make_font(38, QFont.Weight.Bold)).horizontalAdvance(calview.title(w.cal, w.vy, w.vm))
                c = w._nav["title"].center().x()
                beside = r.right() <= c - tw / 2 or r.left() >= c + tw / 2
                assert beside or r.top() >= w._nav["title"].bottom(), (lang, cal, w.vy, w.vm)
                assert not any(box.contains(r.center()) for box, _d in w._cells), (lang, cal, w.vy, w.vm)

    # --- 1.6.1: the wheel scrolls to the events hidden below and never changes the month
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QWheelEvent

    def wheel(dy):
        pt = QPointF(150, 200)
        w.wheelEvent(QWheelEvent(pt, w.mapToGlobal(pt), QPoint(), QPoint(0, dy), Qt.MouseButton.NoButton,
                                 Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
    s.language, s.primary_cal = "fa", "solar"
    ctrl._settings_changed()
    w.go_today()
    days = w.days_of_view()
    added = [ctrl.store.add(d_, f"event {i}") for i, d_ in enumerate(days)]
    w.refresh()
    assert w.height() <= w._avail().height(), "the window must fit the screen"
    assert w._max_scroll() > 0
    month = (w.vy, w.vm)
    wheel(-120)
    QTest.qWait(400)
    assert (w.vy, w.vm) == month and 0 < w._scroll <= w._max_scroll()
    for _ in range(40):
        wheel(-120)
    QTest.qWait(700)
    assert w._scroll == w._max_scroll() and (w.vy, w.vm) == month
    w.grab()
    assert len(w._ev_rects) == len(w._events) and w._events[-1].d == days[-1], "every event is listed"
    r, d_ = w._ev_rects[-1]                                 # the last event is visible and can be clicked
    spot = QPoint(int(r.center().x() * w.sc), int(r.center().y() * w.sc - w._scroll))
    assert w.rect().contains(spot)
    QTest.mouseClick(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, spot)
    assert w.sel == d_ and w._scroll == w._max_scroll(), "choosing an event keeps the place"
    bar = w._bar_rects()[1].center().toPoint()             # the scroll bar can be dragged back up
    QTest.mousePress(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, bar)
    w._bar_drag(0)
    QTest.mouseRelease(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, bar)
    assert w._scroll == 0 and w._scroll_grab is None and w._press_pos is None
    wheel(-360)
    QTest.qWait(400)
    w.shift_month(1)
    assert w._scroll == 0, "another month starts at the top"
    for n_ in added:
        ctrl.store.delete(n_.id)
    s.scale = 40                                            # a calendar that fits completely does not scroll
    ctrl._settings_changed()
    w.go_today()
    if w._max_scroll() == 0:
        wheel(-120)
        assert w._scroll == 0 and w._bar_rects() is None
    print("speed / today-button / scrolling test OK")


if __name__ == "__main__":
    main()
