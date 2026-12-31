"""Dialogs: day notes, notes manager, settings."""
from __future__ import annotations

import re
from datetime import date, timedelta

from PySide6.QtCore import QRectF, Qt, QUrl, Signal
from PySide6.QtGui import (QColor, QDesktopServices, QKeySequence, QPainter, QPixmap, QStandardItem,
                           QStandardItemModel)
from PySide6.QtWidgets import (QAbstractItemView, QBoxLayout, QButtonGroup, QCheckBox, QColorDialog, QComboBox,
                               QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame, QGridLayout, QHBoxLayout,
                               QHeaderView, QKeySequenceEdit, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
                               QSlider, QSpinBox, QStackedWidget, QTabWidget, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from . import APP_NAME_EN, APP_NAME_FA
from . import calview, holidays, look, occasions, prayer, repeat, themes
from .i18n import is_fa, tr
from .look import Card, Chips, ColorDot, Header, RoundButton, Switch, ThemePicker, button
from .notes import NONE_RULE
from .themes import THEMES
from .spinner import Spinner
from .tools import DateInput
from .util import fa, resource_path, sat_index, weekday_full

HIGHLIGHTS = (("none", "بدون علامت (فقط در فهرست)", "No mark (listed only)"),
              ("dot", "فقط نقطه‌ی کوچک", "Small dot only"),
              ("full", "کادر و رنگ کامل", "Full border and color"))
PALETTE = ["", "#E5484D", "#F2A33A", "#46B96B", "#2BA7A0", "#4C8DF6", "#8E6BE8", "#E26BA7"]


class _TwoDigit(QSpinBox):
    def textFromValue(self, v):
        return f"{v:02d}"


class TimeBox(QWidget):
    """HH : MM boxes, always drawn left-to-right (QTimeEdit reverses its sections in RTL layouts)."""

    def __init__(self, hh=9, mm=0, parent=None):
        super().__init__(parent)
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.h, self.m = _TwoDigit(), _TwoDigit()
        self.h.setRange(0, 23)
        self.m.setRange(0, 59)
        self.h.setWrapping(True)
        self.m.setWrapping(True)
        for sp in (self.h, self.m):
            sp.setMinimumWidth(78)          # wide enough for "09" next to the arrows
        self.h.setValue(hh)
        self.m.setValue(mm)
        lay.addWidget(self.h)
        lay.addWidget(QLabel(":"))
        lay.addWidget(self.m)

    def set(self, text: str):
        try:
            hh, mm = (int(x) for x in text.split(":"))
            self.h.setValue(hh)
            self.m.setValue(mm)
        except ValueError:
            pass

    def value(self) -> str:
        return f"{self.h.value():02d}:{self.m.value():02d}"


def _swatch(btn: QPushButton, color: str):
    btn.setStyleSheet(f"QPushButton {{ background: {color}; border: 1px solid rgba(128,128,128,120); border-radius: 8px;"
                      f" padding: 0; min-width: 90px; min-height: 30px; }}"
                      f"QPushButton:hover {{ border: 2px solid rgba(128,128,128,200); }}")


def rem_label(n) -> str:
    """Reminder time of a note, with '2 days before' when it is not on the day itself."""
    off = int(getattr(n, "roffset", 0) or 0)
    if off > 0:
        return n.rtime + tr(f" ({fa(off)} روز قبل)", f" ({off} days before)")
    if off < 0:
        return n.rtime + tr(f" ({fa(-off)} روز بعد)", f" ({-off} days after)")
    return n.rtime


def long_date(d: date, adj: int = 0, cal: str = "solar") -> str:
    """Date written in all three calendars, the main one first."""
    parts = []
    for c in (cal,) + tuple(x for x in calview.CALS if x != cal):
        y, m, dd = calview.ymd(c, d, adj)
        parts.append(f"{calview.num(c, dd)} {calview.month_name(c, m)} {calview.num(c, y)}")
    return parts[0], " • ".join(parts[1:])


_BULLET = re.compile(r"^\s*(?:[-*\u2022]|\[\s?\]|\u2610)\s+(\S.*?)\s*$")


def split_checklist(note_text: str, checklist_text: str):
    """(text, items). Lines of the note that start with "- " / "* " / "[ ]" become checklist items, so a list can be
    typed straight into the note box. A single item needs no checklist: it becomes the note itself (it has its own tick)."""
    keep, items = [], []
    for ln in note_text.splitlines():
        m = _BULLET.match(ln)
        (items if m else keep).append(m.group(1) if m else ln)
    items += [x.strip() for x in checklist_text.splitlines() if x.strip()]
    text = "\n".join(keep).strip()
    if len(items) == 1 and not text:
        return items[0], []
    if len(items) >= 2 and not text:
        text = items[0]                    # no title typed: the first line names the checklist in the calendar
    return text, items


def compose_text(note) -> str:
    """The single note box shows the text and the checklist together (items as "- " lines)."""
    derived = note.items and note.text in (note.items[0], tr("چک‌لیست", "Checklist"), "چک‌لیست", "Checklist")
    lines = [] if derived else [note.text]
    return "\n".join(lines + ["- " + i for i in note.items])


def not_interested(parent, store, n, d: date) -> bool:
    """Move a note to "Not interested anymore". Repeating notes: only this date, or all future ones."""
    if n.repeating:
        box = QMessageBox(parent)
        box.setWindowTitle(tr("دیگر علاقه‌ای ندارم", "Not interested anymore"))
        box.setText(tr("این یادداشت تکرارشونده است. کدام را کنار بگذارم؟", "This note repeats. What should be set aside?"))
        only = box.addButton(tr("فقط همین بار", "Only this one"), QMessageBox.ButtonRole.AcceptRole)
        allb = box.addButton(tr("همه‌ی دفعات بعدی", "All future ones"), QMessageBox.ButtonRole.DestructiveRole)
        box.addButton(tr("انصراف", "Cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        box.exec()
        if box.clickedButton() is only:
            store.skip_occurrence(n, d)
            return True
        if box.clickedButton() is allb:
            store.drop(n)
            return True
        return False
    store.drop(n)
    return True


class NoteDialog(QDialog):
    changed = Signal()

    def __init__(self, d: date, store, ss, parent=None):
        super().__init__(parent)
        self.d, self.store, self.ss = d, store, ss
        self.adj = ss.data.hijri_adjust
        self.editing_id = None
        self._loading = False
        from PySide6.QtGui import QGuiApplication
        avail = QGuiApplication.primaryScreen().availableGeometry().height()
        look.window(self, tr("یادداشت‌های روز", "Notes of the day"), 660, min(880, avail - 60))
        self.setMinimumWidth(560)
        self.head = Header("", center=False)
        self.btn_save = button(tr("افزودن یادداشت", "Add note"), "check", primary=True)
        self.btn_save.setDefault(True)
        self.btn_save.clicked.connect(self._save)
        self.head.tail.addWidget(self.btn_save)
        lay = look.page(self, self.head, (18, 4, 18, 14), 10)

        self.hol_lab = QLabel()
        self.hol_lab.setProperty("danger", True)
        self.hol_lab.setWordWrap(True)
        self.occ_lab = QLabel()                   # the day's other official occasions (Persian titles)
        self.occ_lab.setWordWrap(True)
        self.occ_lab.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.occ_lab.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        # two columns: under each other in a narrow window, side by side in a wide (maximized) one
        col_a, col_b = QVBoxLayout(), QVBoxLayout()
        for c in (col_a, col_b):
            c.setSpacing(12)
        col_a.addWidget(self.hol_lab)
        col_a.addWidget(self.occ_lab)

        self.day_box = Card(tr("یادداشت‌های این روز (تیک = انجام شد)", "Notes of this day (tick = done)"))
        dv = QVBoxLayout(self.day_box)
        self.list = QListWidget()
        self.list.itemSelectionChanged.connect(self._on_select)
        self.list.itemChanged.connect(self._on_check)
        dv.addWidget(self.list)
        col_a.addWidget(self.day_box)

        self.items_box = Card(tr("چک‌لیست این یادداشت", "Checklist of this note"))
        iv = QVBoxLayout(self.items_box)
        self.items_list = QListWidget()
        self.items_list.setMaximumHeight(120)
        self.items_list.itemChanged.connect(self._on_item_check)
        iv.addWidget(self.items_list)
        col_a.addWidget(self.items_box)

        form = Card(tr("متن یادداشت", "Note"))
        fv = QVBoxLayout(form)
        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText(tr("یادداشت…", "Note…"))
        self.edit.setMinimumHeight(130)
        fv.addWidget(self.edit, 1)
        tip = QLabel(tr("هر خطی که با «- » شروع شود، یک مورد چک‌لیست می‌شود.", "Lines starting with \"- \" become checklist items."))
        tip.setProperty("hint", True)
        tip.setWordWrap(True)
        fv.addWidget(tip)
        col_a.addWidget(form, 1)

        g_date = Card(tr("تاریخ", "Date"))
        gv = QVBoxLayout(g_date)
        self.note_date = DateInput(d, ss.data.primary_cal, self.adj)
        self.note_date.changed.connect(self._note_date_changed)
        gv.addWidget(self.note_date)
        self.date_all = QLabel()
        self.date_all.setProperty("hint", True)
        self.date_all.setWordWrap(True)
        gv.addWidget(self.date_all)
        self.date_hint = QLabel(tr("این یادداشت تکرارشونده است؛ این تاریخ، شروعِ تکرار است.",
                                   "This note repeats; this date is the start of the series."))
        self.date_hint.setProperty("hint", True)
        self.date_hint.setWordWrap(True)
        gv.addWidget(self.date_hint)
        col_b.addWidget(g_date)

        g_col = Card(tr("رنگ", "Color"))
        crow = QHBoxLayout(g_col)
        crow.setSpacing(4)
        self.color_group = QButtonGroup(self)
        self.color_btns = {}
        for c in PALETTE:
            b = ColorDot(c or ss.data.note_color, tr("رنگ پیش‌فرض", "Default color") if not c else c)
            self.color_group.addButton(b)
            self.color_btns[c] = b
            crow.addWidget(b)
        crow.addStretch(1)
        col_b.addWidget(g_col)

        g_mark = Card(tr("نشان‌دار کردن روز در تقویم", "Mark this day in the calendar"))
        mv = QVBoxLayout(g_mark)
        self.hl = QComboBox()
        for key, fa_t, en_t in (("none", "بدون", "None"), ("dot", "نقطه", "Dot"), ("full", "کادر و رنگ", "Border and color")):
            self.hl.addItem(tr(fa_t, en_t), key)
        mv.addWidget(Chips(self.hl))
        col_b.addWidget(g_mark)

        # 1.5 (Altaf): the reminder asks for the DATE first (today by default), then the time
        g_rem = Card(tr("یادآوری", "Reminder"))
        rmv = QVBoxLayout(g_rem)
        self.rem_chk = Switch(tr("یادآوری کن", "Remind me"))
        self.rem_time = TimeBox(9, 0)
        self.rem_chk.toggled.connect(self._rem_switched)
        self._roff = 0                           # reminder = this many days before the note's date
        self.rem_body = QWidget()
        rb_ = QVBoxLayout(self.rem_body)
        rb_.setContentsMargins(0, 0, 0, 0)
        r2row = QHBoxLayout()
        self.rem_on_lbl = QLabel(tr("در تاریخ:", "on the date:"))
        self.rem_date = DateInput(d, ss.data.primary_cal, self.adj)
        self.rem_date.changed.connect(self._rem_date_changed)
        self.rem_before = QSpinBox()
        self.rem_before.setRange(0, 30)
        self.rem_before.valueChanged.connect(self._rem_before_changed)
        self.rem_before_lbl = QLabel(tr("روز قبل از هر نوبت", "days before each occurrence"))
        r2row.addWidget(self.rem_on_lbl)
        r2row.addWidget(self.rem_date, 1)
        r2row.addWidget(self.rem_before)
        r2row.addWidget(self.rem_before_lbl)
        r2row.addStretch(1)
        rb_.addLayout(r2row)
        rrow = QHBoxLayout()
        self.rem_at_lbl = QLabel(tr("در ساعت:", "at:"))
        rrow.addWidget(self.rem_at_lbl)
        rrow.addWidget(self.rem_time)
        rrow.addStretch(1)
        rb_.addLayout(rrow)
        self.rem_body.setVisible(False)
        self.rem_chk.toggled.connect(self.rem_body.setVisible)
        rmv.addWidget(self.rem_chk)
        rmv.addWidget(self.rem_body)

        # ---- repeat builder
        rb = Card(tr("تکرار", "Repeat"))
        rv = QVBoxLayout(rb)
        r1 = QHBoxLayout()
        self.kind = QComboBox()
        for key, fa_t, en_t in (("none", "بدون تکرار", "Does not repeat"), ("days", "هر چند روز", "Every N days"),
                                ("weeks", "هر چند هفته", "Every N weeks"), ("months", "هر چند ماه", "Every N months"),
                                ("years", "هر چند سال", "Every N years"),
                                ("nth_weekday", "روزی از هفته در ماه (مثلاً اولین جمعه)",
                                 "A weekday of the month (e.g. first Friday)")):
            self.kind.addItem(tr(fa_t, en_t), key)
        self.n_lbl = QLabel(tr("هر", "Every"))
        self.n = QSpinBox()
        self.n.setRange(1, 999)
        self.n.setMinimumWidth(78)
        r1.addWidget(self.n_lbl)
        r1.addWidget(self.n)
        r1.addStretch(1)
        rv.addWidget(Chips(self.kind))
        # one click for "every Islamic month" (Altaf 2026-12-24); the day is chosen below
        self.btn_hijri = button(tr("هر ماه قمری", "Every Islamic month"), "repeat")
        self.btn_hijri.setCheckable(True)
        self.btn_hijri.setProperty("chip", True)
        self.btn_hijri.clicked.connect(self._every_islamic_month)
        hr = QHBoxLayout()
        hr.addWidget(self.btn_hijri)
        hr.addStretch(1)
        rv.addLayout(hr)
        rv.addLayout(r1)

        self.cal_row = QWidget()
        cr = QHBoxLayout(self.cal_row)
        cr.setContentsMargins(0, 0, 0, 0)
        cr.addWidget(QLabel(tr("بر اساس تقویم:", "Using the calendar:")))
        self.cal = QComboBox()
        for c in calview.CALS:
            self.cal.addItem(calview.cal_name(c), c)
        cr.addWidget(self.cal)
        cr.addStretch(1)
        rv.addWidget(self.cal_row)

        # monthly notes: the day of the month, e.g. the 29th of every Islamic month
        self._mday = None                        # the picked day; None = the day of the note's own date
        self._mday_from = d                      # the first picked day on or after this date is the start
        self._setting_mday = False
        self.mday_row = QWidget()
        md = QHBoxLayout(self.mday_row)
        md.setContentsMargins(0, 0, 0, 0)
        md.addWidget(QLabel(tr("روز ماه:", "Day of the month:")))
        self.mday = QSpinBox()
        self.mday.setMinimumWidth(78)
        self.mday.setRange(1, 31)
        self.mday.valueChanged.connect(self._mday_changed)
        md.addWidget(self.mday)
        md.addStretch(1)
        rv.addWidget(self.mday_row)
        self.mday_hint = QLabel(tr("در ماه‌های کوتاه‌تر، روز آخر ماه یادآوری می‌شود.", "In shorter months it comes on the last day."))
        self.mday_hint.setProperty("hint", True)
        self.mday_hint.setWordWrap(True)
        rv.addWidget(self.mday_hint)

        self.wd_row = QWidget()
        wr = look.FlowLayout(self.wd_row, 10)
        self.wd_checks = []
        for i in range(7):
            c = QCheckBox(weekday_full(i))
            self.wd_checks.append(c)
            wr.addWidget(c)
        rv.addWidget(self.wd_row)

        self.nth_row = QWidget()
        nr = QHBoxLayout(self.nth_row)
        nr.setContentsMargins(0, 0, 0, 0)
        self.nth = QComboBox()
        for v in (1, 2, 3, 4, -1):
            self.nth.addItem(repeat.nth_label(v), v)
        self.wd_combo = QComboBox()
        for i in range(7):
            self.wd_combo.addItem(weekday_full(i))
        nr.addWidget(self.nth)
        nr.addWidget(self.wd_combo)
        nr.addStretch(1)
        rv.addWidget(self.nth_row)

        self.end_row = QWidget()
        er = QHBoxLayout(self.end_row)
        er.setContentsMargins(0, 0, 0, 0)
        er.addWidget(QLabel(tr("پایان:", "Ends:")))
        self.end = QComboBox()
        self.end.addItem(tr("هرگز", "Never"), "never")
        self.end.addItem(tr("در تاریخ", "On date"), "date")
        self.end.addItem(tr("پس از چند بار", "After N times"), "count")
        er.addWidget(self.end)
        self.end_count = QSpinBox()
        self.end_count.setMinimumWidth(84)
        self.end_count.setRange(1, 9999)
        self.end_count.setValue(10)
        self.end_date = DateInput(date.today(), ss.data.primary_cal, self.adj)
        er.addWidget(self.end_count)
        er.addWidget(self.end_date)
        er.addStretch(1)
        rv.addWidget(self.end_row)

        self.origin_row = QWidget()
        orr = QHBoxLayout(self.origin_row)
        orr.setContentsMargins(0, 0, 0, 0)
        self.origin_chk = QCheckBox(tr("سال تولد/شروع (برای نمایش سن):", "Birth / start year (to show the age):"))
        self.origin = QSpinBox()
        self.origin.setMinimumWidth(90)
        self.origin.setRange(1, 2500)
        self.origin.setEnabled(False)
        self.origin_chk.toggled.connect(self.origin.setEnabled)
        orr.addWidget(self.origin_chk)
        orr.addWidget(self.origin)
        orr.addStretch(1)
        rv.addWidget(self.origin_row)
        self.rule_text = QLabel()
        self.rule_text.setProperty("hint", True)
        self.rule_text.setWordWrap(True)
        rv.addWidget(self.rule_text)
        col_b.addWidget(rb)
        col_b.addWidget(g_rem)
        col_b.addStretch(1)
        body = QWidget()
        self.cols = QBoxLayout(QBoxLayout.Direction.TopToBottom, body)
        self.cols.setContentsMargins(0, 0, 6, 0)
        self.cols.setSpacing(12)
        self.cols.addLayout(col_a, 1)
        self.cols.addLayout(col_b, 1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(body)
        lay.addWidget(scroll, 1)
        self._show_day()

        for w in (self.kind, self.cal, self.end, self.nth, self.wd_combo):
            w.currentIndexChanged.connect(self._refresh_rule_ui)
        self.n.valueChanged.connect(self._refresh_rule_ui)
        self.end_count.valueChanged.connect(self._refresh_rule_ui)
        self.origin_chk.toggled.connect(self._refresh_rule_ui)
        for c in self.wd_checks:
            c.toggled.connect(self._refresh_rule_ui)

        row = QHBoxLayout()
        self.btn_new = button(tr("یادداشت جدید", "New note"), "plus")
        self.btn_new.clicked.connect(self._new)
        self.btn_drop = button(tr("دیگر علاقه‌ای ندارم", "Not interested anymore"), "archive")
        self.btn_drop.clicked.connect(self._not_interested)
        self.btn_del = button(tr("حذف", "Delete"), "trash", danger=True)
        self.btn_del.clicked.connect(self._delete)
        self.btn_close = button(tr("بستن", "Close"))
        self.btn_close.clicked.connect(self.accept)
        for b in (self.btn_new, self.btn_drop, self.btn_del, self.btn_close):
            b.setAutoDefault(False)
        for b in (self.btn_new, self.btn_drop, self.btn_del):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(self.btn_close)
        lay.addLayout(row)
        self._reload()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "cols"):
            wide = self.width() >= 980
            self.cols.setDirection(QBoxLayout.Direction.LeftToRight if wide else QBoxLayout.Direction.TopToBottom)
            self.edit.setMinimumHeight(220 if wide else 130)

    # ---------------------------------------------------------------- repeat form
    def _start(self) -> date:
        v = self.note_date.value() if hasattr(self, "note_date") else None
        if v is not None:
            return v
        if self.editing_id:
            n = self._note()
            if n:
                return n.start
        return self.d

    def _show_day(self):
        d = self.d
        main, rest = long_date(d, self.adj, self.ss.data.primary_cal)
        self.head.set_text(f"{weekday_full(sat_index(d))} {main}", rest)
        hol = holidays.holidays_for(d, self.adj)
        self.hol_lab.setText(tr("تعطیل رسمی: ", "Official holiday: ") + " / ".join(hol) if hol else "")
        self.hol_lab.setVisible(bool(hol))
        occ = occasions.day_items(d, self.adj, self.ss.data)
        self.occ_lab.setText("\n".join("• " + x for x in occ))
        self.occ_lab.setVisible(bool(occ))

    # ---------------------------------------------------------------- note date / reminder date
    def _set_roff(self, off: int):
        self._roff = int(off)
        self._loading_rem = True
        self.rem_before.setValue(max(0, min(30, self._roff)))
        self.rem_date.set_date(self._start() - timedelta(days=self._roff))
        self._loading_rem = False

    def _note_date_changed(self):
        if self._loading:
            return
        self._mday = None                            # a date chosen by hand brings its own day of the month
        self._mday_from = self._start()
        self._set_roff(self._roff)                   # the reminder keeps its distance to the note
        self._refresh_rule_ui()

    # ---------------------------------------------------------------- day of the month
    def _every_islamic_month(self):
        self.n.setValue(1)
        self.cal.setCurrentIndex(self.cal.findData("hijri"))
        self.kind.setCurrentIndex(self.kind.findData("months"))
        self._refresh_rule_ui()                      # (a second click must not leave the button unpressed)

    def _mday_changed(self, day):
        if self._loading or self._setting_mday:
            return
        self._mday = day
        self._refresh_rule_ui()

    def _sync_mday(self):
        """Monthly notes: move the note's date to the first picked day, and show the day in the box."""
        cal = self.cal.currentData()
        if self._mday is not None:
            self._mday = min(self._mday, repeat.max_day(cal))
            when = repeat.first_on_day(cal, self._mday, self._mday_from, self.adj)
            if when != self._start():
                self.note_date.set_date(when)
                self._set_roff(self._roff)
        self._setting_mday = True
        self.mday.setRange(1, repeat.max_day(cal))
        self.mday.setValue(self._mday or calview.ymd(cal, self._start(), self.adj)[2])
        self._setting_mday = False
        self.mday_hint.setVisible(self.mday.value() > (28 if cal == "gregorian" else 29))

    def _rem_switched(self, on):
        """A new reminder starts on today's date (when the note is today or later), then the time is chosen."""
        if not on or getattr(self, "_loading", False) or getattr(self, "_loading_rem", False):
            return
        if self.kind.currentData() == "none":
            st = self._start()
            if st is not None and st >= date.today():
                self._set_roff((st - date.today()).days)
        self.rem_time.setFocus()

    def _rem_date_changed(self):
        if getattr(self, "_loading_rem", False):
            return
        v = self.rem_date.value()
        if v is not None:
            self._roff = (self._start() - v).days

    def _rem_before_changed(self, v):
        if getattr(self, "_loading_rem", False):
            return
        self._set_roff(v)

    def _refresh_rule_ui(self, *_):
        k = self.kind.currentData()
        rep = k != "none"
        self.btn_hijri.setChecked(k == "months" and self.cal.currentData() == "hijri" and self.n.value() == 1)
        self.mday_row.setVisible(k == "months")
        self.mday_hint.setVisible(False)
        if k == "months" and not self._loading:
            self._sync_mday()
        self.date_all.setText(" • ".join(long_date(self._start(), self.adj, self.ss.data.primary_cal)))
        self.date_hint.setVisible(rep)
        self.rem_on_lbl.setVisible(not rep)
        self.rem_date.setVisible(not rep)
        self.rem_before.setVisible(rep)
        self.rem_before_lbl.setVisible(rep)
        if rep and not 0 <= self._roff <= 30 and not self._loading:
            self._set_roff(max(0, min(30, self._roff)))
        self.n_lbl.setVisible(rep)
        self.n.setVisible(rep)
        self.cal_row.setVisible(k in ("months", "years", "nth_weekday"))
        self.wd_row.setVisible(k == "weeks")
        self.nth_row.setVisible(k == "nth_weekday")
        self.end_row.setVisible(rep)
        self.end_count.setVisible(rep and self.end.currentData() == "count")
        self.end_date.setVisible(rep and self.end.currentData() == "date")
        self.origin_row.setVisible(k == "years")
        # lunar calendar cannot be used for "first Friday" style rules
        hijri_idx = calview.CALS.index("hijri")
        item = self.cal.model().item(hijri_idx)
        if item is not None:
            enabled = k != "nth_weekday"
            item.setEnabled(enabled)
            if not enabled and self.cal.currentData() == "hijri":
                self.cal.setCurrentIndex(calview.CALS.index("gregorian"))
        if k == "years" and not self.origin_chk.isChecked() and not self._loading:
            self.origin.setValue(calview.ymd(self.cal.currentData(), self._start(), self.adj)[0])
        self.rule_text.setText(tr("خلاصه: ", "Summary: ") + repeat.describe(self._rule(), self._start()))

    def _rule(self) -> dict:
        k = self.kind.currentData()
        if k == "none":
            return dict(NONE_RULE)
        kw = {"n": self.n.value(), "cal": "gregorian"}
        if k in ("months", "years", "nth_weekday"):
            kw["cal"] = self.cal.currentData()
        if k == "months" and self._mday is not None:
            kw["ad"] = self._mday
        if k == "weeks":
            kw["weekdays"] = [i for i, c in enumerate(self.wd_checks) if c.isChecked()] or None
        if k == "nth_weekday":
            kw["nth"] = self.nth.currentData()
            kw["wd"] = self.wd_combo.currentIndex()
        e = self.end.currentData()
        kw["end"] = e
        if e == "count":
            kw["end_count"] = self.end_count.value()
        elif e == "date":
            ed = self.end_date.value()
            kw["end_date"] = ed.isoformat() if ed else ""
            if not ed:
                kw["end"] = "never"
        if k == "years" and self.origin_chk.isChecked():
            kw["origin"] = self.origin.value()
        return repeat.make_rule(k, self._start(), self.adj, **kw)

    def _load_rule(self, rule: dict, start: date):
        self._loading = True
        k = rule.get("kind", "none")
        self.kind.setCurrentIndex(max(0, self.kind.findData(k)))
        self.n.setValue(int(rule.get("n", 1) or 1))
        self.cal.setCurrentIndex(max(0, self.cal.findData(rule.get("cal", "gregorian"))))
        ad = int(rule.get("ad") or 0) if k == "months" else 0
        own = calview.ymd(rule.get("cal", "gregorian"), start, self.adj)[2]
        self._mday, self._mday_from = (ad if ad > 0 and ad != own else None), start
        wds = rule.get("weekdays") or [sat_index(start)]
        for i, c in enumerate(self.wd_checks):
            c.setChecked(i in wds)
        self.nth.setCurrentIndex(max(0, self.nth.findData(rule.get("nth", 1))))
        self.wd_combo.setCurrentIndex(int(rule.get("wd", sat_index(start))))
        self.end.setCurrentIndex(max(0, self.end.findData(rule.get("end", "never"))))
        self.end_count.setValue(int(rule.get("end_count", 10) or 10))
        if rule.get("end_date"):
            try:
                self.end_date.set_date(date.fromisoformat(rule["end_date"]))
            except ValueError:
                pass
        self.origin_chk.setChecked(bool(rule.get("origin")))
        self.origin.setValue(int(rule.get("origin") or calview.ymd(rule.get("cal", "gregorian"), start, self.adj)[0]))
        self._loading = False
        self._refresh_rule_ui()

    # ---------------------------------------------------------------- list handling
    def _note(self):
        return next((n for n in self.store.notes if n.id == self.editing_id), None)

    def _reload(self, keep_id=None):
        self._loading = True
        self.list.clear()
        self.day_box.setVisible(bool(self.store.notes_for(self.d, self.adj)))
        for n in self.store.notes_for(self.d, self.adj):
            tag = f"  —  {repeat.describe(n.rule, n.start)}" if n.repeating else ""
            rem = f"  ⏰ {rem_label(n)}" if n.rtime else ""
            it = QListWidgetItem(n.text.replace("\n", " ⏎ ") + tag + rem)
            it.setData(Qt.ItemDataRole.UserRole, n.id)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if self.store.is_done(n, self.d) else Qt.CheckState.Unchecked)
            self.list.addItem(it)
        self._loading = False
        n = self.list.count()                    # as tall as its notes, up to five
        self.list.setFixedHeight(min(5, max(1, n)) * max(30, self.list.sizeHintForRow(0)) + 14)
        if keep_id:
            for i in range(self.list.count()):
                if self.list.item(i).data(Qt.ItemDataRole.UserRole) == keep_id:
                    self.list.setCurrentRow(i)
                    return
        self._new(clear_selection=False)

    def _on_check(self, item):
        if self._loading:
            return
        n = next((x for x in self.store.notes if x.id == item.data(Qt.ItemDataRole.UserRole)), None)
        if n:
            self.store.set_done(n, self.d, item.checkState() == Qt.CheckState.Checked)
            if n.id == self.editing_id:
                self._fill_items(n)
            self.changed.emit()

    def _on_item_check(self, item):
        if self._loading:
            return
        n = self._note()
        if n:
            self.store.set_item(n, self.d, self.items_list.row(item), item.checkState() == Qt.CheckState.Checked)
            self._loading = True
            self.list.blockSignals(True)
            for i in range(self.list.count()):
                it = self.list.item(i)
                if it.data(Qt.ItemDataRole.UserRole) == n.id:
                    it.setCheckState(Qt.CheckState.Checked if self.store.is_done(n, self.d) else Qt.CheckState.Unchecked)
            self.list.blockSignals(False)
            self._loading = False
            self.changed.emit()

    def _fill_items(self, n):
        self._loading = True
        self.items_list.clear()
        ticked = set(n.ticks.get(self.d.isoformat(), []))
        for i, text in enumerate(n.items):
            it = QListWidgetItem(text)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if i in ticked else Qt.CheckState.Unchecked)
            self.items_list.addItem(it)
        self.items_box.setVisible(bool(n.items))
        self._loading = False

    def _on_select(self):
        items = self.list.selectedItems()
        if not items or self._loading:
            return
        nid = items[0].data(Qt.ItemDataRole.UserRole)
        note = next((n for n in self.store.notes if n.id == nid), None)
        if not note:
            return
        self.editing_id = nid
        self.edit.setPlainText(compose_text(note))
        self.color_btns.get(note.color, self.color_btns[""]).setChecked(True)
        self.hl.setCurrentIndex(max(0, self.hl.findData(note.highlight)))
        self.rem_chk.setChecked(bool(note.rtime))
        if note.rtime:
            self.rem_time.set(note.rtime)
        self._loading = True
        self.note_date.set_date(note.start)
        self._loading = False
        self._set_roff(getattr(note, "roffset", 0) or 0)
        self._load_rule(note.rule, note.start)
        self._fill_items(note)
        self.btn_drop.setEnabled(True)
        self.btn_del.setEnabled(True)
        self.btn_save.setText(tr("ذخیره", "Save"))

    def _new(self, clear_selection=True):
        if clear_selection:
            self.list.clearSelection()
        self.editing_id = None
        self.edit.clear()
        self.color_btns[""].setChecked(True)
        self.hl.setCurrentIndex(max(0, self.hl.findData(self.ss.data.default_highlight)))
        self.rem_chk.setChecked(False)
        self.items_box.setVisible(False)
        self._loading = True
        self.note_date.set_date(self.d)
        self._loading = False
        self._set_roff(0)
        self._load_rule(dict(NONE_RULE), self.d)
        self.nth.setCurrentIndex(max(0, self.nth.findData(min(4, (self.d.day - 1) // 7 + 1))))
        self.btn_drop.setEnabled(False)
        self.btn_del.setEnabled(False)
        self.btn_save.setText(tr("افزودن یادداشت", "Add note"))

    def _color(self) -> str:
        for c, b in self.color_btns.items():
            if b.isChecked():
                return c
        return ""

    def _save(self):
        text, items = split_checklist(self.edit.toPlainText(), "")
        if not text:
            return
        rtime = self.rem_time.value() if self.rem_chk.isChecked() else ""
        rule = self._rule()
        when = self._start()
        roff = self._roff if rtime else 0
        if rule.get("kind", "none") != "none":
            roff = max(0, min(30, roff))
        fields_ = dict(color=self._color(), items=items, rtime=rtime, roffset=roff, highlight=self.hl.currentData())
        if self.editing_id:
            n = self._note()
            if n and (rtime != n.rtime or roff != getattr(n, "roffset", 0) or when != n.start):
                fields_["rstate"] = {}
            self.store.update(self.editing_id, text=text, rule=rule, greg=when.isoformat(), **fields_)
            keep = self.editing_id
        else:
            keep = self.store.add(when, text, rule, self.adj, **fields_).id
        saved = next((x for x in self.store.notes if x.id == keep), None)
        if saved is not None and not self.store.matches(saved, self.d, self.adj) and not saved.dropped:
            self.d = when                            # the note moved to another day: follow it
            self._show_day()
        self._reload(keep_id=keep)
        self.changed.emit()

    def _not_interested(self):
        n = self._note()
        if n and not_interested(self, self.store, n, self.d):
            self._reload()
            self.changed.emit()

    def _delete(self):
        n = self._note()
        if not n:
            return
        if n.repeating:
            ok = QMessageBox.question(self, tr("حذف", "Delete"),
                                      tr("این یادداشت تکرارشونده است و از همه‌ی دفعات حذف می‌شود. ادامه می‌دهید؟",
                                         "This note repeats and will be deleted everywhere. Continue?"))
            if ok != QMessageBox.StandardButton.Yes:
                return
        self.store.delete(n.id)
        self._reload()
        self.changed.emit()


class NotesManager(QDialog):
    changed = Signal()
    editRequested = Signal(object)

    def __init__(self, store, ss, parent=None):
        super().__init__(parent)
        self.store, self.ss = store, ss
        look.window(self, tr("مدیریت یادداشت‌ها", "Manage notes"), 860, 600)
        lay = look.page(self, Header(tr("مدیریت و جستجوی یادداشت‌ها", "Manage and search notes")))
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("جستجو در همه‌ی یادداشت‌ها…", "Search all notes…"))
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumHeight(38)
        self.search.textChanged.connect(self.reload)
        lay.addWidget(self.search)
        self.tabs = QTabWidget()
        self.tables = []
        for label in (tr("فعال", "Active"), tr("دیگر علاقه‌ای ندارم", "Not interested")):
            t = QTableWidget(0, 4)
            t.setHorizontalHeaderLabels([tr("تاریخ", "Date"), tr("یادداشت", "Note"),
                                         tr("تکرار", "Repeat"), tr("وضعیت", "Status")])
            t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            t.verticalHeader().hide()
            t.setShowGrid(False)
            h = t.horizontalHeader()
            h.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
            h.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
            h.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            h.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
            t.cellDoubleClicked.connect(lambda *_: self._edit())
            self.tabs.addTab(t, label)
            self.tables.append(t)
        lay.addWidget(self.tabs, 1)
        row = QHBoxLayout()
        self.b_edit = button(tr("ویرایش", "Edit"), "edit", primary=True)
        self.b_edit.clicked.connect(self._edit)
        self.b_move = button("", "archive")
        self.b_move.clicked.connect(self._move)
        b2 = button(tr("حذف", "Delete"), "trash", danger=True)
        b2.clicked.connect(self._delete)
        b3 = button(tr("بستن", "Close"))
        b3.clicked.connect(self.accept)
        for b in (self.b_edit, self.b_move, b2):
            row.addWidget(b)
        row.addStretch(1)
        row.addWidget(b3)
        lay.addLayout(row)
        self.tabs.currentChanged.connect(self._tab_changed)
        self._ids = [[], []]
        self.reload()
        self._tab_changed()

    def _tab_changed(self, *_):
        self.b_move.setText(tr("دیگر علاقه‌ای ندارم", "Not interested anymore") if self.tabs.currentIndex() == 0
                            else tr("بازگردانی", "Restore"))

    def _when(self, n) -> str:
        d = n.start
        y, m, dd = calview.ymd(self.ss.data.primary_cal, d, self.ss.data.hijri_adjust)
        c = self.ss.data.primary_cal
        return f"{calview.num(c, dd)} {calview.month_name(c, m)} {calview.num(c, y)}"

    def reload(self, *_):
        found = self.store.search(self.search.text())
        for idx, dropped in ((0, False), (1, True)):
            notes = sorted((n for n in found if n.dropped == dropped), key=lambda n: n.greg)
            t = self.tables[idx]
            t.setRowCount(len(notes))
            self._ids[idx] = []
            for i, n in enumerate(notes):
                status = []
                if not n.repeating and self.store.is_done(n, n.start):
                    status.append(tr("انجام شد", "Done"))
                if n.rtime:
                    status.append("⏰ " + rem_label(n))
                if n.items:
                    status.append(tr(f"چک‌لیست {fa(len(n.items))}", f"{len(n.items)} items"))
                t.setItem(i, 0, QTableWidgetItem(self._when(n)))
                t.setItem(i, 1, QTableWidgetItem(n.text.replace("\n", " ")))
                t.setItem(i, 2, QTableWidgetItem(repeat.describe(n.rule, n.start)))
                t.setItem(i, 3, QTableWidgetItem(" • ".join(status)))
                self._ids[idx].append(n.id)

    def _current(self):
        idx = self.tabs.currentIndex()
        r = self.tables[idx].currentRow()
        nid = self._ids[idx][r] if 0 <= r < len(self._ids[idx]) else None
        return next((n for n in self.store.notes if n.id == nid), None)

    def _edit(self):
        n = self._current()
        if n:
            self.editRequested.emit(n.start)

    def _move(self):
        n = self._current()
        if not n:
            return
        (self.store.restore if n.dropped else self.store.drop)(n)
        self.reload()
        self.changed.emit()

    def _delete(self):
        n = self._current()
        if not n:
            return
        if QMessageBox.question(self, tr("حذف", "Delete"), tr("این یادداشت حذف شود؟", "Delete this note?")) \
                == QMessageBox.StandardButton.Yes:
            self.store.delete(n.id)
            self.reload()
            self.changed.emit()


class SettingsDialog(QDialog):
    changed = Signal()

    def __init__(self, ctrl, parent=None):
        super().__init__(parent)
        self.ctrl = ctrl
        self.ss = ctrl.ss
        s = self.ss.data
        look.window(self, tr("تنظیمات", "Settings"), 600, 780)
        self.setMinimumWidth(500)
        self.spinner = Spinner(self)
        self.head = Header(tr("تنظیمات", "Settings"))
        self.b_back = RoundButton("back_r" if is_fa() else "back_l", tr("بازگشت", "Back"))
        self.b_back.clicked.connect(lambda: self.show_page(""))
        self.head.lead.addWidget(self.b_back)
        outer = look.page(self, self.head, (18, 6, 18, 14), 10)
        self.columns = QHBoxLayout()
        self.columns.setSpacing(18)
        outer.addLayout(self.columns, 1)
        self.stack = QStackedWidget()
        self.columns.addWidget(self.stack, 1)
        self._pages = {}
        self._page_titles = {}
        self._page_list = self._scroll()               # the list of pages; stands beside the page in a wide window
        lw = QWidget()
        self._page_list.setWidget(lw)
        self._page_list_lay = QVBoxLayout(lw)
        self._page_list_lay.setContentsMargins(2, 4, 2, 4)
        self._page_list_lay.setSpacing(12)
        self.stack.addWidget(self._page_list)
        self._page_buttons = {}
        self._wide = False
        self.current_page = ""

        def card():
            g = look.RowGroup()
            self._page_list_lay.addWidget(g)
            return g

        def row(cl, title, sub, ic, color, on_click):
            b = look.PageRow(title, sub, ic, color, alt=self._alt)
            self._alt = not self._alt
            b.clicked.connect(on_click)
            cl.add(b)
            return b
        self._alt = False

        def page(key, fa_t, en_t, ic, color, cl):
            sc = self._scroll()
            w = QWidget()
            pl = QVBoxLayout(w)
            pl.setContentsMargins(2, 2, 6, 2)
            pl.setSpacing(12)
            sc.setWidget(w)
            self.stack.addWidget(sc)
            self._pages[key] = sc
            self._page_titles[key] = tr(fa_t, en_t)
            self._page_buttons[key] = row(cl, tr(fa_t, en_t), "", ic, color, lambda _=False, k=key: self.show_page(k))
            return sc, pl

        c1 = card()
        self.scroll, lay_cal = page("calendar", "زبان و تقویم", "Language and calendar", "globe", "#4F9E93", c1)
        _sc, lay_look = page("look", "ظاهر", "Appearance", "palette", "#6E5FA8", c1)
        _sc, lay_pray = page("prayer", "اوقات شرعی", "Prayer times", "mosque", "#C39A45", c1)
        _sc, lay_place = page("place", "جای ویجت و رفتار", "Widget position and behaviour", "monitor", "#C6774A", c1)
        c2 = card()
        _sc, lay_notes = page("notes", "یادداشت‌ها و پشتیبان", "Notes and backup", "notes", "#5B8FB0", c2)
        _sc, lay_sync = page("sync", "همگام‌سازی", "Sync", "wifi", "#2F5E63", c2)
        c3 = card()
        from . import __version__
        row(c3, tr("درباره‌ی مواقیت", "About Mawaqit"), tr("نسخه‌ی ", "Version ") + fa(__version__), "info", "#7F9BA3",
            lambda _=False: getattr(self.ctrl, "open_about", lambda: None)())
        self._page_list_lay.addStretch(1)

        # --- language & calendar
        g0 = Card(tr("زبان و تقویم اصلی", "Language and main calendar"))
        f0 = QFormLayout(g0)
        self.lang = QComboBox()
        self.lang.addItem("فارسی", "fa")
        self.lang.addItem("English", "en")
        self.lang.setCurrentIndex(self.lang.findData(s.language))
        self.lang.currentIndexChanged.connect(lambda: self._set("language", self.lang.currentData()))
        f0.addRow(tr("زبان برنامه:", "Interface language:"), self.lang)
        self.pcal = QComboBox()
        for c in calview.CALS:
            self.pcal.addItem(calview.cal_name(c), c)
        self.pcal.setCurrentIndex(self.pcal.findData(s.primary_cal))
        self.pcal.currentIndexChanged.connect(lambda: self._set("primary_cal", self.pcal.currentData()))
        f0.addRow(tr("تقویم اصلی (ارقام بزرگ):", "Main calendar (big digits):"), self.pcal)
        lay_cal.addWidget(g0)

        # --- appearance
        g1 = Card(tr("پوسته", "Theme"))
        f1 = QFormLayout(g1)
        self.theme = QComboBox()
        for key, th in THEMES.items():
            self.theme.addItem(th.label if tr("a", "b") == "a" else th.label_en, key)
        self.theme.setCurrentIndex(max(0, self.theme.findData(s.theme)))
        self.theme.currentIndexChanged.connect(lambda: self._theme_picked())
        self.theme_picker = ThemePicker(self.theme)
        f1.addRow(self.theme_picker)
        self.wallmode = QComboBox()
        for key, fa_t, en_t in (("auto", "خودکار با طلوع و غروب", "Automatic by sunrise and sunset"),
                                ("light", "روشن", "Light"), ("dark", "تیره", "Dark")):
            self.wallmode.addItem(tr(fa_t, en_t), key)
        self.wallmode.setCurrentIndex(max(0, self.wallmode.findData(getattr(s, "theme_mode", "auto"))))
        self.wallmode.currentIndexChanged.connect(lambda: self._set("theme_mode", self.wallmode.currentData()))
        self.wallmode_lbl = QLabel(tr("روشن / تیره:", "Light / dark:"))
        f1.addRow(self.wallmode_lbl)
        self.mode_chips = Chips(self.wallmode, ("auto", "sun", "moon"))
        f1.addRow(self.mode_chips)
        lay_look.addWidget(g1)
        g1 = Card(tr("رنگ‌ها و اندازه", "Colours and size"))
        f1 = QFormLayout(g1)
        self.uitheme = QComboBox()
        for key, fa_t, en_t in (("widget", "مثل ویجت (پیش‌فرض)", "Same as the widget (default)"), ("light", "روشن", "Light"),
                                ("dark", "تیره", "Dark"), ("system", "مطابق سیستم", "Follow system")):
            self.uitheme.addItem(tr(fa_t, en_t), key)
        self.uitheme.setCurrentIndex(max(0, self.uitheme.findData(getattr(s, "ui_theme", "widget"))))
        self.uitheme.currentIndexChanged.connect(lambda: self._set("ui_theme", self.uitheme.currentData()))
        f1.addRow(tr("ظاهر پنجره‌های برنامه:", "Dialog appearance:"), self.uitheme)
        self.b_accent = button()
        _swatch(self.b_accent, themes.effective_accent(s))
        self.b_accent.clicked.connect(lambda: self._pick("accent", self.b_accent))
        f1.addRow(tr("رنگ تأکید (امروز و آغاز ماه):", "Accent color (today, month starts):"), self.b_accent)
        self.cb_accent_wall = Switch(tr("رنگ تأکید از کاغذدیواری گرفته شود (روی پنجره‌های برنامه هم اثر دارد)",
                                           "Take the accent color from the wallpaper (also used in the app's windows)"))
        self.cb_accent_wall.setChecked(themes.accent_follows(s))
        self.b_accent.setEnabled(not self.cb_accent_wall.isChecked())
        self.cb_accent_wall.toggled.connect(self._accent_follow)
        f1.addRow(self.cb_accent_wall)
        self.b_note = button()
        _swatch(self.b_note, s.note_color)
        self.b_note.clicked.connect(lambda: self._pick("note_color", self.b_note))
        f1.addRow(tr("رنگ پیش‌فرض یادداشت‌ها:", "Default note color:"), self.b_note)
        self.glass = QSlider(Qt.Orientation.Horizontal)
        self.glass.setRange(0, 100)
        self.glass.setValue(s.glass_strength)
        self.glass.valueChanged.connect(lambda v: self._set("glass_strength", v))
        self.glass_lbl = QLabel(tr("پررنگی شیشه:", "Glass tint:"))
        f1.addRow(self.glass_lbl, self.glass)
        self._glass_row()
        self.bgop = QSlider(Qt.Orientation.Horizontal)
        self.bgop.setRange(0, 100)
        self.bgop.setValue(s.bg_opacity)
        self.bgop.valueChanged.connect(lambda v: self._light("bg_opacity", v))
        f1.addRow(tr("شفافیت پس‌زمینه (نوشته‌ها واضح می‌مانند):", "Background opacity (text stays sharp):"), self.bgop)
        self.wop = QSlider(Qt.Orientation.Horizontal)
        self.wop.setRange(30, 100)
        self.wop.setValue(s.widget_opacity)
        self.wop.valueChanged.connect(lambda v: self._light("widget_opacity", v))
        f1.addRow(tr("شفافیت کل ویجت:", "Whole widget opacity:"), self.wop)
        self.scale = QSlider(Qt.Orientation.Horizontal)
        self.scale.setRange(40, 160)
        self.scale.setValue(s.scale)
        self.scale.sliderReleased.connect(lambda: self._set("scale", self.scale.value()))
        f1.addRow(tr("اندازه‌ی ویجت:", "Widget size:"), self.scale)
        self.corner = QSlider(Qt.Orientation.Horizontal)
        self.corner.setRange(0, 30)
        self.corner.setValue(s.corner_radius)
        self.corner.valueChanged.connect(lambda v: (self._light("corner_radius", v), self.ctrl.widget.update()))
        f1.addRow(tr("گردی گوشه‌ها (صفر = تیز):", "Corner roundness (0 = square):"), self.corner)
        lay_look.addWidget(g1)
        gP = Card(tr("جای ویجت", "Widget position"))
        f1 = QFormLayout(gP)
        lay_place.addWidget(gP)
        self._cbs = {}
        for attr, fa_t, en_t in (("autohide", "پنهان شدن خودکار در لبه‌ی صفحه (با رساندن موس به لبه نمایان می‌شود)",
                                  "Auto-hide at the screen edge (move the mouse to that edge to show it)"),
                                 ("full_height", "کشیدن ویجت از بالای صفحه تا نوار وظیفه", "Full height (top of screen to taskbar)")):
            cb0 = Switch(tr(fa_t, en_t))
            cb0.setChecked(getattr(s, attr))
            cb0.toggled.connect(lambda v, a=attr: self._flag(a, v))
            self._cbs[attr] = cb0
            f1.addRow(cb0)
        self.cb_tile = Switch(tr("حالت کاشی (یک کاشی کوچک که با رفتن موس روی آن به تقویم کامل باز می‌شود)",
                                    "Tile mode (a small tile that opens into the full calendar)"))
        self.cb_tile.setChecked(s.tile_mode)
        self.cb_tile.toggled.connect(lambda v: self._flag("tile_mode", v))
        f1.addRow(self.cb_tile)
        self.tile_size = QComboBox()
        self.tile_size.addItem(tr("آیکن‌های بزرگ (۹۶ پیکسل)", "Large icons (96 px)"), "large")
        self.tile_size.addItem(tr("آیکن‌های بسیار بزرگ (۲۵۶ پیکسل)", "Extra large icons (256 px)"), "xlarge")
        self.tile_size.setCurrentIndex(max(0, self.tile_size.findData(s.tile_size)))
        self.tile_size.setEnabled(s.tile_mode)
        self.tile_size.currentIndexChanged.connect(lambda: self._set("tile_size", self.tile_size.currentData()))
        f1.addRow(tr("اندازه‌ی کاشی:", "Tile size:"), self.tile_size)
        cbl = Switch(tr("نمایش خط باریک در لبه‌ی صفحه وقتی ویجت پنهان است", "Show a thin line at the screen edge while hidden"))
        cbl.setChecked(s.edge_line)
        cbl.toggled.connect(lambda v: self._set("edge_line", v))
        f1.addRow(cbl)
        self.hdelay = QSlider(Qt.Orientation.Horizontal)
        self.hdelay.setRange(0, 50)
        self.hdelay.setValue(int(round(s.hide_delay * 10)))
        self.hdelay_lbl = QLabel(f"{s.hide_delay:.1f} s")
        self.hdelay.valueChanged.connect(lambda v: (self.hdelay_lbl.setText(f"{v / 10:.1f} s"), self._set("hide_delay", v / 10.0)))
        hr = QHBoxLayout()
        hr.addWidget(self.hdelay, 1)
        hr.addWidget(self.hdelay_lbl)
        f1.addRow(tr("پنهان شدن بعد از رفتن موس:", "Hide after the mouse leaves:"), hr)
        self.pos_cb = QComboBox()
        for k, fa_t, en_t in (("top", "بالا", "Top"), ("center", "وسط", "Center"), ("bottom", "پایین", "Bottom"),
                              ("custom", "دلخواه (هرجا کشیدید)", "Custom (where I drag it)")):
            self.pos_cb.addItem(tr(fa_t, en_t), k)
        self.pos_cb.setCurrentIndex(self.pos_cb.findData(s.position))
        self.side_cb = QComboBox()
        self.side_cb.addItem(tr("راست", "Right"), "right")
        self.side_cb.addItem(tr("چپ", "Left"), "left")
        self.side_cb.setCurrentIndex(self.side_cb.findData(s.pos_side))
        self.pos_reset = button(tr("بازگشت به جای خودکار", "Reset position"))

        def _pos_changed():
            k = self.pos_cb.currentData()
            if k != "custom":
                self.ss.data.last_preset = k
            self._set("position", k)

        def _pos_reset():
            self.pos_cb.blockSignals(True)
            self.pos_cb.setCurrentIndex(self.pos_cb.findData(self.ss.data.last_preset))
            self.pos_cb.blockSignals(False)
            self._set("position", self.ss.data.last_preset)

        self.pos_cb.currentIndexChanged.connect(_pos_changed)
        self.side_cb.currentIndexChanged.connect(lambda: self._set("pos_side", self.side_cb.currentData()))
        self.pos_reset.clicked.connect(_pos_reset)
        pr = QHBoxLayout()
        pr.addWidget(self.pos_cb, 1)
        pr.addWidget(self.side_cb)
        f1.addRow(tr("جای ویجت روی صفحه:", "Widget position:"), pr)
        f1.addRow(self.pos_reset)
        gD = Card(tr("نمایش", "Display"))
        fD = QFormLayout(gD)
        f1 = fD
        for c in calview.CALS:
            cb = Switch(tr(f"نمایش تاریخ {calview.cal_name(c)} (کوچک)", f"Show {calview.cal_name(c)} dates (small)"))
            cb.setChecked(getattr(s, "show_cal_" + c))
            cb.toggled.connect(lambda v, a="show_cal_" + c: self._set(a, v))
            f1.addRow(cb)
        gPr = Card(tr("اوقات شرعی", "Prayer times"))
        f1 = QFormLayout(gPr)
        lay_pray.addWidget(gPr)
        self.c_pray = Switch(tr("نمایش اوقات شرعی زیر کارت امروز", "Show prayer times under today's card"))
        self.c_pray.setChecked(s.show_prayer)
        self.c_pray.toggled.connect(lambda v: self._set("show_prayer", v))
        f1.addRow(self.c_pray)
        shown_box = QWidget()
        grid = QGridLayout(shown_box)
        grid.setContentsMargins(0, 0, 0, 0)
        self.cb_shown = {}
        for i, k in enumerate(prayer.KEYS):              # 1.5: each time can be shown or hidden
            cb = QCheckBox(prayer.name(k))
            cb.setChecked(k in (s.prayer_shown or []))
            cb.toggled.connect(lambda _v: self._set("prayer_shown", [k for k in prayer.KEYS if self.cb_shown[k].isChecked()]))
            self.cb_shown[k] = cb
            grid.addWidget(cb, i // 2, i % 2)
        f1.addRow(tr("اوقات نمایش داده شده:", "Times shown:"), shown_box)
        self.city = QComboBox()
        places = QStandardItemModel(self.city)           # (100 single addItem calls take far longer than one model)
        for i in list(range(len(prayer.CITIES))) + [-1]:
            it = QStandardItem(prayer.city_name(i) if i >= 0
                               else tr("مکان دلخواه (مختصات)…", "Other place (enter coordinates)…"))
            it.setData(i, Qt.ItemDataRole.UserRole)
            places.appendRow(it)
        self.city.setModel(places)
        self.city.setEditable(True)                      # type to search the list
        self.city.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.city.completer().setFilterMode(Qt.MatchFlag.MatchContains)
        self.city.completer().setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.city.setCurrentIndex(self.city.count() - 1 if s.prayer_city < 0
                                  else max(0, min(s.prayer_city, len(prayer.CITIES) - 1)))
        self.city.activated.connect(self._city_changed)
        f1.addRow(tr("شهر برای اوقات شرعی:", "City for prayer times:"), self.city)
        self.pname = QLineEdit(s.prayer_custom_name)
        self.pname.setPlaceholderText(tr("نام مکان", "Place name"))
        self.plat = QDoubleSpinBox(); self.plat.setRange(-66, 66); self.plat.setDecimals(4); self.plat.setValue(s.prayer_lat)
        self.plng = QDoubleSpinBox(); self.plng.setRange(-180, 180); self.plng.setDecimals(4); self.plng.setValue(s.prayer_lng)
        self.ptz = QDoubleSpinBox(); self.ptz.setRange(-12, 14); self.ptz.setDecimals(2); self.ptz.setSingleStep(0.25)
        self.ptz.setValue(s.prayer_tz)
        for wdg in (self.plat, self.plng, self.ptz):
            wdg.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.pname.editingFinished.connect(self._custom_changed)
        for wdg in (self.plat, self.plng, self.ptz):
            wdg.editingFinished.connect(self._custom_changed)
        self.custom_box = QWidget()
        cl = QFormLayout(self.custom_box)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.addRow(tr("نام:", "Name:"), self.pname)
        cl.addRow(tr("عرض جغرافیایی (شمالی +):", "Latitude (north +):"), self.plat)
        cl.addRow(tr("طول جغرافیایی (شرقی +):", "Longitude (east +):"), self.plng)
        cl.addRow(tr("اختلاف با UTC (ساعت):", "UTC offset (hours):"), self.ptz)
        self.custom_box.setVisible(s.prayer_city < 0)
        f1.addRow(self.custom_box)
        self.pmethod = QComboBox()
        for key in prayer.METHODS:
            self.pmethod.addItem(prayer.method_name(key), key)
        self.pmethod.setCurrentIndex(max(0, self.pmethod.findData(s.prayer_method)))
        self.pmethod.currentIndexChanged.connect(lambda: self._set("prayer_method", self.pmethod.currentData()))
        f1.addRow(tr("روش محاسبه‌ی اوقات:", "Calculation method:"), self.pmethod)
        f1 = fD
        self.dhl = QComboBox()
        for key, fa_t, en_t in HIGHLIGHTS:
            self.dhl.addItem(tr(fa_t, en_t), key)
        self.dhl.setCurrentIndex(max(0, self.dhl.findData(s.default_highlight)))
        self.dhl.currentIndexChanged.connect(lambda: self._set("default_highlight", self.dhl.currentData()))
        f1.addRow(tr("نمایش پیش‌فرض یادداشت‌های جدید:", "Default marking for new notes:"), self.dhl)
        for attr, label_fa, label_en in (("show_today_card", "نمایش کارت تاریخ امروز", "Show today's date card"),
                                         ("show_occasions", "نمایش مناسبت‌های روز", "Show the day's occasions"),
                                         ("show_indian", "نمایش جشن‌ها و تعطیلات هند (دیوالی، هولی …)",
                                          "Show Indian festivals and holidays (Diwali, Holi …)"),
                                         ("mark_today", "مشخص کردن امروز در تقویم", "Mark today in the calendar"),
                                         ("highlight_notes", "برجسته کردن روزهای دارای یادداشت",
                                          "Highlight days that have notes")):
            c = Switch(tr(label_fa, label_en))
            c.setChecked(getattr(s, attr))
            c.toggled.connect(lambda v, a=attr: self._set(a, v))
            f1.addRow(c)

        # --- behaviour
        g3 = Card(tr("رفتار", "Behavior"))
        f3 = QFormLayout(g3)
        for attr, label_fa, label_en in (("always_on_bottom", "همیشه روی دسکتاپ (پشت پنجره‌ها)", "Always on the desktop (behind windows)"),
                                         ("locked", "قفل کردن جای ویجت", "Lock the widget position"),
                                         ("reminders", "نمایش یادآوری‌ها", "Show reminders")):
            c = Switch(tr(label_fa, label_en))
            c.setChecked(getattr(s, attr))
            c.toggled.connect(lambda v, a=attr: self._set(a, v))
            f3.addRow(c)
        self.c_auto = Switch(tr("اجرا همراه با ویندوز", "Start with Windows"))
        self.c_auto.setChecked(s.autostart)
        self.c_auto.toggled.connect(self._autostart)
        f3.addRow(self.c_auto)
        self.spin = QSpinBox()
        self.spin.setRange(-2, 2)
        self.spin.setSuffix(tr(" روز", " day(s)"))
        self.spin.setValue(s.hijri_adjust)
        self.spin.valueChanged.connect(lambda v: self._set("hijri_adjust", v))
        g0f = g0.layout()
        g0f.addRow(tr("تنظیم تاریخ قمری:", "Islamic date adjustment:"), self.spin)
        from .hijri_notice import table_end
        self.hijri_upto = QLabel(tr("تاریخ‌های رسمی قمری تا ", "Official Islamic dates up to ")
                                 + long_date(table_end(), 0, s.primary_cal)[0])
        self.hijri_upto.setProperty("hint", True)
        g0f.addRow("", self.hijri_upto)
        lay_cal.addWidget(gD)
        hk = QHBoxLayout()
        self.hotkey = QKeySequenceEdit(QKeySequence(s.hotkey))
        self.hotkey.editingFinished.connect(self._hotkey)
        clr = button(tr("حذف", "Clear"))
        clr.clicked.connect(lambda: (self.hotkey.clear(), self._hotkey()))
        hk.addWidget(self.hotkey, 1)
        hk.addWidget(clr)
        f3.addRow(tr("کلید میان‌بر نمایش/پنهان:", "Show/hide shortcut:"), hk)
        self.hk_msg = QLabel()
        self.hk_msg.setWordWrap(True)
        f3.addRow(self.hk_msg)
        lay_place.addWidget(g3)

        # --- notes & sync
        g4 = Card(tr("یادداشت‌ها و همگام‌سازی", "Notes and sync"))
        v4 = QVBoxLayout(g4)
        self.lbl_folder = QLabel()
        self.lbl_folder.setWordWrap(True)
        v4.addWidget(self.lbl_folder)
        r4 = QHBoxLayout()
        for label, fn in ((tr("انتخاب پوشه‌ی داده…", "Choose data folder…"), self._choose_folder),
                          (tr("پوشه‌ی پیش‌فرض", "Default folder"), self._default_folder),
                          (tr("پشتیبان‌گیری اکنون", "Back up now"), self._backup_now)):
            b = button(label)
            b.clicked.connect(fn)
            r4.addWidget(b)
        v4.addLayout(r4)
        hint = QLabel(tr("برای همگام‌سازی بین دو رایانه، پوشه‌ای را انتخاب کنید که با یک سرویس همگام‌سازی (مثلاً Syncthing) "
                         "به‌روز می‌شود. یادداشت‌ها بر اساس شناسه ادغام می‌شوند و ۱۰ پشتیبان روزانه نگه داشته می‌شود.",
                         "To sync two computers, pick a folder kept in sync by a sync service (e.g. Syncthing). "
                         "Notes are merged by ID and the last 10 daily backups are kept."))
        hint.setWordWrap(True)
        hint.setProperty("hint", True)
        v4.addWidget(hint)
        r5 = QHBoxLayout()
        for label, fn in ((tr("مدیریت یادداشت‌ها…", "Manage notes…"), ctrl.open_notes_manager),
                          (tr("خروجی گرفتن…", "Export…"), self._export), (tr("وارد کردن…", "Import…"), self._import)):
            b = button(label)
            b.clicked.connect(fn)
            r5.addWidget(b)
        v4.addLayout(r5)
        lay_notes.addWidget(g4)

        # --- phone sync over Wi-Fi
        self._build_phone_sync(lay_sync)
        for pl in (lay_cal, lay_look, lay_place, lay_pray, lay_notes, lay_sync):
            pl.addStretch(1)
        self._folder_label()
        for f in self.findChildren(QFormLayout):           # long labels go above their field in a narrow window
            f.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
            f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
            f.setVerticalSpacing(9)
        self.show_page("")

    def _scroll(self):
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.Shape.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return sc

    def show_page(self, key):
        """Show the settings list ("") or one sub-page. A wide window shows both next to each other."""
        self.current_page = key if key in self._pages else ""
        shown = self.current_page or ("look" if self._wide else "")
        if shown:
            self.stack.setCurrentWidget(self._pages[shown])
        else:
            self.stack.setCurrentWidget(self._page_list)
        self.head.set_text(self._page_titles[shown] if shown and not self._wide else tr("تنظیمات", "Settings"))
        self.b_back.setVisible(bool(self.current_page) and not self._wide)
        for k, b in self._page_buttons.items():
            b.current = self._wide and k == shown
            b.update()
        self._subs()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if not hasattr(self, "columns") or not self._pages:
            return
        wide = self.width() >= 960
        if wide != self._wide:
            self._wide = wide
            if wide:
                self.stack.removeWidget(self._page_list)
                self.columns.insertWidget(0, self._page_list)
                self._page_list.setFixedWidth(330)
                self._page_list.show()
            else:
                self.columns.removeWidget(self._page_list)
                self._page_list.setMinimumWidth(0)
                self._page_list.setMaximumWidth(16777215)
                self.stack.insertWidget(0, self._page_list)
            self.show_page(self.current_page)

    def _subs(self):
        """The line under every row of the list: what is chosen there now."""
        s, b = self.ss.data, self._page_buttons
        dot = " • "
        b["calendar"].set_sub(tr("فارسی", "English") + dot + tr("تقویم اصلی: ", "main calendar: ") + calview.cal_name(s.primary_cal))
        th = THEMES[themes.migrate(s.theme)]
        mode = {"auto": tr("خودکار روشن و تیره", "automatic light and dark"), "light": tr("روشن", "light"),
                "dark": tr("تیره", "dark")}[s.theme_mode]
        b["look"].set_sub(tr(th.label, th.label_en) + dot + mode)
        city = prayer.location(s.prayer_city, (s.prayer_custom_name or tr("مکان دلخواه", "Custom place"), 0, 0, 0))[0]
        b["prayer"].set_sub(city + dot + prayer.method_name(s.prayer_method))
        pos = {"top": tr("بالا", "top"), "center": tr("وسط", "center"), "bottom": tr("پایین", "bottom"),
               "custom": tr("جای دلخواه", "own place")}[s.position]
        b["place"].set_sub(pos + dot + (tr("یادآوری‌ها روشن", "reminders on") if s.reminders
                                        else tr("یادآوری‌ها خاموش", "reminders off")))
        n = len([x for x in self.ctrl.store.notes if not x.dropped])
        b["notes"].set_sub(tr(f"{fa(n)} یادداشت", f"{n} notes"))
        if not s.sync_enabled and not s.sync_pcs:
            b["sync"].set_sub(tr("خاموش", "Off"))
        else:
            k = len(s.sync_phones) + len(s.sync_pcs)
            b["sync"].set_sub(tr(f"وای‌فای • {fa(k)} دستگاه", f"Wi-Fi • {k} device(s)"))

    def refresh_info(self):
        """The window was made a while ago: bring the parts that do not come from the settings up to date."""
        self._subs()
        self._folder_label()
        if hasattr(self, "sync"):
            self._sync_status()
        if hasattr(self, "pcs"):
            self._pc_status()

    def _glass_row(self):
        on = self.ss.data.theme == "wall_glass"          # only the glass theme has something to tint
        self.glass.setVisible(on)
        self.glass_lbl.setVisible(on)

    # --- phone sync
    def _build_phone_sync(self, lay):
        sync = getattr(self.ctrl, "phonesync", None)
        if sync is None:
            return
        self.sync = sync
        g = Card(tr("همگام‌سازی با گوشی (وای‌فای)", "Phone sync (Wi-Fi)"))
        v = QVBoxLayout(g)
        self.cb_sync = Switch(tr("همگام‌سازی یادداشت‌ها با برنامه‌ی گوشی از طریق وای‌فای",
                                    "Sync notes with the phone app over Wi-Fi"))
        self.cb_sync.setChecked(bool(self.ss.data.sync_enabled))
        self.cb_sync.toggled.connect(self._sync_toggled)
        v.addWidget(self.cb_sync)
        self.lbl_sync = QLabel()
        self.lbl_sync.setWordWrap(True)
        self.lbl_sync.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(self.lbl_sync)
        self.phone_list = QVBoxLayout()
        v.addLayout(self.phone_list)
        r = QHBoxLayout()
        self.b_pair = button(tr("جفت کردن گوشی…", "Pair a phone…"), "phone", primary=True)
        self.b_pair.clicked.connect(self._pair_phone)
        r.addWidget(self.b_pair)
        self.b_fw = button(tr("اجازه در فایروال ویندوز", "Allow through Windows Firewall"), "shield")
        self.b_fw.clicked.connect(self._firewall)
        r.addWidget(self.b_fw)
        r.addStretch(1)
        v.addLayout(r)
        hint = QLabel(tr("همه‌چیز فقط در شبکه‌ی وای‌فای خانه می‌ماند و رمزگذاری می‌شود؛ اینترنت لازم نیست. "
                         "گوشی و رایانه باید به یک وای‌فای وصل باشند.",
                         "Everything stays on your home Wi-Fi and is encrypted; no internet is needed. "
                         "The phone and the PC must be on the same Wi-Fi."))
        hint.setWordWrap(True)
        hint.setProperty("hint", True)
        v.addWidget(hint)
        lay.addWidget(g)
        sync.statusChanged.connect(self._sync_status)
        self.finished.connect(lambda *_: self._disconnect_sync())
        self._sync_status()
        self._build_pc_sync(lay)

    # --- 1.5: other PCs (this PC syncs with them like a phone does; any number of phones and PCs)
    def _build_pc_sync(self, lay):
        pcs = getattr(self.ctrl, "pcsync", None)
        if pcs is None:
            return
        self.pcs = pcs
        g = Card(tr("همگام‌سازی با رایانه‌های دیگر", "Sync with other PCs"))
        v = QVBoxLayout(g)
        hint = QLabel(tr("این رایانه می‌تواند با هر تعداد رایانه‌ی دیگرِ دارای مواقیت جفت شود. همه‌ی گوشی‌ها و رایانه‌ها "
                         "یادداشت‌های یکسان خواهند داشت.",
                         "This PC can pair with any number of other PCs that run Mawaqit. All phones and PCs end up "
                         "with the same notes."))
        hint.setWordWrap(True)
        hint.setProperty("hint", True)
        v.addWidget(hint)
        self.pc_list = QVBoxLayout()
        v.addLayout(self.pc_list)
        r = QHBoxLayout()
        b = button(tr("جفت کردن با رایانه‌ی دیگر…", "Pair with another PC…"), "laptop")
        b.clicked.connect(self._pair_pc)
        r.addWidget(b)
        self.b_pc_now = button(tr("همگام‌سازی همین حالا", "Sync now"), "sync")
        self.b_pc_now.clicked.connect(pcs.sync_async)
        r.addWidget(self.b_pc_now)
        r.addStretch(1)
        v.addLayout(r)
        lay.addWidget(g)
        pcs.statusChanged.connect(self._pc_status)
        self.finished.connect(lambda *_: self._disconnect_pcs())
        self._pc_status()

    def _disconnect_pcs(self):
        try:
            self.pcs.statusChanged.disconnect(self._pc_status)
        except (RuntimeError, TypeError):
            pass

    def _pc_status(self):
        pcs = self.pcs
        self.b_pc_now.setEnabled(bool(pcs.peers) and not pcs.busy)
        self.b_pc_now.setText(tr("در حال همگام‌سازی…", "Syncing…") if pcs.busy else tr("همگام‌سازی همین حالا", "Sync now"))
        while self.pc_list.count():
            item = self.pc_list.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        problems = {"not_found": tr("پیدا نشد", "not found"), "unknown_phone": tr("دوباره جفت کنید", "pair again"),
                    "bad_key": tr("دوباره جفت کنید", "pair again"), "clock": tr("ساعت دو رایانه فرق دارد", "clocks differ"),
                    "network": tr("پاسخ نداد", "did not answer")}
        for peer in pcs.peers:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            txt = f"💻 {peer.get('name', '')} — " + _ago(int(peer.get("last_ok") or 0))
            if peer.get("problem"):
                txt += "  ·  " + problems.get(peer["problem"], str(peer["problem"]))
            h.addWidget(QLabel(txt), 1)
            b = button(tr("حذف", "Remove"))
            b.clicked.connect(lambda _=False, pid=peer.get("pc_id", ""), name=peer.get("name", ""): self._remove_pc(pid, name))
            h.addWidget(b)
            self.pc_list.addWidget(row)

    def _remove_pc(self, pid, name):
        if QMessageBox.question(self, tr("حذف رایانه", "Remove PC"),
                                tr(f"این رایانه دیگر با «{name}» همگام نمی‌شود تا دوباره جفت شود. ادامه می‌دهید؟",
                                   f"This PC will stop syncing with “{name}” until it is paired again. Continue?")) \
                == QMessageBox.StandardButton.Yes:
            self.pcs.remove(pid)

    def _pair_pc(self):
        self._open_pairing(PcPairDialog(self.pcs), self._pc_status)

    def _open_pairing(self, dlg, after):
        """The pairing windows are windows of their own, so they can be minimized; closing Settings closes them."""
        old = getattr(self, "_pair_dlg", None)
        if old is not None:
            old.close()
        self._pair_dlg = dlg

        def closed(*_):
            if self._pair_dlg is dlg:
                self._pair_dlg = None
            if self.isVisible():
                after()
        dlg.finished.connect(closed)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def done(self, r):
        dlg = getattr(self, "_pair_dlg", None)
        if dlg is not None:
            dlg.close()
        super().done(r)

    def _disconnect_sync(self):
        try:
            self.sync.statusChanged.disconnect(self._sync_status)
        except (RuntimeError, TypeError):
            pass

    def _sync_toggled(self, v):
        self.ss.data.sync_enabled = bool(v)
        self.ss.save()
        self.sync.apply()
        self._sync_status()

    def _sync_status(self):
        from .phonesync import PORT, local_ipv4
        sync = self.sync
        on = bool(self.ss.data.sync_enabled)
        self.b_pair.setEnabled(on and sync.running)
        self.b_fw.setEnabled(on)
        if not on:
            text = tr("خاموش", "Off")
        elif sync.error:
            text = tr(f"شروع نشد ({sync.error}). شاید برنامه‌ی دیگری از درگاه {fa(PORT)} استفاده می‌کند.",
                      f"Could not start ({sync.error}). Another program may be using port {PORT}.")
        else:
            addrs = [a for a, _ in local_ipv4()]
            if addrs:
                text = tr("آماده. نشانی این رایانه: ", "Ready. This PC's address: ") + "  ".join(addrs)
            else:
                text = tr("آماده، اما این رایانه به شبکه وصل نیست.", "Ready, but this PC is not connected to a network.")
        self.lbl_sync.setText(text)
        while self.phone_list.count():
            item = self.phone_list.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        for pid, name, last in sync.phones():
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            lab = QLabel(f"📱 {name} — " + _ago(last))
            h.addWidget(lab, 1)
            b = button(tr("حذف", "Remove"))
            b.clicked.connect(lambda _=False, pid=pid, name=name: self._remove_phone(pid, name))
            h.addWidget(b)
            self.phone_list.addWidget(row)

    def _remove_phone(self, pid, name):
        if QMessageBox.question(self, tr("حذف گوشی", "Remove phone"),
                                tr(f"«{name}» دیگر همگام نمی‌شود تا دوباره جفت شود. ادامه می‌دهید؟",
                                   f"“{name}” will stop syncing until it is paired again. Continue?")) \
                == QMessageBox.StandardButton.Yes:
            self.sync.remove_phone(pid)

    def _pair_phone(self):
        self._open_pairing(PairDialog(self.sync), self._sync_status)

    def _firewall(self):
        import sys
        from . import winapi
        from .phonesync import PORT
        prog = sys.executable if getattr(sys, "frozen", False) else ""
        if not winapi.allow_through_firewall(PORT, prog):
            QMessageBox.information(self, tr("فایروال", "Firewall"),
                                    tr("قانون فایروال اضافه نشد (اجازه داده نشد یا ویندوز نیست).",
                                       "The firewall rule was not added (permission was refused, or this is not Windows)."))

    # --- plumbing
    def _city_changed(self, idx):
        v = self.city.itemData(idx)
        self.custom_box.setVisible(v == -1)
        self._set("prayer_city", int(v) if v is not None else 0)

    def _custom_changed(self):
        d = self.ss.data
        d.prayer_custom_name = self.pname.text().strip()
        d.prayer_lat, d.prayer_lng, d.prayer_tz = self.plat.value(), self.plng.value(), self.ptz.value()
        self.ss.save()
        self._emit()

    def _set(self, name, value):
        setattr(self.ss.data, name, value)
        self.ss.save()
        self._emit()

    def _emit(self):
        """Tell the widget a setting changed. Re-drawing can take a moment, so a spinner shows the click registered."""
        self.spinner.busy(self.changed.emit)
        self._subs()

    def _accent_follow(self, v):
        self.b_accent.setEnabled(not v)
        self._set("accent_follow", bool(v))

    def sync_theme(self):
        """The theme was changed in the right-click menu: show it here too."""
        self.theme.blockSignals(True)
        self.theme.setCurrentIndex(max(0, self.theme.findData(self.ss.data.theme)))
        self.theme.blockSignals(False)
        self.theme_picker.sync()
        self._after_theme()
        self.sync_mode()

    def sync_mode(self):
        """The moon / sun button on the widget changed the light / dark setting: show it here too."""
        if hasattr(self, "wallmode"):
            self.wallmode.blockSignals(True)
            self.wallmode.setCurrentIndex(max(0, self.wallmode.findData(getattr(self.ss.data, "theme_mode", "auto"))))
            self.wallmode.blockSignals(False)
            self.mode_chips.sync()
            self._subs()

    def _theme_picked(self):
        if not getattr(self.ss.data, "accent_follow", None):
            self.ss.data.accent = ""                   # every theme brings its own accent colour
        self._set("theme", self.theme.currentData())
        self._after_theme()

    def _after_theme(self):
        self._glass_row()
        _swatch(self.b_accent, themes.effective_accent(self.ss.data))
        if getattr(self.ss.data, "accent_follow", None) is None and hasattr(self, "cb_accent_wall"):
            # the switch was never touched: it follows the theme (on for the wallpaper themes)
            on = themes.accent_follows(self.ss.data)
            self.cb_accent_wall.blockSignals(True)
            self.cb_accent_wall.setChecked(on)
            self.cb_accent_wall.blockSignals(False)
            self.b_accent.setEnabled(not on)

    def _flag(self, name, value):
        """Auto-hide and tile mode exclude each other: turning one on switches the other off."""
        other = {"tile_mode": "autohide", "autohide": "tile_mode"}.get(name)
        if value and other and getattr(self.ss.data, other):
            setattr(self.ss.data, other, False)
            box = self.cb_tile if other == "tile_mode" else self._cbs["autohide"]
            box.blockSignals(True)
            box.setChecked(False)
            box.blockSignals(False)
            if other == "tile_mode":
                self.tile_size.setEnabled(False)
        if name == "tile_mode":
            self.tile_size.setEnabled(bool(value))
        self._set(name, value)

    def _light(self, name, value):
        """Settings that only need a repaint (opacity sliders)."""
        setattr(self.ss.data, name, value)
        self.ss.save()
        self.ctrl.widget.apply_opacity()

    def _pick(self, name, btn):
        cur = getattr(self.ss.data, name) or (themes.effective_accent(self.ss.data) if name == "accent" else "#2BA89C")
        c = QColorDialog.getColor(QColor(cur), self, tr("انتخاب رنگ", "Choose color"))
        if c.isValid():
            _swatch(btn, c.name())
            self._set(name, c.name())

    def _autostart(self, v):
        self._set("autostart", v)
        self.ctrl.apply_autostart(v)

    def _hotkey(self):
        seq = self.hotkey.keySequence().toString(QKeySequence.SequenceFormat.PortableText)
        ok, msg = self.ctrl.set_hotkey(seq)
        self.hk_msg.setText(msg)
        self.hk_msg.setStyleSheet("color: #2e8b57;" if ok else "color: #c0392b;")

    def _folder_label(self):
        self.lbl_folder.setText(tr("پوشه‌ی داده: ", "Data folder: ") + str(self.ctrl.store.path.parent))

    def _choose_folder(self):
        path = QFileDialog.getExistingDirectory(self, tr("پوشه‌ی داده", "Data folder"), str(self.ctrl.store.path.parent))
        if path:
            self.ctrl.set_data_folder(path)
            self._folder_label()

    def _default_folder(self):
        self.ctrl.set_data_folder("")
        self._folder_label()

    def _backup_now(self):
        made = self.ctrl.store.backup()
        QMessageBox.information(self, tr("پشتیبان", "Backup"),
                                tr("پشتیبان ساخته شد.", "Backup created.") if made
                                else tr("امروز قبلاً پشتیبان گرفته شده است.", "A backup for today already exists."))

    def _export(self):
        path, _ = QFileDialog.getSaveFileName(self, tr("خروجی یادداشت‌ها", "Export notes"), "notes-backup.json", "JSON (*.json)")
        if path:
            self.ctrl.store.export_to(path)

    def _import(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("وارد کردن یادداشت‌ها", "Import notes"), "", "JSON (*.json)")
        if not path:
            return
        try:
            n = self.ctrl.store.import_from(path)
        except Exception as ex:  # noqa: BLE001
            QMessageBox.warning(self, tr("خطا", "Error"), tr(f"فایل خوانده نشد:\n{ex}", f"Could not read the file:\n{ex}"))
            return
        QMessageBox.information(self, tr("وارد کردن", "Import"),
                                tr(f"{fa(n)} یادداشت اضافه شد.", f"{n} note(s) added."))
        self._emit()


def _ago(ms: int) -> str:
    """'never synced' / 'synced 5 min ago' / 'synced 7 Dec 14:05'."""
    if not ms:
        return tr("هنوز همگام نشده", "not synced yet")
    import time as _t
    from datetime import datetime as _dt
    sec = max(0, int(_t.time() - ms / 1000))
    if sec < 60:
        return tr("همین الان همگام شد", "synced just now")
    if sec < 3600:
        m = sec // 60
        return tr(f"{fa(m)} دقیقه پیش همگام شد", f"synced {m} min ago")
    if sec < 86400:
        h = sec // 3600
        return tr(f"{fa(h)} ساعت پیش همگام شد", f"synced {h} h ago")
    t = _dt.fromtimestamp(ms / 1000)
    return tr("آخرین همگام‌سازی ", "last synced ") + fa(t.strftime("%Y-%m-%d %H:%M"))


class QrView(QWidget):
    """The pairing QR code. Always dark on white with a quiet edge, whatever the theme, so every camera reads it."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []
        self.on = True
        self.setMinimumSize(220, 220)

    def set_text(self, text: str):
        import segno
        self.rows = [bytes(r) for r in segno.make(text, error="m", micro=False).matrix] if text else []
        self.on = True
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        n = len(self.rows)
        if not n:
            p.end()
            return
        dpr = self.devicePixelRatioF()
        side = min(self.width(), self.height())
        k = max(1, int(side * dpr / (n + 8))) / dpr           # whole screen pixels per module: sharp edges
        total = k * (n + 8)
        x0 = int((self.width() - total) / 2 * dpr) / dpr
        y0 = int((self.height() - total) / 2 * dpr) / dpr
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QColor(look.pal()["cardline"]))
        p.setBrush(QColor("#FFFFFF"))
        p.drawRoundedRect(QRectF(x0, y0, total, total), 10, 10)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        col = QColor("#101418") if self.on else QColor("#D8D8D8")
        for r, line in enumerate(self.rows):
            for c, v in enumerate(line):
                if v:
                    p.fillRect(QRectF(x0 + (c + 4) * k, y0 + (r + 4) * k, k, k), col)
        p.end()


class PairDialog(QDialog):
    """Shows a QR code for the phone's camera and, for typing, a 4-digit code and the PC's address.
    Closes by itself when the phone is paired."""

    def __init__(self, sync, parent=None):
        super().__init__(parent)
        from PySide6.QtCore import QTimer
        self.sync = sync
        look.window(self, tr("جفت کردن گوشی", "Pair a phone"), 520, 720)
        v = look.page(self, Header(tr("جفت کردن گوشی", "Pair a phone")))
        g1 = Card(tr("اسکن با گوشی (آسان‌ترین راه)", "Scan with the phone (easiest)"))
        v1 = QVBoxLayout(g1)
        intro = QLabel(tr("در برنامه‌ی مواقیت گوشی: تنظیمات ← همگام‌سازی ← «اسکن کد QR» را بزنید و دوربین را روی این کد بگیرید. "
                          "گوشی و رایانه باید به یک وای‌فای وصل باشند.",
                          "In Mawaqit on the phone: Settings > Sync > “Scan QR code”, then point the camera at this code. "
                          "The phone and the PC must be on the same Wi-Fi."))
        intro.setWordWrap(True)
        v1.addWidget(intro)
        self.qr = QrView()
        v1.addWidget(self.qr, 1)
        v.addWidget(g1, 1)
        g2 = Card(tr("یا دستی وارد کنید", "Or type it"))
        v2 = QVBoxLayout(g2)
        self.code = QLabel()
        f = self.code.font()
        f.setPixelSize(38)
        f.setBold(True)
        self.code.setFont(f)
        self.code.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.code.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        v2.addWidget(self.code)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v2.addWidget(self.info)
        v.addWidget(g2)
        row = QHBoxLayout()
        self.left = QLabel()
        self.left.setProperty("hint", True)
        self.left.setWordWrap(True)
        row.addWidget(self.left, 1)
        self.b_new = button(tr("کد تازه", "New code"), "sync")
        self.b_new.clicked.connect(self._new_code)
        row.addWidget(self.b_new)
        b = button(tr("بستن", "Close"))
        b.clicked.connect(self.reject)
        row.addWidget(b)
        v.addLayout(row)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        sync.paired.connect(self._paired)
        self._new_code()

    def _new_code(self):
        from .phonesync import local_ipv4, pair_uri
        code = self.sync.open_pairing()
        addrs = [a for a, _ in local_ipv4()]
        self.code.setText(fa(" ".join(code)))
        self.code.setEnabled(True)
        self.qr.set_text(pair_uri(addrs, self.sync.port, code, self.sync.pc_id, self.sync.name) if addrs else "")
        self.info.setText(tr("نام رایانه: ", "PC name: ") + self.sync.name + "\n" +
                          (tr("نشانی: ", "Address: ") + "  ".join(addrs) if addrs else
                           tr("این رایانه به شبکه وصل نیست.", "This PC is not connected to a network.")))
        self._timer.start(1000)
        self._tick()

    def _tick(self):
        s = self.sync.pairing_seconds_left()
        if s <= 0:
            self._timer.stop()
            self.left.setText(tr("زمان کد تمام شد. «کد تازه» را بزنید.", "The code has expired. Press “New code”."))
            self.code.setEnabled(False)
            self.qr.on = False
            self.qr.update()
            return
        self.left.setText(tr(f"کد تا {fa(s // 60)}:{fa(f'{s % 60:02d}')} دیگر معتبر است.",
                             f"The code works for {s // 60}:{s % 60:02d} more."))

    def _paired(self, name):
        self._timer.stop()
        QMessageBox.information(self, tr("جفت شد", "Paired"),
                                tr(f"«{name}» جفت شد و از این پس همگام می‌شود.", f"“{name}” is paired and will now sync."))
        self.accept()

    def done(self, r):
        try:
            self.sync.paired.disconnect(self._paired)
        except (RuntimeError, TypeError):
            pass
        self._timer.stop()
        self.sync.close_pairing()
        super().done(r)


class PcPairDialog(QDialog):
    """1.5: pair this PC with another Mawaqit PC. On the other PC: Settings > Sync > "Pair a phone…" shows a code."""

    def __init__(self, pcs, parent=None):
        super().__init__(parent)
        import threading
        from PySide6.QtCore import QTimer
        self.pcs = pcs
        look.window(self, tr("جفت کردن با رایانه‌ی دیگر", "Pair with another PC"), 520, 520)
        v = look.page(self, Header(tr("جفت کردن با رایانه‌ی دیگر", "Pair with another PC")))
        intro = QLabel(tr("در رایانه‌ی دیگر: تنظیمات ← همگام‌سازی ← «جفت کردن گوشی…» را بزنید. سپس آن رایانه را این‌جا "
                          "انتخاب کنید و کدی را که نشان می‌دهد وارد کنید.",
                          "On the other PC: Settings > Sync > “Pair a phone…”. Then choose that PC here and type the "
                          "code it shows."))
        intro.setWordWrap(True)
        v.addWidget(intro)
        self.list = QListWidget()
        v.addWidget(self.list, 1)
        self.status = QLabel(tr("در حال جستجو…", "Searching…"))
        self.status.setProperty("hint", True)
        v.addWidget(self.status)
        f = QFormLayout()
        self.addr = QLineEdit()
        self.addr.setPlaceholderText(tr("یا نشانی آن را بنویسید، مثلاً 192.168.1.20", "or type its address, e.g. 192.168.1.20"))
        self.addr.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        f.addRow(tr("نشانی:", "Address:"), self.addr)
        self.code = QLineEdit()
        self.code.setMaxLength(8)
        self.code.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        f.addRow(tr("کد:", "Code:"), self.code)
        v.addLayout(f)
        row = QHBoxLayout()
        row.addStretch(1)
        self.b_ok = button(tr("جفت کردن", "Pair"), "check", primary=True)
        self.b_ok.setDefault(True)
        self.b_ok.clicked.connect(self._pair)
        row.addWidget(self.b_ok)
        b = button(tr("بستن", "Close"))
        b.clicked.connect(self.reject)
        row.addWidget(b)
        v.addLayout(row)
        self._result = None
        self._found = None
        self._poll = QTimer(self)
        self._poll.timeout.connect(self._check)
        self._poll.start(200)
        from .pcsync import discover

        def search():
            self._found = discover(6.0, pcs.my_id())
        threading.Thread(target=search, daemon=True).start()

    def _check(self):
        if self._found is not None:
            found, self._found = self._found, None
            for pc in found:
                it = QListWidgetItem(f"💻 {pc['name']}  ({pc['host']})")
                it.setData(Qt.ItemDataRole.UserRole, (pc["host"], pc["port"]))
                self.list.addItem(it)
            if found:
                self.list.setCurrentRow(0)
            self.status.setText(tr("رایانه‌ای پیدا نشد. نشانی را بنویسید.", "No PC found. Type its address.") if not found
                                else "")
        if self._result is not None:
            kind, val = self._result
            self._result = None
            self.b_ok.setEnabled(True)
            if kind == "ok":
                QMessageBox.information(self, tr("جفت شد", "Paired"),
                                        tr(f"«{val}» جفت شد و از این پس همگام می‌شود.", f"“{val}” is paired and will now sync."))
                self.pcs.sync_async()
                self.accept()
            else:
                self.status.setText(val)

    def _pair(self):
        import threading
        from .phonesync import PORT
        from .pcsync import SyncFail
        addr = self.addr.text().strip()
        if addr:
            host, _, port = addr.partition(":")
            target = (host, int(port) if port.isdigit() else PORT)
        elif self.list.currentItem() is not None:
            target = self.list.currentItem().data(Qt.ItemDataRole.UserRole)
        else:
            self.status.setText(tr("یک رایانه را انتخاب کنید یا نشانی آن را بنویسید.", "Choose a PC or type its address."))
            return
        code = re.sub(r"\D", "", self.code.text().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")))
        if not code:
            self.status.setText(tr("کدی را که رایانه‌ی دیگر نشان می‌دهد بنویسید.", "Type the code the other PC shows."))
            return
        self.b_ok.setEnabled(False)
        self.status.setText(tr("در حال جفت کردن…", "Pairing…"))

        def work():
            try:
                peer = self.pcs.add(target[0], int(target[1]), code)
                self._result = ("ok", peer["name"])
            except SyncFail as e:
                msg = {"wrong_code": tr("کد درست نیست.", "Wrong code."),
                       "not_pairing": tr("در آن رایانه «جفت کردن گوشی…» باز نیست.", "“Pair a phone…” is not open on that PC."),
                       "network": tr("آن رایانه پاسخ نداد.", "That PC did not answer.")}.get(e.kind, str(e))
                self._result = ("err", msg)
            except Exception as e:  # noqa: BLE001
                self._result = ("err", str(e))
        threading.Thread(target=work, daemon=True).start()


class AboutDialog(QDialog):
    """Name, version and the data folder."""

    def __init__(self, text: str, folder, parent=None):
        super().__init__(parent)
        name = tr(APP_NAME_FA, APP_NAME_EN)
        look.window(self, tr(f"دربارهٔ {name}", f"About {name}"), 480, 480)
        v = look.page(self, Header(name))
        logo = QLabel()
        pm = QPixmap(str(resource_path("assets/icon.png"))).scaled(
            192, 192, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        pm.setDevicePixelRatio(2)
        logo.setPixmap(pm)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(logo)
        box = Card()
        self.text = QLabel(text)
        self.text.setWordWrap(True)
        self.text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        QVBoxLayout(box).addWidget(self.text)
        v.addWidget(box, 1)
        row = QHBoxLayout()
        b = button(tr("باز کردن پوشه‌ی اطلاعات", "Open the data folder"), "folder")
        b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))))
        row.addWidget(b)
        row.addStretch(1)
        b = button(tr("بستن", "Close"))
        b.clicked.connect(self.accept)
        row.addWidget(b)
        v.addLayout(row)
