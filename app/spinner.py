"""A small round "please wait" spinner shown over a dialog while a setting is being applied.

Applying a setting re-draws the whole widget, which can take a moment on a slow PC.  The spinner is painted at once
(before the work starts), so the user sees that the click registered, and it stays up a short moment after the work.
"""
import time

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

MIN_SHOWN = 0.35        # seconds the spinner stays visible at least (a shorter flash looks like a glitch)
AFTER = 0.30            # and at least this long after the work is done


class Spinner(QWidget):
    SIZE = 64

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.resize(self.SIZE, self.SIZE)
        self.angle = 0
        self.shown_at = 0.0
        self.color = QColor("#2BA89C")
        self._spin = QTimer(self)
        self._spin.setInterval(16)
        self._spin.timeout.connect(self._step)
        self._hide = QTimer(self)
        self._hide.setSingleShot(True)
        self._hide.timeout.connect(self._finish)
        self.hide()

    # ------------------------------------------------------------------ use
    def busy(self, work):
        """Show the spinner, paint it now, run work(), then hide the spinner a little later."""
        self.start()
        try:
            return work()
        finally:
            self.done()

    def start(self):
        p = self.parentWidget()
        if p is not None:
            self.move((p.width() - self.width()) // 2, (p.height() - self.height()) // 2)
        self.shown_at = time.monotonic()
        self._hide.stop()
        self.show()
        self.raise_()
        self._spin.start()
        self.repaint()          # paint now: the work that follows blocks the event loop

    def done(self):
        left = max(AFTER, MIN_SHOWN - (time.monotonic() - self.shown_at))
        self._hide.start(int(left * 1000))

    def _finish(self):
        self._spin.stop()
        self.hide()

    def _step(self):
        self.angle = (self.angle + 8) % 360
        self.update()

    # ------------------------------------------------------------------ look
    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(20, 40, 55, 200))
        p.drawRoundedRect(r, 16, 16)
        ring = r.adjusted(14, 14, -14, -14)
        pen = QPen(QColor(255, 255, 255, 45), 5)
        p.setPen(pen)
        p.drawEllipse(ring)
        pen = QPen(self.color, 5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(ring, int(-self.angle * 16), int(100 * 16))
        p.end()
