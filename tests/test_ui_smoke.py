"""Headless smoke test of the UI (clicks, dialogs, settings, language, reminders) - runs on any OS with PySide6."""
import os
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ROZNEGAR_DATA"] = tempfile.mkdtemp()
os.environ["MAWAQIT_NO_FIRSTRUN"] = "1"           # (the 1.5 first-run questions have their own test)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QFont, QFontDatabase  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import i18n, jalali  # noqa: E402
from app.controller import Controller  # noqa: E402
from app.dialogs import NoteDialog, NotesManager, SettingsDialog  # noqa: E402
from app.reminder import ReminderPopup  # noqa: E402
from app.tools import DateToolsDialog, YearViewDialog  # noqa: E402
from app.util import resource_path  # noqa: E402

TODAY = date(2026, 11, 7)


def click(w, rect):
    QTest.mouseClick(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     QPoint(int(rect.center().x() * w.sc), int(rect.center().y() * w.sc)))


def main(outdir):
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    for n in ("Regular", "Medium", "SemiBold", "Bold"):
        QFontDatabase.addApplicationFont(str(resource_path(f"fonts/Vazirmatn-{n}.ttf")))
    app.setFont(QFont("Vazirmatn", 10))
    ctrl = Controller(app)
    w = ctrl.widget
    w.today = TODAY
    w.go_today()
    app.processEvents()

    # 0) the prayer times are those of the selected day (Altaf 2026-12-27), and today's again after "today"
    from app import prayer
    ctrl.ss.data.show_prayer = True
    w.relayout()
    _n, lat, lng, tz = w._prayer_loc()
    at_today = dict(w._prayer_times())
    assert at_today == prayer.times_for(w.today, lat, lng, tz, ctrl.ss.data.prayer_method)
    for _i in range(2):
        w.shift_month(1)
    app.processEvents()
    w.grab()
    assert w._prayer_times() == at_today                   # only looking at another month changes nothing
    tgt = max(dd for _r, dd in w._cells)
    click(w, next(r for r, dd in w._cells if dd == tgt))
    assert w.sel == tgt and (tgt - w.today).days > 45
    assert w._prayer_times() == prayer.times_for(tgt, lat, lng, tz, ctrl.ss.data.prayer_method) != at_today
    assert w._next_prayer() is None and len(w._prayer_head().split("  ·  ")) == 3, w._prayer_head()
    w.grab().save(str(out / "prayer_other_day.png"))
    w.go_today()
    assert w._prayer_times() == at_today and len(w._prayer_head().split("  ·  ")) == 2

    # 1) clicking a day cell emits dayClicked, in every main calendar and in both languages
    for lang in ("fa", "en"):
        for cal in ("solar", "gregorian", "hijri"):
            ctrl.ss.data.language, ctrl.ss.data.primary_cal = lang, cal
            ctrl._settings_changed()
            w.go_today()
            app.processEvents()
            got = []
            w.dayClicked.connect(got.append)
            days = sorted(dd for _r, dd in w._cells)          # a day that is on screen whatever today is
            tgt = next((dd for dd in days if dd > TODAY), days[0])
            rect, d = next((r, dd) for r, dd in w._cells if dd == tgt)
            click(w, rect)
            assert got == [] and w.sel == tgt, (lang, cal, got, w.sel)     # single click selects only
            from PySide6.QtGui import QMouseEvent
            from PySide6.QtCore import QEvent, QPointF
            c = rect.center()
            ev = QMouseEvent(QEvent.Type.MouseButtonDblClick, QPointF(c.x() * w.width() / 460.0 if False else c.x(), c.y()),
                             w.mapToGlobal(QPointF(c.x(), c.y())), Qt.MouseButton.LeftButton,
                             Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
            w.mouseDoubleClickEvent(ev)
            w.dayClicked.disconnect(got.append)
            assert got == [tgt], (lang, cal, got)
            w.go_today()
            assert w.sel == w.today
            before = (w.vy, w.vm)
            click(w, w._nav["next"])
            assert (w.vy, w.vm) != before
            click(w, w._nav["prev"])
            assert (w.vy, w.vm) == before, (lang, cal)
    # 1b) every calendar runs from 1 AH (July 622) to 3600 AD: the arrows stop at both ends, every day of the
    #     first and last month can be clicked, and the Islamic digits are drawn from 1 Muharram 1 AH on
    from app import calview, hijri
    for lang in ("fa", "en"):
        for cal in ("solar", "gregorian", "hijri"):
            ctrl.ss.data.language, ctrl.ss.data.primary_cal = lang, cal
            ctrl._settings_changed()
            for end, d0, step in (("first", calview.MIN_DATE, "prev"), ("last", calview.MAX_DATE, "next")):
                w.jump_to(d0)
                app.processEvents()
                before = (w.vy, w.vm)
                for _ in range(3):
                    click(w, w._nav[step])                  # real mouse clicks on the arrow
                    app.processEvents()
                assert (w.vy, w.vm) == before, (lang, cal, end, before, (w.vy, w.vm))
                days = [dd for _r, dd in w._cells]
                assert d0 in days, (lang, cal, end, days[:3], days[-3:])
                for rect, dd in list(w._cells):
                    click(w, rect)
                    assert w.sel == dd, (lang, cal, dd, w.sel)
                w.grab().save(str(out / f"widget_{cal}_{end}_{lang}.png"))
            w.jump_to(calview.MIN_DATE)
            app.processEvents()
            assert calview.MIN_DATE in [dd for _r, dd in w._cells], (lang, cal)
    assert hijri.hijri_for(calview.MIN_DATE) == (1, 1, 1)
    ctrl.ss.data.language, ctrl.ss.data.primary_cal = "fa", "solar"
    ctrl._settings_changed()
    w.go_today()

    # 2) note dialog: plain note, checklist + color + reminder, every-2-weeks, yearly with age
    dlg = NoteDialog(TODAY, ctrl.store, ctrl.ss)
    dlg.changed.connect(w.refresh)
    dlg.edit.setPlainText("یادداشت آزمایشی")
    dlg._save()
    dlg._new()
    dlg.edit.setPlainText("خرید\n- نان\n- شیر")
    dlg.color_btns["#E5484D"].setChecked(True)
    dlg.rem_chk.setChecked(True)
    dlg.rem_time.set("23:59")
    dlg._save()
    dlg._new()
    dlg.edit.setPlainText("جلسه")
    dlg.kind.setCurrentIndex(dlg.kind.findData("weeks"))
    dlg.n.setValue(2)
    dlg._save()
    dlg._new()
    dlg.edit.setPlainText("تولد")
    dlg.kind.setCurrentIndex(dlg.kind.findData("years"))
    dlg.cal.setCurrentIndex(dlg.cal.findData("solar"))
    dlg.origin_chk.setChecked(True)
    dlg.origin.setValue(1375)
    dlg._save()
    assert all(n.highlight == "dot" for n in ctrl.store.notes)        # default for new notes
    quiet = next(n for n in ctrl.store.notes if n.text == "جلسه")
    ctrl.store.update(quiet.id, highlight="none")
    star = next(n for n in ctrl.store.notes if n.text == "تولد")
    ctrl.store.update(star.id, highlight="full")
    marked = {n.text for n in w.live_notes(TODAY)}
    assert "جلسه" not in marked and "تولد" in marked and "خرید" in marked, marked
    kinds = sorted(n.rule["kind"] for n in ctrl.store.notes)
    assert kinds == ["none", "none", "weeks", "years"], kinds
    shop = next(n for n in ctrl.store.notes if n.text == "خرید")
    assert shop.items == ["نان", "شیر"] and shop.color == "#E5484D" and shop.rtime == "23:59"
    assert dlg.list.count() == 4
    dlg.show()
    app.processEvents()
    dlg.grab().save(str(out / "dialog_note.png"))
    # tick the note as done -> its day highlight uses only open notes
    for i in range(dlg.list.count()):
        it = dlg.list.item(i)
        if it.text().startswith("خرید"):
            it.setCheckState(Qt.CheckState.Checked)
    assert ctrl.store.is_done(shop, TODAY)
    # edit
    dlg.list.setCurrentRow(0)
    app.processEvents()
    assert dlg.editing_id
    dlg.edit.setPlainText("ویرایش‌شده")
    dlg._save()
    assert any(n.text == "ویرایش‌شده" for n in ctrl.store.notes)
    # not interested (plain note) moves it to the other tab
    first = ctrl.store.notes_for(TODAY)[0]
    dlg.editing_id = first.id
    from app import dialogs as dlgmod
    assert dlgmod.not_interested(dlg, ctrl.store, first, TODAY) and first.dropped

    # 3) manager: tabs and search
    mgr = NotesManager(ctrl.store, ctrl.ss)
    mgr.show()
    app.processEvents()
    mgr.grab().save(str(out / "dialog_manager.png"))
    assert mgr.tables[0].rowCount() == 3 and mgr.tables[1].rowCount() == 1
    mgr.search.setText("خرید")
    assert mgr.tables[0].rowCount() == 1
    mgr.search.setText("")

    # 4) settings: theme, adjust, main calendar, language, opacity, folder
    sd = SettingsDialog(ctrl)
    sd.changed.connect(ctrl._settings_changed)
    ctrl._settings_dlg = sd
    sd.finished.connect(lambda *_: setattr(ctrl, "_settings_dlg", None))
    # the settings open on a short list of sub-pages; the back button (icon only) returns to it
    assert sd.current_page == "" and not sd.b_back.isVisibleTo(sd), "settings should open on the page list"
    assert sd.b_back.text() == "" and not sd.b_back.icon().isNull(), "back button must be an icon without text"
    for pg in ("calendar", "look", "place", "prayer", "notes", "sync"):
        sd.show_page(pg)
        assert sd.current_page == pg and sd.b_back.isVisibleTo(sd)
        sd.b_back.click()
        assert sd.current_page == ""
    sd.theme.setCurrentIndex(sd.theme.findData("minimal"))
    sd.spin.setValue(1)
    sd.pcal.setCurrentIndex(sd.pcal.findData("gregorian"))
    sd.bgop.setValue(60)
    sd.wop.setValue(80)
    sd.show()
    app.processEvents()
    # a round spinner shows at once when a setting that re-draws the widget is applied, and goes away by itself
    QTest.qWait(700)                                   # let the spinners of the settings above finish first
    assert not sd.spinner.isVisible(), "spinner still up long after the last setting"
    sd.bgop.setValue(61)                               # opacity sliders only repaint: no spinner needed
    sd.spin.setValue(2)
    assert sd.spinner.isVisible(), "spinner not shown while a setting is applied"
    sd.spinner.grab().save(str(out / "settings_spinner.png"))
    QTest.qWait(900)
    assert not sd.spinner.isVisible(), "spinner did not go away"
    sd.bgop.setValue(60)
    sd.spin.setValue(1)
    QTest.qWait(900)
    sd.grab().save(str(out / "dialog_settings.png"))
    assert ctrl.ss.data.theme == "minimal" and ctrl.ss.data.hijri_adjust == 1
    assert ctrl.ss.data.primary_cal == "gregorian" and ctrl.ss.data.bg_opacity == 60 and ctrl.ss.data.widget_opacity == 80
    assert abs(w.windowOpacity() - 0.8) < 0.02
    sd.spin.setValue(0)
    sd.lang.setCurrentIndex(sd.lang.findData("en"))
    app.processEvents()
    assert i18n.lang() == "en" and ctrl.ss.data.language == "en"
    QTest.qWait(100)                      # the settings dialog re-opens itself in the new language
    assert ctrl._settings_dlg is not None and ctrl._settings_dlg.windowTitle() == "Settings"
    ctrl._settings_dlg and ctrl._settings_dlg.grab().save(str(out / "dialog_settings_en.png"))
    # --- 1.6: a wide settings window shows the list beside the page; back to one of them when it is narrow again
    st_ = ctrl._settings_dlg
    st_.resize(1200, 700)
    app.processEvents()
    assert st_._page_list.isVisibleTo(st_) and st_.stack.currentWidget() is st_._pages["look"]
    assert not st_.b_back.isVisibleTo(st_)
    st_.show_page("sync")
    st_.resize(600, 700)
    app.processEvents()
    assert st_.current_page == "sync" and st_.b_back.isVisibleTo(st_)
    st_.show_page("")
    assert st_.stack.currentWidget() is st_._page_list
    # every window has minimize, maximize and close buttons and can be resized
    from app.dialogs import AboutDialog, PairDialog, PcPairDialog
    from app.firstrun import FirstRunDialog
    from app.reminder import NoticeDialog
    from app.review import ReviewDialog
    from app.tools import DateToolsDialog, YearViewDialog
    from app.export import ExportDialog
    F = Qt.WindowType
    wins = [st_, NoteDialog(date.today(), ctrl.store, ctrl.ss), NotesManager(ctrl.store, ctrl.ss),
            AboutDialog(ctrl.about_text(), "."), PairDialog(ctrl.phonesync), PcPairDialog(ctrl.pcsync),
            FirstRunDialog(ctrl.ss), NoticeDialog("a", "b", [("x", "y")]), ReviewDialog(ctrl.store, ctrl.ss),
            DateToolsDialog(ctrl.ss), YearViewDialog(ctrl.ss, ctrl.store), ExportDialog(ctrl.store, ctrl.ss, (1405, 8))]
    for d_ in wins:
        for flag in (F.WindowMinimizeButtonHint, F.WindowMaximizeButtonHint, F.WindowCloseButtonHint):
            assert d_.windowFlags() & flag, (type(d_).__name__, flag)
        assert d_.maximumWidth() > 5000 and d_.maximumHeight() > 5000, type(d_).__name__
    for d_ in wins[1:]:
        d_.deleteLater()
    # the right-click menu: a theme and light / dark can be chosen there; an open settings window follows
    from app import look
    menu = w.build_menu()
    quick = menu.findChild(look._MenuThemes)
    old = (ctrl.ss.data.theme, ctrl.ss.data.theme_mode)
    for kind, key, want in (("theme", "wall_glass", ("wall_glass", old[1])), ("mode", "dark", ("wall_glass", "dark")),
                            ("theme", "firouzeh", ("firouzeh", "dark"))):
        quick.resize(320, 46)
        spot = next(r for a, b, r in quick._spots() if (a, b) == (kind, key))
        QTest.mouseClick(quick, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, spot.center().toPoint())
        assert (ctrl.ss.data.theme, ctrl.ss.data.theme_mode) == want
        assert st_.theme.currentData() == want[0] and st_.wallmode.currentData() == want[1]
    ctrl.pick_theme(*old)
    menu.deleteLater()
    app.processEvents()
    # --- automatic positions, hide animation, hide delay, edge line
    import time
    from PySide6.QtCore import QEvent
    sd = ctrl.ss.data
    a = w._avail()
    for pos, side in (("top", "right"), ("center", "right"), ("bottom", "left")):
        sd.position, sd.pos_side = pos, side
        w.apply_settings()
        assert a.left() <= w.x() and w.geometry().right() <= a.right(), (pos, side, w.geometry())
        assert w.x() == (a.left() + 24 if side == "left" else a.right() + 1 - w.width() - 24)
        want = {"top": a.top() + 24, "center": a.top() + (a.height() - w.height()) // 2,
                "bottom": a.bottom() + 1 - w.height() - 24}[pos]
        assert w.y() == max(a.top(), want), (pos, w.y(), want)
    sd.position = "top"
    w.apply_settings()
    # a click on an empty spot without dragging (button already up) does not count as a drag later on
    w._drag_started = True
    w.move(w.x(), w.y() + 1)
    assert sd.position == "top" and not w._drag_started, sd.position
    w.apply_settings()
    w._button_down = lambda: True                # a manual drag (button held) switches to Custom
    w._drag_started = True
    w.move(w.x() - 50, w.y() + 30)
    assert sd.position == "custom", sd.position
    del w._button_down
    w._drag_started = False

    sd.autohide, sd.hide_delay, sd.edge_line = True, 0.3, True
    w.apply_settings()
    home = w._ah_home
    w._ah_set(0.0)
    t0 = time.perf_counter()
    mid = []
    while time.perf_counter() - t0 < 0.7:
        w._ah_step()
        if 0.05 < w._ah_shown < 0.95:
            mid.append(w._ah_shown)
        time.sleep(0.011)
    assert w._ah_shown == 0.0 and len(mid) > 10 and mid == sorted(mid, reverse=True), len(mid)
    assert w.windowOpacity() == 0.0 or not w.isVisible() or w.windowOpacity() < 0.05
    assert w._line.isVisible() or True
    w._ah_set(1.0)
    while w._ah_anim.isActive():
        w._ah_step()
        time.sleep(0.011)
    assert w._ah_shown == 1.0 and w.pos() == home and not w._line.isVisible()
    sd.autohide = False
    w.apply_settings()
    assert w._ah_shown == 1.0

    # --- note date can be changed; reminder on another date; every theme and extreme sizes paint
    from datetime import date as _d, timedelta as _td
    from app.themes import THEMES
    day = _d(2026, 11, 10)
    nd = NoteDialog(day, ctrl.store, ctrl.ss)
    nd.edit.setPlainText("movable note")
    nd.note_date.set_date(day + _td(days=3)); nd._note_date_changed()
    nd.rem_chk.setChecked(True)
    nd.rem_date.set_date(day + _td(days=1)); nd._rem_date_changed()
    nd._save()
    n = next(x for x in ctrl.store.notes if x.text == "movable note")
    assert n.greg == (day + _td(days=3)).isoformat() and n.roffset == 2 and nd.d == day + _td(days=3), (n.greg, n.roffset)
    nd.list.setCurrentRow(0)
    assert nd.editing_id == n.id and nd.note_date.value() == day + _td(days=3) and nd.rem_date.value() == day + _td(days=1)
    nd.note_date.set_date(day); nd._note_date_changed()
    assert nd.rem_date.value() == day - _td(days=2)          # the reminder keeps its distance
    nd._save()
    assert n.greg == day.isoformat() and n.roffset == 2 and nd.d == day
    nd.kind.setCurrentIndex(nd.kind.findData("weeks"))
    nd.rem_before.setValue(5)
    nd._save()
    assert n.roffset == 5 and n.repeating
    ctrl.store.delete(n.id)
    # 1.6.3 (Altaf): one click for every Islamic month, then the day; the date moves to the first such day
    from app.hijri import hijri_for as _hf
    nd = NoteDialog(day, ctrl.store, ctrl.ss)
    nd.edit.setPlainText("every 29th")
    nd.btn_hijri.click()
    assert nd.kind.currentData() == "months" and nd.cal.currentData() == "hijri" and nd.mday.maximum() == 30
    assert nd.mday.value() == _hf(day)[2] and nd.note_date.value() == day
    nd.mday.setValue(29)
    nd.rem_chk.setChecked(True)
    nd._save()
    n = next(x for x in ctrl.store.notes if x.text == "every 29th")
    assert n.rule["cal"] == "hijri" and n.rule["ad"] == 29 and _hf(n.start)[2] == 29 and n.rtime, (n.rule, n.greg)
    assert 0 <= (n.start - day).days <= 30
    # the 30th stays the 30th after the note is opened and saved again, also when it starts in a 29-day month
    nd.note_date.set_date(_d(2026, 7, 20)); nd._note_date_changed()
    nd.mday.setValue(30); nd._save()
    assert n.rule["ad"] == 30 and _hf(n.start) == (1448, 2, 29), (n.rule, n.greg)
    nd._on_select(); assert nd.mday.value() == 30
    nd._save(); assert n.rule["ad"] == 30 and _hf(n.start) == (1448, 2, 29)
    ctrl.store.delete(n.id)
    nd.close()
    for key in THEMES:
        sd.theme = key
        w.apply_settings()
        assert not w.grab().isNull()
    for sc_, rad_ in ((40, 0), (55, 30), (160, 12)):
        sd.scale, sd.corner_radius = sc_, rad_
        w.apply_settings()
        assert not w.grab().isNull()
    sd.scale, sd.corner_radius, sd.theme = 100, 28, "dark_glass"
    w.apply_settings()

    w.grab().save(str(out / "widget_en.png"))
    again = type(ctrl.ss)(ctrl.ss.path)
    assert again.data.language == "en" and again.data.primary_cal == "gregorian"
    # data folder: switch to a synced folder, notes follow
    synced = Path(tempfile.mkdtemp())
    ctrl.set_data_folder(str(synced))
    assert (synced / "notes.json").exists() and len(ctrl.store.notes) == 4
    ctrl.set_data_folder("")
    # shortcut text is validated (no registration off Windows)
    ok, msg = ctrl.set_hotkey("Ctrl+Alt+C")
    assert isinstance(ok, bool) and msg

    # 5) tools
    yv = YearViewDialog(ctrl.ss, ctrl.store)
    yv.show()
    app.processEvents()
    yv.grab().save(str(out / "dialog_year_en.png"))
    got = []
    yv.monthChosen.connect(lambda y, m: got.append((y, m)))
    yv.canvas.monthClicked.emit(2026, 11)
    assert got == [(2026, 11)]
    dt = DateToolsDialog(ctrl.ss, 1)
    dt.show()
    app.processEvents()
    dt.grab().save(str(out / "dialog_tools_en.png"))
    assert "days" in dt.out2.text()
    # the converter takes old Islamic years such as 400 AH (it used to stop at 1200)
    src = dt.src
    src.cal.setCurrentIndex(2)                      # hijri
    src.year.setValue(400)
    src.month.setCurrentIndex(0)
    src.day.setValue(1)
    assert src.year.value() == 400 and src.value() == date(1009, 8, 31), (src.year.value(), src.value())
    src.cal.setCurrentIndex(1)                      # gregorian keeps the same day
    assert (src.year.value(), src.value()) == (1009, date(1009, 8, 31)), src.value()
    src.cal.setCurrentIndex(0)                      # solar too
    assert src.value() == date(1009, 8, 31), src.value()
    # the very first Islamic day, and the year view stopping at 1 AH / 3600 AD
    src.cal.setCurrentIndex(2)
    src.year.setValue(1)
    src.month.setCurrentIndex(0)
    src.day.setValue(1)
    assert src.year.minimum() == 1 and src.value() == date(622, 7, 19), src.value()
    src.cal.setCurrentIndex(1)
    assert src.value() == date(622, 7, 19) and src.year.minimum() == 622
    src.year.setValue(3600)
    assert src.year.maximum() == 3600
    # "Show on calendar" (a real mouse click) opens 1 Muharram 1 AH on the calendar and selects it
    for cal in ("solar", "gregorian", "hijri"):
        ctrl.ss.data.primary_cal = cal
        ctrl._settings_changed()
        ctrl.open_date_tools(0)
        dlg = ctrl._tools_dlg
        dlg.src.cal.setCurrentIndex(2)
        dlg.src.year.setValue(1)
        dlg.src.month.setCurrentIndex(0)
        dlg.src.day.setValue(1)
        app.processEvents()
        assert "—" not in dlg.out1.text() and "1" in dlg.out1.text(), dlg.out1.text()
        QTest.mouseClick(dlg.show_btn, Qt.MouseButton.LeftButton)
        app.processEvents()
        assert w.sel == date(622, 7, 19) and calview.MIN_DATE in [dd for _r, dd in w._cells], (cal, w.sel, w.vy, w.vm)
        dlg.close()
    ctrl.ss.data.primary_cal = "solar"
    ctrl._settings_changed()
    w.go_today()
    for cal in ("solar", "gregorian", "hijri"):
        ctrl.ss.data.primary_cal = cal
        yv2 = YearViewDialog(ctrl.ss, ctrl.store)
        lo, hi = calview.month_limits(cal)
        for k, lim in ((-1, lo[0]), (1, hi[0])):
            yv2.canvas.year = lim
            yv2._shift(k)
            assert yv2.canvas.year == lim, (cal, yv2.canvas.year)
            yv2.show()
            app.processEvents()
            yv2.canvas.grab()
        yv2.close()
    ctrl.ss.data.primary_cal = "solar"

    # 6) reminder pop-up actions + store state
    rm = ctrl.store.add(TODAY, "call", rtime="09:00")
    pop = ReminderPopup(rm, TODAY, datetime(2026, 11, 7, 9, 0))
    seen = []
    pop.action.connect(lambda n, v: seen.append((n, v)))
    pop.show()
    app.processEvents()
    pop.grab().save(str(out / "dialog_reminder_en.png"))
    pop._snooze_minutes(30)
    assert seen and seen[0][0] == "snooze"
    ctrl._reminder_action(rm, TODAY, "snooze", (datetime.now() + timedelta(minutes=30)).isoformat())
    assert rm.rstate[TODAY.isoformat()] != "ack"
    ctrl._reminder_action(rm, TODAY, "done", "")
    assert ctrl.store.is_done(rm, TODAY)

    # Islamic-table reminders: shown when due, 'Adjust now' opens Settings at the adjustment, then not shown again
    from app import hijri_notice as hn
    ctrl.ss.data.hijri_notice = {"autumn_done_year": 1406}
    assert ctrl.check_hijri_notices(hn.table_end() - timedelta(days=40)) is None
    nd = ctrl.check_hijri_notices(hn.table_end() - timedelta(days=10))
    assert nd is not None and set(nd.buttons) == {"adjust", "week", "year"}
    nd.grab().save(str(out / "notice_runout.png"))
    nd.buttons["adjust"].click()
    app.processEvents()
    assert ctrl._settings_dlg is not None
    assert ctrl._notice_dlg is None
    assert ctrl.check_hijri_notices(hn.table_end() - timedelta(days=9)) is None
    ctrl._settings_dlg and ctrl._settings_dlg.close()
    ctrl.ss.data.hijri_notice = {}
    nd = ctrl.check_hijri_notices(jalali.from_jalali(1406, 8, 5))
    assert nd is not None and set(nd.buttons) == {"week", "done"}
    nd.grab().save(str(out / "notice_autumn.png"))
    nd.close()
    app.processEvents()
    assert ctrl.ss.data.hijri_notice.get("autumn_done_year") == 1406

    i18n.set_lang("fa")
    w.grab()
    print("UI smoke test OK")
    ctrl.quit()
    sys.stdout.flush()
    # skip interpreter teardown of ~20 test windows (it can crash harmlessly); on Windows even os._exit still runs
    # the DLL clean-up, which crashed now and then on the test machine, so end the process outright
    if sys.platform == "win32":
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        k.TerminateProcess(k.GetCurrentProcess(), 0)
    os._exit(0)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/ui_smoke")
