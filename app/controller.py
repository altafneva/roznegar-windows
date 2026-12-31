"""Wires the widget, dialogs, tray icon, reminders, hotkey, sync and autostart together."""
from __future__ import annotations

import os
import sys
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path

from PySide6.QtCore import QObject, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from . import calview, i18n, look, style, themes, winapi
from .dialogs import AboutDialog, NoteDialog, NotesManager, SettingsDialog, not_interested
from .hotkey import GlobalHotkey
from .i18n import tr
from .notes import NoteStore
from .phonesync import PhoneSync
from .reminder import ReminderPopup
from .settings import SettingsStore
from .review import ReviewDialog
from .sysevents import SystemEvents
from .tools import DateToolsDialog, YearViewDialog
from .util import data_dir
from .widget import CalendarWidget

from . import APP_NAME_EN, APP_NAME_FA, __version__

SPARE_AFTER = 2500      # ms of quiet before a settings window is made ahead of time


def make_tray_icon(day_text: str, rim: str = "#D6BA78") -> QIcon:
    """Tray icon in the Mawaqit colours: navy tile, gold rim and crescent, today's day number.
    (The rim takes the accent colour when the accent follows the wallpaper.)"""
    pm = QPixmap(128, 128)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(rim))
    p.drawRoundedRect(QRectF(0, 0, 128, 128), 28, 28)
    p.setBrush(QColor("#1A3A52"))
    p.drawRoundedRect(QRectF(7, 7, 114, 114), 23, 23)
    # small crescent at the top
    p.setBrush(QColor("#D6BA78"))
    p.drawEllipse(QRectF(50, 12, 28, 28))
    p.setBrush(QColor("#1A3A52"))
    p.drawEllipse(QRectF(58, 9, 26, 26))
    f = QFont("Vazirmatn")
    f.setPixelSize(64 if len(day_text) <= 2 else 52)
    f.setWeight(QFont.Weight.Bold)
    p.setFont(f)
    p.setPen(QColor("#F6EBD0"))
    p.drawText(QRectF(4, 34, 120, 88), int(Qt.AlignmentFlag.AlignCenter), day_text)
    p.end()
    return QIcon(pm)


class Controller(QObject):
    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        dd = data_dir()
        self.default_dir = dd
        self.ss = SettingsStore(dd / "settings.json")
        i18n.set_lang(self.ss.data.language)
        app.setLayoutDirection(i18n.layout_dir())
        self.store = NoteStore(self._notes_path())
        self.store.backup()
        self.widget = CalendarWidget(self.ss, self.store)
        self._note_dlg = self._settings_dlg = self._manager_dlg = self._year_dlg = self._tools_dlg = None
        self._review_dlg = self._export_dlg = self._about_dlg = None
        self._popups = []
        self._shown = set()

        # the other windows stay above the calendar only while the calendar itself is kept above everything
        look.set_on_top_source(lambda: not self.ss.data.always_on_bottom)
        w = self.widget
        w.themePicked.connect(self.pick_theme)
        w.dayClicked.connect(self.open_note)
        w.settingsRequested.connect(self.open_settings)
        w.notesManagerRequested.connect(self.open_notes_manager)
        w.yearViewRequested.connect(self.open_year_view)
        w.weeklyReviewRequested.connect(self.open_weekly_review)
        w.exportRequested.connect(self.open_export)
        w.dateToolsRequested.connect(self.open_date_tools)
        w.quitRequested.connect(self.quit)
        w.aboutRequested.connect(self.open_about)
        w.wallpaperColorChanged.connect(self._wallpaper_accent_changed)
        w.lookChanged.connect(self._look_changed)

        self.tray = None
        self._tray_key = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(self)
            self.tray.activated.connect(self._tray_clicked)
            self._rebuild_tray_menu()
            self._update_tray()
            self.tray.show()
        self._tray_timer = QTimer(self)
        self._tray_timer.timeout.connect(self._update_tray)
        self._tray_timer.start(60_000)

        from . import nowheel
        nowheel.install(app)
        style.apply(app, self.ss)
        # Windows tells us at once when the wallpaper changes or the PC wakes up from sleep
        self._sysev = SystemEvents(self.widget.wallpaper_changed, self.widget.woke_from_sleep)
        app.installNativeEventFilter(self._sysev)
        self.hotkey = GlobalHotkey(app, self.toggle_widget)
        self.hotkey_ok, self.hotkey_msg = self.hotkey.set(self.ss.data.hotkey)
        if self.ss.data.autostart:
            self.apply_autostart(True)       # after an update or rename: point "start with Windows" at this exe

        self._rem_timer = QTimer(self)
        self._rem_timer.timeout.connect(self.check_reminders)
        self._rem_timer.start(20_000)
        self._sync_timer = QTimer(self)
        self._sync_timer.timeout.connect(self._check_sync)
        self._sync_timer.start(15_000)

        # Wi-Fi sync with the phone app (only runs when switched on in Settings)
        self.phonesync = PhoneSync(self.ss, self.store, parent=self)
        self.phonesync.notesChanged.connect(self._phone_changed_notes)
        self.phonesync.apply()
        from .pcsync import PcClient                     # 1.5: this PC can also sync with other PCs
        self.pcsync = PcClient(self.ss, self.store, parent=self)
        self.pcsync.notesChanged.connect(self._phone_changed_notes)

        w.show()
        QTimer.singleShot(1500, self.check_reminders)      # also shows reminders missed while the app was closed
        self._spare_settings = self._spare_key = None       # a settings window made ahead of time (it opens at once)
        self._spare_timer = QTimer(self)
        self._spare_timer.setSingleShot(True)
        self._spare_timer.timeout.connect(self._make_spare)
        self._spare_timer.start(SPARE_AFTER)
        self._notice_dlg = None
        self._notice_timer = QTimer(self)
        self._notice_timer.timeout.connect(self.check_hijri_notices)
        self._notice_timer.start(3_600_000)
        QTimer.singleShot(5000, self.check_hijri_notices)
        if not getattr(self.ss.data, "setup15", True) and not os.environ.get("MAWAQIT_NO_FIRSTRUN"):
            QTimer.singleShot(600, self.open_first_run)

    def open_first_run(self):
        """1.5: ask once for the place and the prayer-time method (Leva, Qom preselected)."""
        from .firstrun import FirstRunDialog
        dlg = FirstRunDialog(self.ss)
        dlg.done_.connect(lambda: (self.widget.apply_settings(), self._settings_changed()))
        self._first_dlg = dlg
        self._show(dlg)

    # ---------------------------------------------------------------- data folder / sync
    def _notes_path(self) -> Path:
        folder = self.ss.data.data_folder
        if folder:
            f = Path(folder)
            try:
                f.mkdir(parents=True, exist_ok=True)
                return f / "notes.json"
            except OSError:
                pass
        return self.default_dir / "notes.json"

    def set_data_folder(self, folder: str):
        self.ss.data.data_folder = folder
        self.ss.save()
        self.store.set_path(self._notes_path())
        self.store.backup()
        self.widget.refresh()

    def _phone_changed_notes(self):
        """A phone sync changed the notes: redraw and look at reminders again (soon, not inside the sync call)."""
        QTimer.singleShot(0, self._after_phone_sync)

    def _after_phone_sync(self):
        self.widget.refresh()
        if self._manager_dlg is not None:
            self._manager_dlg.reload()
        QTimer.singleShot(300, self.check_reminders)

    def _check_sync(self):
        if self.store.check_external():
            self.widget.refresh()
            if self._manager_dlg is not None:
                self._manager_dlg.reload()

    # ---------------------------------------------------------------- tray
    def _rebuild_tray_menu(self):
        if not self.tray:
            return
        self._tray_menu = self.widget.build_menu()
        self.tray.setContextMenu(self._tray_menu)

    def _update_tray(self):
        if not self.tray:
            return
        today = date.today()
        dome = themes.effective_accent(self.ss.data, True) if themes.accent_from_wallpaper(self.ss.data) else "#D6BA78"
        key = (today, self.ss.data.primary_cal, i18n.lang(), dome, self.ss.data.hijri_adjust)
        if key != self._tray_key:
            self._tray_key = key
            cal = self.ss.data.primary_cal
            day = calview.ymd(cal, today, self.ss.data.hijri_adjust)[2]
            self.tray.setIcon(make_tray_icon(calview.num(cal, day), dome))
            self.tray.setToolTip(self.date_text(today))

    def date_text(self, d: date) -> str:
        """The day in all three calendars, the main one first: what the icon near the clock shows under the mouse."""
        w = self.widget
        cal = w.cal
        return "\n".join([f"{w._weekday(cal, d)} {w._fmt_date(cal, d)[0]}"]
                         + [w._fmt_date(c, d)[0] for c in calview.others(cal)] + [tr(APP_NAME_FA, APP_NAME_EN)])

    def _tray_clicked(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.widget.go_today()
            self.show_widget()

    def show_widget(self):
        self.widget.user_hidden = False
        self.widget.show()
        self.widget.reveal()
        self.widget.raise_()

    def toggle_widget(self):
        if self.widget.isVisible():
            self.widget.user_hidden = True
            self.widget.hide()
        else:
            self.show_widget()

    def set_hotkey(self, seq: str):
        ok, msg = self.hotkey.set(seq)
        if ok:
            self.ss.data.hotkey = seq
            self.ss.save()
        else:
            self.hotkey.set(self.ss.data.hotkey)    # put the previous shortcut back
        return ok, msg

    # ---------------------------------------------------------------- Islamic-table reminders (offline)
    def check_hijri_notices(self, today=None):
        """Show the 'official Islamic table runs out' or the yearly autumn reminder when one is due."""
        from . import hijri_notice as hn
        from .dialogs import long_date
        from .reminder import NoticeDialog
        if self._notice_dlg is not None:
            return None
        today = today or date.today()
        st = self.ss.data.hijri_notice
        phase = hn.due_runout(st, today)
        if phase:
            end = long_date(hn.table_end(), 0, self.ss.data.primary_cal)[0]
            if phase == "soon":
                text = tr(f"تاریخ‌های رسمی قمری داخل برنامه تا {end} است. بعد از آن ممکن است تاریخ قمری یک روز جابه‌جا باشد: "
                          "آن را دستی تنظیم کنید یا نسخهٔ تازهٔ برنامه را بخواهید.",
                          f"The built-in official Islamic dates end on {end}. After that, Islamic dates may be off by a "
                          "day: adjust them by hand or ask for an update.")
            else:
                text = tr(f"تاریخ‌های رسمی قمری داخل برنامه در {end} تمام شد. ممکن است تاریخ قمری یک روز جابه‌جا باشد: "
                          "آن را دستی تنظیم کنید یا نسخهٔ تازهٔ برنامه را بخواهید.",
                          f"The built-in official Islamic dates ended on {end}. Islamic dates may be off by a day: "
                          "adjust them by hand or ask for an update.")
            dlg = NoticeDialog(tr("تاریخ‌های قمری", "Islamic dates"), text,
                               [("adjust", tr("همین حالا تنظیم کن", "Adjust now")),
                                ("week", tr("یک هفته بعد یادآوری کن", "Remind me in a week")),
                                ("year", tr("امسال نه", "Not this year"))])

            def answered(a):
                hn.runout_answer(st, today, a)
                self.ss.save()
                self._notice_dlg = None
                if a == "adjust":
                    self.open_hijri_adjust()
            dlg.answered.connect(answered)
        elif hn.due_autumn(st, today):
            text = tr("تقویم رسمی سال آینده معمولاً تا الان منتشر شده است. برای تاریخ‌های قمری تازه، نسخهٔ جدید برنامه را بخواهید.",
                      "Next year's official calendar is usually out by now. Ask for an app update with the new "
                      "Islamic dates.")
            dlg = NoticeDialog(tr("تقویم سال آینده", "Next year's calendar"), text,
                               [("week", tr("یک هفته بعد یادآوری کن", "Remind me in a week")),
                                ("done", tr("برای امسال انجام شد", "Done for this year"))])

            def answered(a):
                hn.autumn_answer(st, today, a)
                self.ss.save()
                self._notice_dlg = None
            dlg.answered.connect(answered)
        else:
            return None
        self._notice_dlg = dlg
        self._show(dlg)
        return dlg

    def about_text(self) -> str:
        from .dialogs import long_date
        from .hijri_notice import table_end
        upto = long_date(table_end(), 0, self.ss.data.primary_cal)[0]
        return tr(f"{APP_NAME_FA} (روزنگار سابق)\nنسخهٔ {__version__}\n\n"
                  f"تقویم شمسی، میلادی و قمری با یادداشت، یادآوری و اوقات شرعی.\n"
                  f"تاریخ‌های رسمی قمری تا {upto}.\n\nپوشهٔ اطلاعات: {self.default_dir}",
                  f"{APP_NAME_EN} (formerly Roznegar)\nVersion {__version__}\n\n"
                  f"Solar, Gregorian and Islamic calendar with notes, reminders and prayer times.\n"
                  f"Official Islamic dates up to {upto}.\n\nData folder: {self.default_dir}")

    def open_about(self):
        if self._about_dlg is not None:
            self._show(self._about_dlg)
            return
        dlg = AboutDialog(self.about_text(), self.default_dir)
        dlg.finished.connect(lambda *_: setattr(self, "_about_dlg", None))
        self._about_dlg = dlg
        self._show(dlg)

    def open_hijri_adjust(self):
        """Open Settings at the Islamic date adjustment."""
        self.open_settings()
        dlg = self._settings_dlg
        if dlg is not None and hasattr(dlg, "spin"):
            dlg.show_page("calendar")
            dlg.scroll.ensureWidgetVisible(dlg.spin)
            dlg.spin.setFocus()

    # ---------------------------------------------------------------- dialogs
    def _show(self, dlg):
        if dlg.isMinimized():
            dlg.showNormal()
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def open_note(self, d: date):
        if self._note_dlg is not None:
            self._note_dlg.close()
        dlg = NoteDialog(d, self.store, self.ss)
        dlg.changed.connect(self.widget.refresh)
        dlg.finished.connect(lambda *_: setattr(self, "_note_dlg", None))
        self._note_dlg = dlg
        self._show(dlg)

    def open_settings(self):
        if self._settings_dlg is not None:
            self._show(self._settings_dlg)
            return
        dlg = self._take_spare() or SettingsDialog(self)
        dlg.changed.connect(self._settings_changed)
        dlg.finished.connect(self._settings_closed)
        self._settings_dlg = dlg
        self._show(dlg)

    def _settings_closed(self, *_):
        self._settings_dlg = None
        self._spare_timer.start(SPARE_AFTER)

    # the settings window has some 200 parts: it is made while nothing happens, and used only if no setting changed since
    def _settings_state(self):
        d = asdict(self.ss.data)
        for k in ("x", "y", "tile_x", "tile_y", "hijri_notice"):         # (not shown in the window)
            d.pop(k, None)
        a = QApplication.primaryScreen().availableGeometry()
        return repr(d), i18n.lang(), (a.width(), a.height()), str(self.store.path), style.current_theme(), style.current_accent()

    def _make_spare(self):
        if self._settings_dlg is not None or self._spare_settings is not None:
            return
        w = self.widget
        if (w._scroll_anim.isActive() or w._tile_anim.isActive() or w._ah_anim.isActive()
                or QApplication.mouseButtons() != Qt.MouseButton.NoButton or QApplication.activePopupWidget() is not None
                or w._tile_visible_rect().contains(QCursor.pos())):
            self._spare_timer.start(SPARE_AFTER)               # the calendar is in use: later
            return
        self._spare_key = self._settings_state()
        self._spare_settings = SettingsDialog(self)

    def _drop_spare(self):
        dlg, self._spare_settings, self._spare_key = self._spare_settings, None, None
        if dlg is not None:
            dlg.done(0)                                   # (lets go of the sync signals)
            dlg.deleteLater()

    def _take_spare(self):
        if self._spare_settings is None or self._spare_key != self._settings_state():
            self._drop_spare()
            return None
        dlg, self._spare_settings, self._spare_key = self._spare_settings, None, None
        dlg.refresh_info()
        return dlg

    def open_notes_manager(self):
        if self._manager_dlg is not None:
            self._show(self._manager_dlg)
            return
        dlg = NotesManager(self.store, self.ss)
        dlg.changed.connect(self.widget.refresh)
        dlg.editRequested.connect(self.open_note)
        dlg.finished.connect(lambda *_: setattr(self, "_manager_dlg", None))
        self._manager_dlg = dlg
        self._show(dlg)

    def open_year_view(self):
        if self._year_dlg is not None:
            self._year_dlg.close()
        dlg = YearViewDialog(self.ss, self.store)
        dlg.monthChosen.connect(self._jump_month)
        dlg.finished.connect(lambda *_: setattr(self, "_year_dlg", None))
        self._year_dlg = dlg
        self._show(dlg)

    def _jump_month(self, y, m):
        self.widget.vy, self.widget.vm = calview.clamp_month(self.widget.cal, y, m)
        self.widget.refresh()
        self.show_widget()

    def _jump_date(self, d):
        """'Show on calendar' in the date converter: open that day's month and select the day."""
        self.widget.sel = d
        self.widget.jump_to(d)
        self.show_widget()

    def open_weekly_review(self):
        if self._review_dlg is not None:
            self._review_dlg.close()
        dlg = ReviewDialog(self.store, self.ss)
        dlg.changed.connect(self.widget.refresh)
        dlg.finished.connect(lambda *_: setattr(self, "_review_dlg", None))
        self._review_dlg = dlg
        self._show(dlg)

    def open_export(self):
        from .export import ExportDialog
        if self._export_dlg is not None:
            self._export_dlg.close()
        dlg = ExportDialog(self.store, self.ss, (self.widget.vy, self.widget.vm))
        dlg.finished.connect(lambda *_: setattr(self, "_export_dlg", None))
        self._export_dlg = dlg
        self._show(dlg)

    def open_date_tools(self, tab: int = 0):
        if self._tools_dlg is not None:
            self._tools_dlg.close()
        dlg = DateToolsDialog(self.ss, tab)
        dlg.dateChosen.connect(self._jump_date)
        dlg.finished.connect(lambda *_: setattr(self, "_tools_dlg", None))
        self._tools_dlg = dlg
        self._show(dlg)

    def _wallpaper_accent_changed(self):
        """The wallpaper's colours were re-read (new wallpaper, wake from sleep): the accent may have changed."""
        if themes.accent_follows(self.ss.data) or themes.follows_wall(self.ss.data.theme):
            style.apply(self.app, self.ss)
            self._update_tray()

    def pick_theme(self, theme: str, mode: str):
        """The theme or light / automatic / dark was chosen in the right-click menu ("" = leave as it is)."""
        if theme:
            self.ss.data.theme = theme
        if mode:
            self.ss.data.theme_mode = mode
        self.ss.save()
        self._settings_changed()
        if self._settings_dlg is not None:
            self._settings_dlg.sync_theme()

    def _look_changed(self):
        """Light <-> dark of the widget changed: the app's windows follow it (dialog look "same as the widget")."""
        self._drop_spare()                                # (made in the old look; a new one follows when things are quiet)
        self._spare_timer.start(SPARE_AFTER)
        style.apply(self.app, self.ss)
        self._update_tray()
        dlg = getattr(self, "_settings_dlg", None)
        if dlg is not None and hasattr(dlg, "sync_mode"):
            dlg.sync_mode()

    def _settings_changed(self):
        self._drop_spare()
        self._spare_timer.start(SPARE_AFTER)
        lang_changed = self.ss.data.language != i18n.lang()
        if lang_changed:
            i18n.set_lang(self.ss.data.language)          # (the style below depends on the direction)
        if themes.accent_follows(self.ss.data):
            self.widget._wall_color()                     # make sure the wallpaper's accent is known
        style.apply(self.app, self.ss)
        self._update_tray()
        if lang_changed:
            i18n.set_lang(self.ss.data.language)
            self.app.setLayoutDirection(i18n.layout_dir())
            for name in ("_note_dlg", "_manager_dlg", "_year_dlg", "_tools_dlg", "_review_dlg", "_export_dlg", "_about_dlg"):
                dlg = getattr(self, name)
                if dlg is not None:
                    dlg.close()
            self.widget.setWindowTitle(tr(APP_NAME_FA, APP_NAME_EN))
            self._rebuild_tray_menu()
            old = self._settings_dlg
            if old is not None:
                old.close()
                QTimer.singleShot(0, self.open_settings)
        self.widget.apply_settings()
        self._tray_key = None
        self._update_tray()
        if self.ss.data.reminders:
            QTimer.singleShot(500, self.check_reminders)

    # ---------------------------------------------------------------- reminders
    def check_reminders(self):
        if not self.ss.data.reminders:
            return
        adj = self.ss.data.hijri_adjust
        for n, d, at in self.store.due_reminders(datetime.now(), adj):
            key = (n.id, d.isoformat(), n.rstate.get(d.isoformat(), ""))
            if key in self._shown:
                continue
            self._shown.add(key)
            self._popup(n, d, at)

    def _popup(self, n, d, at):
        occ = ""
        if d != at.date():                      # reminded on another day than the event itself
            from .dialogs import long_date
            from .util import sat_index, weekday_full
            occ = f"{weekday_full(sat_index(d))} {long_date(d, self.ss.data.hijri_adjust, self.ss.data.primary_cal)[0]}"
        dlg = ReminderPopup(n, d, at, occ_text=occ)
        dlg.move(dlg.x() - 24 * len(self._popups), dlg.y() - 24 * len(self._popups))
        dlg.action.connect(lambda name, value, n=n, d=d: self._reminder_action(n, d, name, value))
        dlg.finished.connect(lambda *_: self._popups.remove(dlg) if dlg in self._popups else None)
        self._popups.append(dlg)
        dlg.show()
        dlg.raise_()

    def _reminder_action(self, n, d, name, value):
        if name == "done":
            self.store.set_done(n, d, True)
            self.store.ack(n, d)
        elif name == "drop":
            if not_interested(None, self.store, n, d):
                self.store.ack(n, d)
        elif name == "snooze":
            self.store.snooze(n, d, datetime.fromisoformat(value))
        else:
            self.store.ack(n, d)
        self.widget.refresh()

    # ---------------------------------------------------------------- autostart
    def apply_autostart(self, enable: bool):
        if getattr(sys, "frozen", False):
            cmd = f'"{sys.executable}"'
        else:
            exe = Path(sys.executable)
            pyw = exe.with_name("pythonw.exe")
            main = Path(sys.argv[0]).resolve()
            cmd = f'"{pyw if pyw.exists() else exe}" "{main}"'
        winapi.set_autostart(enable, cmd)

    def quit(self):
        self.widget._closing = True
        self._spare_timer.stop()
        self._drop_spare()
        self.ss.save()
        self.hotkey.shutdown()
        self.phonesync.stop()
        if self.tray:
            self.tray.hide()
        self.app.quit()
