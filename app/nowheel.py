"""Stop the mouse wheel from changing dropdowns, spin boxes and sliders by accident while scrolling a window.
Dropdowns never react to the wheel (their open list scrolls by itself); spin boxes and sliders react only after
they were clicked (they have focus). Otherwise the wheel scrolls the surrounding scroll area."""
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import QAbstractScrollArea, QAbstractSpinBox, QApplication, QComboBox, QDialog, QLineEdit, QSlider


class NoWheelFilter(QObject):
    def eventFilter(self, obj, event):
        t = event.type()
        if t == QEvent.Type.Show and isinstance(obj, QDialog) and obj.isWindow():
            from .style import paint_caption                  # (one filter for the whole app: every event passes here)
            paint_caption(obj)
            return False
        if t == QEvent.Type.Show and isinstance(obj, (QAbstractSpinBox, QSlider, QComboBox)):
            # the default policy gives these widgets the focus on a wheel turn: click/tab only instead
            obj.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            return False
        if t != QEvent.Type.Wheel:
            return False
        if isinstance(obj, QLineEdit) and isinstance(obj.parentWidget(), (QAbstractSpinBox, QComboBox)):
            obj = obj.parentWidget()          # the number / text part inside a spin box or combo
        if isinstance(obj, QComboBox):
            blocked = True
        elif isinstance(obj, (QAbstractSpinBox, QSlider)):
            blocked = not obj.hasFocus()
        else:
            return False
        if not blocked:
            return False
        w = obj.parentWidget()
        while w is not None and not isinstance(w, QAbstractScrollArea):
            w = w.parentWidget()
        if w is not None:
            QApplication.sendEvent(w.viewport(), event)       # let the window scroll instead
        return True


def install(app):
    f = NoWheelFilter(app)
    app.installEventFilter(f)
    app._nowheel = f
    return f
