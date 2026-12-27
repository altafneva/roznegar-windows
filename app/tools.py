"""Date converter, days-between tool and the yearly overview window."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel,
                               QSpinBox, QTabWidget, QVBoxLayout, QWidget)

from . import calview, holidays, jalali, look
from .hijri import hijri_to_date
from .i18n import is_fa, tr
from .look import Card, Header, RoundButton, button
from .util import fa, sat_index, week_col, week_head, weekday_full

# Year limits of the date boxes: the app's whole span, 1 AH (622 AD) .. 3600 AD, in each calendar.
RANGES = {c: (calview.month_limits(c)[0][0], calview.month_limits(c)[1][0]) for c in calview.CALS}


class DateInput(QWidget):
    """Calendar choice + year / month / day boxes. value() gives a Gregorian date or None."""
    changed = Signal()

    def __init__(self, d: date | None = None, cal: str = "solar", adj: int = 0, parent=None):
        super().__init__(parent)
        self.adj = adj
        self._cal = cal
        self._loading = False
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.cal = QComboBox()
        for c in calview.CALS:
            self.cal.addItem(calview.cal_name(c), c)
        self.cal.setCurrentIndex(calview.CALS.index(cal))
        self.day = QSpinBox()
        self.day.setRange(1, 31)
        self.month = QComboBox()
        self.year = QSpinBox()
        for w in (self.cal, self.day, self.month, self.year):
            lay.addWidget(w)
        self._fill_months()
        self.set_date(d or date.today())
        self.cal.currentIndexChanged.connect(self._cal_changed)
        for w in (self.day, self.year):
            w.valueChanged.connect(self._field_changed)
        self.month.currentIndexChanged.connect(self._field_changed)

    def _fill_months(self):
        c = self.cal.currentData()
        self.month.blockSignals(True)
        self.month.clear()
        for i in range(12):
            self.month.addItem(calview.month_name(c, i + 1))
        self.month.blockSignals(False)
        lo, hi = RANGES[c]
        self.year.setRange(lo, hi)

    def set_date(self, d: date):
        d = min(max(d, calview.MIN_DATE), calview.MAX_DATE)
        self._loading = True
        c = self.cal.currentData()
        y, m, dd = calview.ymd(c, d, self.adj)
        self.year.setValue(y)
        self.month.setCurrentIndex(m - 1)
        self.day.setValue(dd)
        self._loading = False
        self._last = d

    def value(self):
        c = self.cal.currentData()
        y, m, dd = self.year.value(), self.month.currentIndex() + 1, self.day.value()
        try:
            if c == "solar":
                if dd > jalali.month_length(y, m):
                    return None
                g = jalali.from_jalali(y, m, dd)
                return g if calview.MIN_DATE <= g <= calview.MAX_DATE else None
            if c == "gregorian":
                g = date(y, m, dd)
            else:
                g = hijri_to_date(y, m, dd, self.adj)
            if g is not None and not calview.MIN_DATE <= g <= calview.MAX_DATE:
                return None
            return g
        except (ValueError, OverflowError):
            return None

    def _field_changed(self, *_):
        if self._loading:
            return
        v = self.value()
        if v is not None:
            self._last = v
        self.changed.emit()

    def _cal_changed(self):
        keep = self._last
        self._fill_months()
        self.set_date(keep)
        self.changed.emit()


def describe_all(d: date, adj: int = 0) -> str:
    lines = []
    for c in calview.CALS:
        if not calview.has_date(c, d):
            lines.append(f"{calview.cal_name(c)}: —")
            continue
        y, m, dd = calview.ymd(c, d, adj)
        lines.append(f"{calview.cal_name(c)}: {calview.num(c, dd)} {calview.month_name(c, m)} {calview.num(c, y)}")
    return "\n".join(lines)


def solar_difference(a: date, b: date):
    """(years, months, days) between two dates, counted in solar months."""
    if a > b:
        a, b = b, a
    ay, am, ad = jalali.to_jalali(a)
    by, bm, bd = jalali.to_jalali(b)
    y, m, d = by - ay, bm - am, bd - ad
    if d < 0:
        m -= 1
        pm = jalali.add_months(by, bm, -1)
        d += jalali.month_length(*pm)
    if m < 0:
        y -= 1
        m += 12
    return y, m, d


class DateToolsDialog(QDialog):
    dateChosen = Signal(object)              # "Show on calendar": a Gregorian date

    def __init__(self, ss, tab: int = 0, parent=None):
        super().__init__(parent)
        look.window(self, tr("ابزار تاریخ", "Date tools"), 640, 560)
        adj = ss.data.hijri_adjust
        cal = ss.data.primary_cal
        lay = look.page(self, Header(tr("ابزار تاریخ", "Date tools")))
        self.tabs = QTabWidget()
        lay.addWidget(self.tabs, 1)

        # converter
        w1 = QWidget()
        v1 = QVBoxLayout(w1)
        hint = QLabel(tr("یک تاریخ را در هر تقویمی وارد کنید؛ معادل آن در سه تقویم نشان داده می‌شود:", "Enter a date in any calendar; its equivalent in all three calendars is shown:"))
        hint.setWordWrap(True)
        v1.addWidget(hint)
        self.src = DateInput(date.today(), cal, adj)
        v1.addWidget(self.src)
        self.out1 = QLabel()
        self.out1.setStyleSheet("font-size: 16px;")
        self.out1.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        c1 = Card(tr("همین روز در سه تقویم", "The same day in the three calendars"))
        QVBoxLayout(c1).addWidget(self.out1)
        v1.addWidget(c1)
        self.show_btn = button(tr("نمایش در تقویم", "Show on calendar"), "calendar", primary=True)
        self.show_btn.clicked.connect(self._show_on_calendar)
        v1.addWidget(self.show_btn, 0, Qt.AlignmentFlag.AlignLeading)
        v1.addStretch(1)
        self.src.changed.connect(self._convert)
        self.tabs.addTab(w1, tr("مبدل تاریخ", "Date converter"))

        # days between
        w2 = QWidget()
        f2 = QFormLayout(w2)
        self.a = DateInput(date.today(), cal, adj)
        self.b = DateInput(date.today() + timedelta(days=30), cal, adj)
        f2.addRow(tr("از تاریخ:", "From:"), self.a)
        f2.addRow(tr("تا تاریخ:", "To:"), self.b)
        self.out2 = QLabel()
        self.out2.setStyleSheet("font-size: 16px;")
        self.out2.setWordWrap(True)
        c2 = Card(tr("فاصله", "Difference"))
        QVBoxLayout(c2).addWidget(self.out2)
        f2.addRow(c2)
        self.a.changed.connect(self._between)
        self.b.changed.connect(self._between)
        self.tabs.addTab(w2, tr("فاصله‌ی دو تاریخ", "Days between"))

        row = QHBoxLayout()
        row.addStretch(1)
        close = button(tr("بستن", "Close"))
        close.clicked.connect(self.accept)
        row.addWidget(close)
        lay.addLayout(row)
        self._convert()
        self._between()
        self.tabs.setCurrentIndex(tab)
        self.adj = adj

    def _show_on_calendar(self):
        d = self.src.value()
        if d is not None:
            self.dateChosen.emit(d)

    def _convert(self):
        d = self.src.value()
        self.show_btn.setEnabled(d is not None)
        if d is None:
            self.out1.setText(tr("این تاریخ وجود ندارد.", "This date does not exist."))
            return
        self.out1.setText(weekday_full(sat_index(d)) + "\n" + describe_all(d, self.src.adj))

    def _between(self):
        a, b = self.a.value(), self.b.value()
        if a is None or b is None:
            self.out2.setText(tr("یکی از تاریخ‌ها وجود ندارد.", "One of the dates does not exist."))
            return
        days = abs((b - a).days)
        y, m, d = solar_difference(a, b)
        parts = [tr(f"{fa(days)} روز", f"{days} days"),
                 tr(f"{fa(days // 7)} هفته و {fa(days % 7)} روز", f"{days // 7} weeks and {days % 7} days")]
        bits = []
        if y:
            bits.append(tr(f"{fa(y)} سال", f"{y} years"))
        if m:
            bits.append(tr(f"{fa(m)} ماه", f"{m} months"))
        if d or not bits:
            bits.append(tr(f"{fa(d)} روز", f"{d} days"))
        parts.append(tr("(شمسی) ", "(solar months) ") + tr(" و ", " and ").join(bits))
        self.out2.setText("\n".join(parts))


class YearCanvas(QWidget):
    monthClicked = Signal(int, int)          # year, month in the main calendar

    def __init__(self, ss, store, parent=None):
        super().__init__(parent)
        self.ss, self.store = ss, store
        self.cal = ss.data.primary_cal
        self.year = calview.ymd(self.cal, date.today(), ss.data.hijri_adjust)[0]
        self._rects = []
        self._hot = None
        self.setMouseTracking(True)
        self.setMinimumSize(640, 470)

    @staticmethod
    def _colx(box, k, cw):
        return box.right() - 8 - (k + 1) * cw if is_fa() else box.left() + 8 + k * cw

    def paintEvent(self, _e):
        s = self.ss.data
        from . import themes
        th = themes.current(s)
        adj = s.hijri_adjust
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pl = look.pal()
        p.fillRect(self.rect(), QColor(pl["bg"]))
        text, sub = QColor(pl["text"]), QColor(pl["sub"])
        red = QColor(*th.holiday)
        accent = QColor(themes.effective_accent(s, th.dark))
        today = date.today()
        W, H = self.width(), self.height()
        cols, rows = 4, 3
        mw, mh = (W - 40) / cols, (H - 30) / rows
        self._rects = []
        for i in range(12):
            m = i + 1
            r, c = divmod(i, cols)
            x = (W - 20 - (c + 1) * mw) if is_fa() else (20 + c * mw)   # Persian runs right-to-left
            y = 15 + r * mh
            box = QRectF(x + 6, y + 4, mw - 12, mh - 8)
            self._rects.append((box, m))
            look.paint_card(p, box, hover=self._hot == m)
            f = QFont("Vazirmatn")
            f.setPixelSize(17)
            f.setBold(True)
            p.setFont(f)
            p.setPen(text)
            p.drawText(QRectF(box.left(), box.top() + 4, box.width(), 26), Qt.AlignmentFlag.AlignCenter,
                       calview.month_name(self.cal, m))
            lo, hi = calview.month_limits(self.cal)
            days = calview.month_days(self.cal, self.year, m, adj) if lo <= (self.year, m) <= hi else []
            cw, rh = (box.width() - 16) / 7, (box.height() - 64) / 6
            f2 = QFont("Vazirmatn")
            f2.setPixelSize(12)
            p.setFont(f2)
            for k in range(7):
                name = week_head(self.cal, k)
                p.setPen(red if k == 6 else sub)
                p.drawText(QRectF(self._colx(box, k, cw), box.top() + 32, cw, 16),
                           Qt.AlignmentFlag.AlignCenter, name)
            row, last = 0, -1
            for d in days:
                col = week_col(self.cal, d)
                if col <= last:
                    row += 1
                last = col
                cell = QRectF(self._colx(box, col, cw), box.top() + 50 + row * rh, cw, rh)
                hol = bool(holidays.holidays_for(d, adj))
                if d == today:
                    p.setPen(QPen(accent, 1.6))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawRoundedRect(cell.adjusted(2, 1, -2, -1), 6, 6)
                p.setPen(red if (col == 6 or hol) else text)
                label = calview.num(self.cal, calview.ymd(self.cal, d, adj)[2])
                p.drawText(cell, Qt.AlignmentFlag.AlignCenter, label)
                notes = [n for n in self.store.notes_for(d, adj)
                         if n.highlight != "none" and not self.store.is_done(n, d)]
                if notes:
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(notes[0].color or s.note_color))
                    p.drawEllipse(QPointF(cell.center().x(), cell.bottom() - 3), 2.6, 2.6)
        p.end()

    def mouseMoveEvent(self, e):
        hot = next((m for box, m in self._rects if box.contains(e.position())), None)
        if hot != self._hot:
            self._hot = hot
            self.setCursor(Qt.CursorShape.PointingHandCursor if hot else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, _e):
        self._hot = None
        self.update()

    def mousePressEvent(self, e):
        for box, m in self._rects:
            if box.contains(e.position()):
                self.monthClicked.emit(self.year, m)
                return


class YearViewDialog(QDialog):
    monthChosen = Signal(int, int)

    def __init__(self, ss, store, parent=None):
        super().__init__(parent)
        look.window(self, tr("نمای سالانه", "Year view"), 940, 780)
        self.head = Header(tr("نمای سالانه", "Year view"))
        self.prev = RoundButton("right" if is_fa() else "left", tr("سال قبل", "Previous year"))
        self.next = RoundButton("left" if is_fa() else "right", tr("سال بعد", "Next year"))
        self.head.lead.addWidget(self.prev)
        self.head.tail.addWidget(self.next)
        lay = look.page(self, self.head, (0, 0, 0, 0))
        self.canvas = YearCanvas(ss, store)
        lay.addWidget(self.canvas, 1)
        self.prev.clicked.connect(lambda: self._shift(-1))
        self.next.clicked.connect(lambda: self._shift(1))
        self.canvas.monthClicked.connect(self._chosen)
        self._retitle()

    def _retitle(self):
        self.head.set_text(calview.num(self.canvas.cal, self.canvas.year), tr("برای باز کردن هر ماه روی آن بزنید",
                                                                             "Click a month to open it"))
        self.canvas.update()

    def _shift(self, k):
        (lo, _m1), (hi, _m2) = calview.month_limits(self.canvas.cal)
        self.canvas.year = min(max(self.canvas.year + k, lo), hi)
        self._retitle()

    def _chosen(self, y, m):
        self.monthChosen.emit(y, m)
