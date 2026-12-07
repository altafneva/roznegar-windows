"""A thin line at the screen edge that marks where the auto-hidden widget is."""
from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget


class EdgeLine(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool |
                            Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def place(self, left_side: bool, scr: QRect, center_y: int, length=90, thick=4):
        w = thick + 2
        y = min(max(center_y - length // 2, scr.top()), scr.bottom() + 1 - length)
        self.setGeometry(scr.left() if left_side else scr.right() + 1 - w, y, w, length)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        rad = min(r.width(), r.height()) / 2
        p.setPen(QPen(QColor(0, 0, 0, 60), 1))
        p.setBrush(QColor(200, 204, 214, 200))
        p.drawRoundedRect(r, rad, rad)
