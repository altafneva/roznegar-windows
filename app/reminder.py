"""Reminder pop-up with Done / Not interested / Snooze."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from PySide6.QtCore import Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QSpinBox,
                               QVBoxLayout)

from . import look
from .i18n import tr
from .look import Card, Header, button
from .util import fa

DEFAULT_SNOOZE_MIN = 30


def tomorrow_morning(now: datetime) -> datetime:
    return datetime.combine(now.date() + timedelta(days=1), datetime.min.time()).replace(hour=9)


class ReminderPopup(QDialog):
    """Emits one of: done, dropped, ack, snoozed(minutes or ISO)."""
    action = Signal(str, str)        # (name, value) value = ISO datetime for 'snooze'
    keeps_calendar_open = False      # a waiting reminder does not keep the tile-mode calendar open

    def __init__(self, note, occ: date, when: datetime, parent=None, occ_text: str = ""):
        super().__init__(parent)
        self.note, self.occ = note, occ
        look.window(self, tr("یادآوری", "Reminder"), 500, 400, on_top=True)
        lay = look.page(self, Header(tr("یادآوری", "Reminder"), tr("ساعت ", "at ") + fa(f"{when:%H:%M}")))
        box = Card()
        bl = QVBoxLayout(box)
        text = QLabel(note.text)
        text.setWordWrap(True)
        text.setStyleSheet("font-size: 18px; font-weight: bold;")
        bl.addWidget(text)
        if occ_text:
            ev = QLabel(tr("تاریخ رویداد: ", "Event date: ") + occ_text)
            ev.setProperty("danger", True)
            ev.setStyleSheet("font-size: 14px; font-weight: bold;")
            ev.setWordWrap(True)
            bl.addWidget(ev)
        if note.items:
            its = QLabel("• " + "\n• ".join(note.items))
            its.setWordWrap(True)
            bl.addWidget(its)
        bl.addStretch(1)
        lay.addWidget(box, 1)

        r1 = QHBoxLayout()
        b = button(tr("انجام شد", "Done"), "check", primary=True)
        b.clicked.connect(lambda: self._emit("done"))
        r1.addWidget(b)
        b = button(tr("دیگر علاقه‌ای ندارم", "Not interested anymore"), "archive")
        b.clicked.connect(lambda: self._emit("drop"))
        r1.addWidget(b)
        b = button(tr("بستن", "Dismiss"))
        b.clicked.connect(lambda: self._emit("ack"))
        r1.addWidget(b)
        lay.addLayout(r1)

        sn = Card(tr("به تعویق انداختن", "Snooze"))
        sl = QVBoxLayout(sn)
        r2 = QHBoxLayout()
        main = button(tr(f"{fa(DEFAULT_SNOOZE_MIN)} دقیقه", f"{DEFAULT_SNOOZE_MIN} minutes"))
        main.setDefault(True)
        main.clicked.connect(lambda: self._snooze_minutes(DEFAULT_SNOOZE_MIN))
        r2.addWidget(main)
        for label, minutes in ((tr("۱ ساعت", "1 hour"), 60), (tr("۳ ساعت", "3 hours"), 180)):
            b = button(label)
            b.clicked.connect(lambda _=False, m=minutes: self._snooze_minutes(m))
            r2.addWidget(b)
        b = button(tr("فردا", "Tomorrow"))
        b.clicked.connect(lambda: self._emit("snooze", tomorrow_morning(datetime.now()).isoformat(timespec="seconds")))
        r2.addWidget(b)
        sl.addLayout(r2)

        r3 = QHBoxLayout()
        r3.addWidget(QLabel(tr("مقدار دلخواه:", "Custom:")))
        self.amount = QSpinBox()
        self.amount.setRange(1, 9999)
        self.amount.setValue(2)
        self.unit = QComboBox()
        self.unit.addItem(tr("دقیقه", "minutes"), 1)
        self.unit.addItem(tr("ساعت", "hours"), 60)
        self.unit.addItem(tr("روز", "days"), 1440)
        go = button(tr("به تعویق بینداز", "Snooze"))
        go.clicked.connect(lambda: self._snooze_minutes(self.amount.value() * self.unit.currentData()))
        for w in (self.amount, self.unit, go):
            r3.addWidget(w)
        r3.addStretch(1)
        sl.addLayout(r3)
        lay.addWidget(sn)

        scr = QGuiApplication.primaryScreen().availableGeometry()
        self.adjustSize()
        self.move(scr.right() - self.width() - 24, scr.bottom() - self.height() - 24)

    def _snooze_minutes(self, minutes: int):
        self._emit("snooze", (datetime.now() + timedelta(minutes=minutes)).isoformat(timespec="seconds"))

    def _emit(self, name: str, value: str = ""):
        self.action.emit(name, value)
        self.accept()

    def closeEvent(self, e):         # closing with the X keeps it pending (shown again after a restart)
        super().closeEvent(e)


class NoticeDialog(QDialog):
    """A short message with a few answer buttons (used for the Islamic-calendar update reminders).
    `buttons`: [(answer, text)]. `answered` gets the answer; closing the window answers 'close'."""
    answered = Signal(str)
    keeps_calendar_open = False

    def __init__(self, title: str, text: str, buttons, parent=None):
        super().__init__(parent)
        look.window(self, title, 500, 280, on_top=True)
        self._answer = None
        lay = look.page(self, Header(title))
        body = QLabel(text)
        body.setWordWrap(True)
        body.setStyleSheet("font-size: 14px;")
        box = Card()
        QVBoxLayout(box).addWidget(body)
        lay.addWidget(box, 1)
        row = QHBoxLayout()
        self.buttons = {}
        for ans, label in buttons:
            b = button(label)
            b.clicked.connect(lambda _=False, a=ans: self._pick(a))
            row.addWidget(b)
            self.buttons[ans] = b
        lay.addLayout(row)

    def _pick(self, ans):
        self._answer = ans
        self.close()

    def closeEvent(self, ev):
        a, self._answer = self._answer or "close", "sent"
        if a != "sent":
            self.answered.emit(a)
        super().closeEvent(ev)
