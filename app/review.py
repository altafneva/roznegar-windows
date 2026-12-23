"""Weekly review: what you finished, what is still to do this week, and what is overdue."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QVBoxLayout

from . import calview, look
from .dialogs import not_interested
from .i18n import is_fa, tr
from .look import Card, Header, RoundButton, button
from .util import fa, sat_index, weekday_full

OVERDUE_DAYS = 30


def week_start(d: date) -> date:
    """Saturday on or before d."""
    return d - timedelta(days=sat_index(d))


def week_review(store, start: date, adj: int, today: date):
    """Occurrences of the week starting at `start`, split up.

    Returns dict(done, todo, overdue, total): lists of (note, date); `overdue` are not-done occurrences of the last
    30 days before today (whatever week is shown); `total` = number of occurrences in the week."""
    done, todo = [], []
    for i in range(7):
        d = start + timedelta(days=i)
        for n in store.notes_for(d, adj):
            if store.is_done(n, d):
                done.append((n, d))
            elif d >= today:
                todo.append((n, d))
    overdue = []
    for k in range(OVERDUE_DAYS, 0, -1):
        d = today - timedelta(days=k)
        for n in store.notes_for(d, adj):
            if not store.is_done(n, d):
                overdue.append((n, d))
    week_all = sum(len(store.notes_for(start + timedelta(days=i), adj)) for i in range(7))
    return {"done": done, "todo": todo, "overdue": overdue, "total": week_all}


class ReviewDialog(QDialog):
    changed = Signal()

    def __init__(self, store, ss, parent=None):
        super().__init__(parent)
        self.store, self.ss = store, ss
        self.today = date.today()
        self.start = week_start(self.today)
        look.window(self, tr("مرور هفتگی", "Weekly review"), 680, 780)
        self.head = Header(tr("مرور هفتگی", "Weekly review"))
        self.b_prev = RoundButton("right" if is_fa() else "left", tr("هفته‌ی قبل", "Previous week"))
        self.b_next = RoundButton("left" if is_fa() else "right", tr("هفته‌ی بعد", "Next week"))
        self.head.lead.addWidget(self.b_prev)
        self.head.tail.addWidget(self.b_next)
        lay = look.page(self, self.head)
        self.b_prev.clicked.connect(lambda: self._shift(-1))
        self.b_next.clicked.connect(lambda: self._shift(1))

        self.summary = QLabel()
        self.summary.setStyleSheet("font-size: 15px;")
        self.summary.setWordWrap(True)
        lay.addWidget(self.summary)

        self.lists, self.boxes = {}, {}
        for key, fa_t, en_t in (("done", "انجام‌شده این هفته", "Finished this week"),
                                ("todo", "هنوز باید انجام شود (این هفته)", "Still to do this week"),
                                ("overdue", f"عقب‌افتاده (۳۰ روز گذشته)", f"Overdue (last {OVERDUE_DAYS} days)")):
            box = Card(tr(fa_t, en_t))
            v = QVBoxLayout(box)
            lst = QListWidget()
            lst.itemChanged.connect(self._on_check)
            v.addWidget(lst)
            if key == "overdue":
                row = QHBoxLayout()
                b = button(tr("دیگر علاقه‌ای ندارم (همین مورد)", "Not interested (this one)"), "archive")
                b.clicked.connect(self._skip_selected)
                row.addWidget(b)
                row.addStretch(1)
                v.addLayout(row)
            lay.addWidget(box, 2 if key == "done" else 3)
            self.lists[key] = lst
            self.boxes[key] = box
        lay.addStretch(0)

        row = QHBoxLayout()
        self.b_today = button(tr("این هفته", "This week"), "today")
        self.b_today.clicked.connect(self._this_week)
        row.addWidget(self.b_today)
        row.addStretch(1)
        close = button(tr("بستن", "Close"))
        close.clicked.connect(self.accept)
        row.addWidget(close)
        lay.addLayout(row)
        self._loading = False
        self.reload()

    # ------------------------------------------------------------------
    def _shift(self, k):
        self.start += timedelta(days=7 * k)
        self.reload()

    def _this_week(self):
        self.today = date.today()
        self.start = week_start(self.today)
        self.reload()

    def _label(self, d: date) -> str:
        cal = self.ss.data.primary_cal
        y, m, dd = calview.ymd(cal, d, self.ss.data.hijri_adjust)
        return f"{weekday_full(sat_index(d))} {calview.num(cal, dd)} {calview.month_name(cal, m)}"

    def reload(self):
        adj = self.ss.data.hijri_adjust
        cal = self.ss.data.primary_cal
        end = self.start + timedelta(days=6)

        def fmt(d):
            y, m, dd = calview.ymd(cal, d, adj)
            return f"{calview.num(cal, dd)} {calview.month_name(cal, m)}"

        self.head.set_text(tr("مرور هفتگی", "Weekly review"), f"{fmt(self.start)} – {fmt(end)}")
        data = week_review(self.store, self.start, adj, self.today)
        self._loading = True
        self._items = {}
        for key, lst in self.lists.items():
            lst.clear()
            self.boxes[key].setVisible(bool(data[key]))      # (no empty frames)
            for n, d in data[key]:
                it = QListWidgetItem(f"{self._label(d)}  —  {n.text.replace(chr(10), ' ')}")
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                it.setCheckState(Qt.CheckState.Checked if key == "done" else Qt.CheckState.Unchecked)
                if n.color:
                    c = QColor(n.color)
                    it.setForeground(QBrush(c.lighter(125) if look.theme().dark else c.darker(120)))
                self._items[id(it)] = (n, d)
                lst.addItem(it)
        self._loading = False
        total = data["total"]
        done = len(data["done"])
        pct = round(100 * done / total) if total else 0
        self.summary.setText(tr(f"{fa(done)} از {fa(total)} مورد این هفته انجام شد ({fa(pct)}٪) • "
                                f"{fa(len(data['overdue']))} مورد عقب‌افتاده",
                                f"{done} of {total} items done this week ({pct}%) • {len(data['overdue'])} overdue"))

    def _on_check(self, item):
        if self._loading or id(item) not in self._items:
            return
        n, d = self._items[id(item)]
        self.store.set_done(n, d, item.checkState() == Qt.CheckState.Checked)
        self.reload()
        self.changed.emit()

    def _skip_selected(self):
        lst = self.lists["overdue"]
        sel = lst.selectedItems()
        if not sel:
            return
        n, d = self._items[id(sel[0])]
        if not_interested(self, self.store, n, d):
            self.reload()
            self.changed.emit()
