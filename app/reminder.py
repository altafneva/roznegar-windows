"""Reminder pop-up with Done / Not interested / Snooze."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QSpinBox,
                               QVBoxLayout)

from .i18n import layout_dir, tr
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
        self.setWindowTitle(tr("یادآوری", "Reminder"))
        self.setLayoutDirection(layout_dir())
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.WindowStaysOnTopHint)
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        title = QLabel("⏰ " + tr("یادآوری", "Reminder") + f"  {when:%H:%M}")
        title.setStyleSheet("font-size: 13px;"); title.setProperty("hint", True)
        lay.addWidget(title)
        text = QLabel(note.text)
        text.setWordWrap(True)
        text.setStyleSheet("font-size: 18px; font-weight: bold;")
        lay.addWidget(text)
        if occ_text:
            ev = QLabel(tr("تاریخ رویداد: ", "Event date: ") + occ_text)
            ev.setStyleSheet("font-size: 14px; color: #c0392b; font-weight: bold;")
            ev.setWordWrap(True)
            lay.addWidget(ev)
        if note.items:
            lay.addWidget(QLabel("• " + "\n• ".join(note.items)))

        r1 = QHBoxLayout()
        b = QPushButton(tr("انجام شد", "Done"))
        b.clicked.connect(lambda: self._emit("done"))
        r1.addWidget(b)
        b = QPushButton(tr("دیگر علاقه‌ای ندارم", "Not interested anymore"))
        b.clicked.connect(lambda: self._emit("drop"))
        r1.addWidget(b)
        b = QPushButton(tr("بستن", "Dismiss"))
        b.clicked.connect(lambda: self._emit("ack"))
        r1.addWidget(b)
        lay.addLayout(r1)

        lay.addWidget(QLabel(tr("به تعویق انداختن:", "Snooze:")))
        r2 = QHBoxLayout()
        main = QPushButton(tr(f"{fa(DEFAULT_SNOOZE_MIN)} دقیقه", f"{DEFAULT_SNOOZE_MIN} minutes"))
        main.setDefault(True)
        main.clicked.connect(lambda: self._snooze_minutes(DEFAULT_SNOOZE_MIN))
        r2.addWidget(main)
        for label, minutes in ((tr("۱ ساعت", "1 hour"), 60), (tr("۳ ساعت", "3 hours"), 180)):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, m=minutes: self._snooze_minutes(m))
            r2.addWidget(b)
        b = QPushButton(tr("فردا", "Tomorrow"))
        b.clicked.connect(lambda: self._emit("snooze", tomorrow_morning(datetime.now()).isoformat(timespec="seconds")))
        r2.addWidget(b)
        lay.addLayout(r2)

        r3 = QHBoxLayout()
        r3.addWidget(QLabel(tr("مقدار دلخواه:", "Custom:")))
        self.amount = QSpinBox()
        self.amount.setRange(1, 9999)
        self.amount.setValue(2)
        self.unit = QComboBox()
        self.unit.addItem(tr("دقیقه", "minutes"), 1)
        self.unit.addItem(tr("ساعت", "hours"), 60)
        self.unit.addItem(tr("روز", "days"), 1440)
        go = QPushButton(tr("به تعویق بینداز", "Snooze"))
        go.clicked.connect(lambda: self._snooze_minutes(self.amount.value() * self.unit.currentData()))
        for w in (self.amount, self.unit, go):
            r3.addWidget(w)
        r3.addStretch(1)
        lay.addLayout(r3)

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
        self.setWindowTitle(title)
        self.setLayoutDirection(layout_dir())
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.WindowStaysOnTopHint)
        self.setMinimumWidth(460)
        self._answer = None
        lay = QVBoxLayout(self)
        head = QLabel("🌙 " + title)
        head.setStyleSheet("font-size: 16px; font-weight: bold;")
        lay.addWidget(head)
        body = QLabel(text)
        body.setWordWrap(True)
        body.setStyleSheet("font-size: 14px;")
        lay.addWidget(body)
        row = QHBoxLayout()
        self.buttons = {}
        for ans, label in buttons:
            b = QPushButton(label)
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
