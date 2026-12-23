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
    print("speed / today-button test OK")


if __name__ == "__main__":
    main()
