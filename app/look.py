"""The painted parts of the app's windows (1.6): page headers, icons, cards, switches, chips, the theme picker and the
right-click menu. Everything reads the current theme while painting, so a window that is open follows a theme change."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QAction, QColor, QFont, QFontMetrics, QGuiApplication, QIcon, QLinearGradient, QPainter, \
    QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QDialog, QGroupBox, QHBoxLayout, QLabel, QLayout, QMenu,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget, QWidgetAction)

from . import ornament as orn
from . import style, themes
from .i18n import layout_dir, tr


def theme():
    return style.current_theme()


def pal() -> dict:
    return style.ui_palette(theme())


def accent() -> QColor:
    return QColor(style.current_accent())


def line_color() -> QColor:
    """Frames and ornaments: the theme's ornament colour, a quiet line in the plain themes."""
    t = theme()
    return QColor(*t.gold) if t.ornate else QColor(pal()["cardline"])


# ------------------------------------------------------------------ icons (24 x 24 outlines)
_ICONS = {
    "globe": "<circle cx='12' cy='12' r='9'/><path d='M3 12h18M12 3c3 2.6 4.2 5.6 4.2 9S15 18.4 12 21c-3-2.6-4.2-5.6-4.2-9S9 5.6 12 3'/>",
    "palette": "<path d='M12 3a9 9 0 1 0 0 18c1.5 0 2-1 1.7-2.1-.5-1.7.4-2.9 2.1-2.9H18a3 3 0 0 0 3-3.2C20.6 7.3 16.7 3 12 3z'/><circle cx='7.5' cy='11.5' r='.9'/><circle cx='10.5' cy='7.5' r='.9'/><circle cx='15.5' cy='8.5' r='.9'/>",
    "mosque": "<path d='M4 21v-6.5h16V21M12 4v1.5M12 5.5c2 2 5.5 3.6 5.5 6.8 0 .9-.3 1.6-.8 2.2H7.3c-.5-.6-.8-1.3-.8-2.2 0-3.2 3.5-4.8 5.5-6.8zM9.8 21v-2.6a2.2 2.2 0 0 1 4.4 0V21M2.5 21h19'/>",
    "monitor": "<rect x='3' y='4' width='18' height='12.5' rx='2'/><path d='M12 16.5V20M8 20h8'/>",
    "notes": "<rect x='5' y='3' width='14' height='18' rx='2.2'/><path d='M8.5 8h7M8.5 12h7M8.5 16h4'/>",
    "sync": "<path d='M20 11a8 8 0 0 0-14.3-4L4 8.8M4 4v4.8h4.8M4 13a8 8 0 0 0 14.3 4l1.7-1.8M20 20v-4.8h-4.8'/>",
    "wifi": "<path d='M2.5 9a14 14 0 0 1 19 0M5.7 12.6a9.3 9.3 0 0 1 12.6 0M8.9 16a4.7 4.7 0 0 1 6.2 0'/><circle cx='12' cy='19.3' r='.9'/>",
    "info": "<circle cx='12' cy='12' r='9'/><path d='M12 11v5.5M12 7.6v.1'/>",
    "bell": "<path d='M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 1.8h-15zM10 21h4M12 3v2'/>",
    "calendar": "<rect x='3.5' y='5' width='17' height='15.5' rx='2.4'/><path d='M3.5 10h17M8 3v4M16 3v4M8 14h.1M12 14h.1M16 14h.1M8 17h.1M12 17h.1'/>",
    "today": "<path d='M19.5 12a7.5 7.5 0 1 1-2.4-5.5L19.5 9M19.5 4v5h-5'/>",
    "gear": "<circle cx='12' cy='12' r='3.2'/><path d='M10.3 3h3.4l.5 2.6 1.9.8 2.2-1.5 2.4 2.4-1.5 2.2.8 1.9 2.6.5v3.4l-2.6.5-.8 1.9 1.5 2.2-2.4 2.4-2.2-1.5-1.9.8-.5 2.6h-3.4l-.5-2.6-1.9-.8-2.2 1.5-2.4-2.4 1.5-2.2-.8-1.9L1.5 15.3v-3.4' transform='translate(1.8 -.9) scale(.86)'/>",
    "search": "<circle cx='10.8' cy='10.8' r='6.8'/><path d='M16 16l5 5'/>",
    "week": "<path d='M4 4v16h16M8.5 16v-4M13 16V8M17.5 16v-6'/>",
    "year": "<rect x='3.5' y='3.5' width='7' height='7' rx='1.6'/><rect x='13.5' y='3.5' width='7' height='7' rx='1.6'/><rect x='3.5' y='13.5' width='7' height='7' rx='1.6'/><rect x='13.5' y='13.5' width='7' height='7' rx='1.6'/>",
    "convert": "<path d='M4 8.5h15M15 4.5l4 4-4 4M20 15.5H5M9 11.5l-4 4 4 4'/>",
    "between": "<path d='M3.5 5v14M20.5 5v14M6.5 12h11M9.5 9l-3 3 3 3M14.5 9l3 3-3 3'/>",
    "export": "<path d='M12 15.5V4M7.8 8L12 3.8 16.2 8M4 14.5V18a2.5 2.5 0 0 0 2.5 2.5h11A2.5 2.5 0 0 0 20 18v-3.5'/>",
    "power": "<path d='M12 3.5v8M6.8 6.5a8 8 0 1 0 10.4 0'/>",
    "plus": "<path d='M12 5v14M5 12h14'/>",
    "check": "<path d='M4.5 12.5l5 5 10-11'/>",
    "trash": "<path d='M4 6.5h16M9 6.5V4h6v2.5M6.5 6.5L7.3 20h9.4l.8-13.5M10.2 10.5v6M13.8 10.5v6'/>",
    "edit": "<path d='M4 20l1-4.5L16 4.5l3.5 3.5-11 11zM13.5 7l3.5 3.5'/>",
    "archive": "<path d='M3.5 4.5h17V9h-17zM5 9v11h14V9M9.5 13h5'/>",
    "moon": "<path d='M19.5 14.5A8 8 0 1 1 10 4.2a6.5 6.5 0 0 0 9.5 10.3z'/>",
    "sun": "<circle cx='12' cy='12' r='4'/><path d='M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3L7 7M17 17l1.7 1.7M18.7 5.3L17 7M7 17l-1.7 1.7'/>",
    "auto": "<circle cx='12' cy='12' r='8.5'/><path d='M12 3.5v17M12 7h6.5M12 11h8.3M12 15h7.5'/>",
    "repeat": "<path d='M17 2.5l3.5 3.5L17 9.5M3.5 11.5V10a4 4 0 0 1 4-4h13M7 21.5L3.5 18 7 14.5M20.5 12.5V14a4 4 0 0 1-4 4h-13'/>",
    "phone": "<rect x='6.5' y='2.5' width='11' height='19' rx='2.5'/><path d='M11 18.5h2'/>",
    "laptop": "<rect x='4.5' y='4.5' width='15' height='11' rx='1.8'/><path d='M2 19.5h20'/>",
    "shield": "<path d='M12 3l7.5 2.8v5.7c0 4.5-3.2 8-7.5 9.5-4.3-1.5-7.5-5-7.5-9.5V5.8z'/>",
    "folder": "<path d='M3 6.5A1.5 1.5 0 0 1 4.5 5H9l2.2 2.5h8.3A1.5 1.5 0 0 1 21 9v9a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18z'/>",
    "left": "<path d='M14.5 5.5L8 12l6.5 6.5'/>",
    "right": "<path d='M9.5 5.5L16 12l-6.5 6.5'/>",
    "back_l": "<path d='M20 12H4.5M10.5 6l-6 6 6 6'/>",
    "back_r": "<path d='M4 12h15.5M13.5 6l6 6-6 6'/>",
}
_icon_cache = {}


def paint_icon(p: QPainter, name: str, r: QRectF, color: QColor, width=1.8):
    from PySide6.QtCore import QByteArray
    from PySide6.QtSvg import QSvgRenderer
    key = (name, color.name(), round(width * 10))
    ren = _icon_cache.get(key)
    if ren is None:
        svg = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='{color.name()}' "
               f"stroke-width='{width}' stroke-linecap='round' stroke-linejoin='round'>{_ICONS[name]}</svg>")
        if len(_icon_cache) > 300:
            _icon_cache.clear()
        ren = _icon_cache[key] = QSvgRenderer(QByteArray(svg.encode()))
    o = p.opacity()
    p.setOpacity(o * color.alphaF())
    ren.render(p, r)
    p.setOpacity(o)


def icon(name: str, color=None, size=24, gap=0) -> QIcon:
    """gap: empty room beside the outline, on the side of a button's text."""
    x = gap * 3 if layout_dir() == Qt.LayoutDirection.RightToLeft else 0
    out = QIcon()
    for mode, col in ((QIcon.Mode.Normal, QColor(color) if color else QColor(pal()["text"])),
                      (QIcon.Mode.Disabled, QColor(pal()["dis"]))):
        pm = QPixmap((size + gap) * 3, size * 3)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_icon(p, name, QRectF(x, 0, size * 3, size * 3), col)
        p.end()
        out.addPixmap(pm, mode)
    return out


# ------------------------------------------------------------------ windows
def window(dlg: QDialog, title: str, w: int, h: int, on_top=None):
    """A normal, resizable window with minimize, maximize and close buttons, sized to fit the screen.
    on_top: None = only while the calendar itself is kept on top (else it would cover its own windows)."""
    dlg.setWindowTitle(title)
    dlg.setLayoutDirection(layout_dir())
    if on_top is None:
        on_top = _calendar_on_top()
    F = Qt.WindowType
    fl = (F.Window | F.WindowTitleHint | F.WindowSystemMenuHint | F.WindowMinimizeButtonHint
          | F.WindowMaximizeButtonHint | F.WindowCloseButtonHint)
    if on_top:
        fl |= F.WindowStaysOnTopHint
    dlg.setWindowFlags(fl)
    dlg.setSizeGripEnabled(False)
    a = QGuiApplication.primaryScreen().availableGeometry()
    w, h = min(w, a.width() - 40), min(h, a.height() - 60)
    dlg.resize(w, h)


_on_top_source = None


def set_on_top_source(fn):
    global _on_top_source
    _on_top_source = fn


def _calendar_on_top() -> bool:
    try:
        return bool(_on_top_source and _on_top_source())
    except Exception:  # noqa: BLE001
        return False


def button(text: str = "", ic: str = "", primary=False, danger=False) -> QPushButton:
    b = ThemedButton(text, ic)
    b.setAutoDefault(False)
    if primary:
        b.setProperty("primary", True)
    if danger:
        b.setProperty("danger", True)
    b._tint()
    return b


class ThemedButton(QPushButton):
    """A push button whose outline icon follows the theme."""

    def __init__(self, text="", ic="", parent=None):
        super().__init__(text, parent)
        self._ic = ic
        self._busy = False
        self.setIconSize(QSize(25 if text else 18, 18))
        self._tint()

    def set_icon_name(self, ic):
        self._ic = ic
        self._tint()

    def _tint(self):
        if not self._ic:
            return
        pl = pal()
        col = pl["text"]
        if self.property("danger"):
            col = pl["danger"]
        elif self.property("primary") or self.isDefault():
            t = theme()
            col = pl["text"] if t.key == "minimal" else ("#1A1A1A" if style._lum(style.current_accent()) > 160 else "#FFFFFF")
        self.setIcon(icon(self._ic, col, gap=9 if self.text() else 0))

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.Type.StyleChange and not self._busy:
            self._busy = True
            self._tint()
            self._busy = False

    def showEvent(self, e):
        self._tint()
        super().showEvent(e)


# ------------------------------------------------------------------ page header
class Header(QWidget):
    """The band at the top of every window: title and a line under it, drawn in the theme's own way
    (Yaqut: mosques and vines, Firouzeh: an arch between lattices, Minimal: plain, wallpaper themes: a soft gradient)."""

    def __init__(self, title: str, sub: str = "", center=True, parent=None):
        super().__init__(parent)
        self._title, self._sub, self._center = title, sub, center
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(84)
        self.setMinimumWidth(400)                 # no window gets narrower than this
        self.lay = QHBoxLayout(self)
        self.lay.setContentsMargins(16, 0, 16, 8)
        self.lead = QHBoxLayout()
        self.tail = QHBoxLayout()
        self.lay.addLayout(self.lead)
        self.lay.addStretch(1)
        self.lay.addLayout(self.tail)

    def set_text(self, title: str, sub: str = ""):
        self._title, self._sub = title, sub
        self.setAccessibleName(title)
        self.update()

    def title(self):
        return self._title

    def _side(self, box) -> int:
        """Width taken by the buttons at one end."""
        n = 0
        for i in range(box.count()):
            w = box.itemAt(i).widget()
            if w is not None and w.isVisibleTo(self):
                n += w.width() + 8
        return n

    def paintEvent(self, _e):
        t, pl = theme(), pal()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = float(self.width()), float(self.height() - 8)
        base, col, text = QColor(pl["bg"]), line_color(), QColor(pl["text"])
        a, b = self._side(self.lead), self._side(self.tail)
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        left_used, right_used = (b, a) if rtl else (a, b)
        f = QFont(self.font())
        f.setPixelSize(20)
        f.setWeight(QFont.Weight.Bold)
        fs = QFont(self.font())
        fs.setPixelSize(13)
        tw = max(QFontMetrics(f).horizontalAdvance(self._title), QFontMetrics(fs).horizontalAdvance(self._sub))
        if t.ornate:
            p.fillRect(QRectF(0, 0, W, H), orn.mix(base, col, 0.07))
            orn.lattice(p, QRectF(0, 0, W, H), orn.alpha(col, 0.30 if t.key == "firouzeh" else 0.16), 0.8, 30)
            if t.key == "firouzeh" and self._center:
                aw = min(W - 2 * max(a, b) - 40, tw + 190)
                for grow, al, wd in ((8, 0.55, 1.0), (0, 1.0, 1.6)):
                    arch = orn.arch_path(QRectF(W / 2 - aw / 2 - grow, 5 - grow * .5, aw + 2 * grow, H + 10), H * .74, 0)
                    p.setPen(QPen(orn.alpha(col, al), wd))
                    p.setBrush(base)
                    p.drawPath(arch)
            elif t.key == "yaqut" and self._center:
                fill = orn.mix(base, col, 0.28)
                room = W / 2 - tw / 2 - 20
                if room - left_used - 16 > 90:
                    orn.skyline(p, left_used + 20, H, H * .92, col, fill)
                if room - right_used - 16 > 90:
                    orn.skyline(p, W - right_used - 20, H, H * .92, col, fill, flip=True)
            p.fillRect(QRectF(0, H, W, 8), base)
            p.setPen(QPen(col, 1.5))
            p.drawLine(QPointF(0, H), QPointF(W, H))
            p.setPen(QPen(orn.alpha(col, 0.5), 1.0))
            p.drawLine(QPointF(0, H + 4), QPointF(W, H + 4))
        elif themes.follows_wall(t.key):
            g = QLinearGradient(0, 0, W, H)
            g.setColorAt(0, orn.mix(base, QColor(*t.accent), 0.34))
            g.setColorAt(1, orn.mix(base, accent(), 0.20))
            p.fillRect(QRectF(0, 0, W, H), g)
            p.setPen(QPen(QColor(pl["cardline"]), 1))
            p.drawLine(QPointF(0, H), QPointF(W, H))
        # the title
        if self._center:
            side = max(a, b) + 14
            r = QRectF(side, 0, W - 2 * side, H)
            al = Qt.AlignmentFlag.AlignHCenter
        else:
            r = QRectF(left_used + 20, 0, W - left_used - right_used - 40, H)
            al = Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft
        al = al | Qt.AlignmentFlag.AlignVCenter
        fl = int(al | Qt.AlignmentFlag.AlignAbsolute) | int(Qt.TextFlag.TextSingleLine)
        p.setLayoutDirection(Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight)
        arch_dy = 7 if t.key == "firouzeh" and self._center else 0
        title = QFontMetrics(f).elidedText(self._title, Qt.TextElideMode.ElideRight, int(r.width()))
        p.setFont(f)
        p.setPen(col if t.ornate and t.dark else text)
        if self._sub:
            p.drawText(QRectF(r.left(), H / 2 - 28 + arch_dy, r.width(), 32), fl, title)
            p.setFont(fs)
            p.setPen(QColor(pl["sub"]))
            p.drawText(QRectF(r.left(), H / 2 + 3 + arch_dy, r.width(), 22), fl,
                       QFontMetrics(fs).elidedText(self._sub, Qt.TextElideMode.ElideRight, int(r.width())))
        else:
            p.drawText(r.adjusted(0, arch_dy, 0, arch_dy), fl, title)
        p.end()


class RoundButton(QPushButton):
    """A small square button with only an icon (back, previous, next)."""

    def __init__(self, ic, tip="", parent=None):
        super().__init__(parent)
        self.ic = ic
        self.setFixedSize(38, 38)
        self.setToolTip(tip)
        self.setAccessibleName(tip)
        self.setAutoDefault(False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIcon(icon(ic))                 # (for screen readers and tests; the drawing below follows the theme)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t, pl = theme(), pal()
        col = line_color() if t.ornate else QColor(pl["text"])
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        bg = QColor(pl["card"])
        if self.isDown():
            bg = QColor(pl["btnpress"])
        elif self.underMouse() or self.hasFocus():
            bg = orn.mix(bg, accent(), 0.18)
        p.setPen(QPen(QColor(pl["cardline"]), 1.2))
        p.setBrush(bg)
        p.drawRoundedRect(r, 11, 11)
        paint_icon(p, self.ic, r.adjusted(9, 9, -9, -9), col if self.isEnabled() else QColor(pl["dis"]), 2.0)
        p.end()


def page(dlg: QDialog, header: Header, margins=(18, 6, 18, 16), spacing=12) -> QVBoxLayout:
    """Put the header across the top of the window; returns the layout for the content below it."""
    outer = QVBoxLayout(dlg)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)
    outer.addWidget(header)
    lay = QVBoxLayout()
    lay.setContentsMargins(*margins)
    lay.setSpacing(spacing)
    outer.addLayout(lay, 1)
    dlg.header = header
    return lay


# ------------------------------------------------------------------ cards
def paint_card(p: QPainter, r: QRectF, hover=False, fill=None):
    """A card in the theme's own frame: cut corners with a double line (Yaqut), gold line (Firouzeh), quiet (others)."""
    t, pl = theme(), pal()
    col = line_color()
    bg = QColor(fill) if fill is not None else QColor(pl["card"])
    if hover:
        bg = orn.mix(bg, accent(), 0.12)
    p.setBrush(bg)
    if t.key == "yaqut":
        n = min(9.0, r.height() / 6)
        p.setPen(QPen(orn.alpha(col, 0.85), 1.2))
        p.drawPath(orn.notched_path(r, n))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(orn.alpha(col, 0.32), 0.8))
        p.drawPath(orn.notched_path(r.adjusted(3, 3, -3, -3), n))
    elif t.key == "firouzeh":
        p.setPen(QPen(orn.alpha(col, 0.85), 1.2))
        p.drawRoundedRect(r, 11, 11)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(orn.alpha(col, 0.30), 0.8))
        p.drawRoundedRect(r.adjusted(3, 3, -3, -3), 8.5, 8.5)
    else:
        p.setPen(QPen(col, 1.0))
        p.drawRoundedRect(r, 14, 14)


class Card(QGroupBox):
    """A titled group: the title above, a themed card around the content (margins come from the style sheet)."""
    TOP = 28

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        top = self.TOP if self.title() else 1
        paint_card(p, QRectF(self.rect()).adjusted(1, top, -1, -1))
        if self.title():
            f = QFont(self.font())
            f.setPixelSize(14)
            f.setWeight(QFont.Weight.Bold)
            p.setFont(f)
            t = theme()
            p.setPen(line_color() if t.ornate and t.dark else QColor(pal()["text"]))
            rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
            r = QRectF(self.rect()).adjusted(8, 0, -8, 0)
            r.setHeight(top - 2)
            if t.ornate:                                # a small eight-pointed star before the title
                x = r.right() - 5 if rtl else r.left() + 5
                q = p.pen()
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(line_color())
                p.drawPath(orn.star_path(x, r.center().y(), 5.5, 8, 0.6))
                p.setPen(q)
                r.adjust(*((0, 0, -17, 0) if rtl else (17, 0, 0, 0)))
            p.setLayoutDirection(self.layoutDirection())
            p.drawText(r, int(Qt.AlignmentFlag.AlignLeading | Qt.AlignmentFlag.AlignVCenter), self.title())
        p.end()


class Badge(QWidget):
    """The icon of a settings row: a scalloped medallion (Yaqut), an eight-pointed star (Firouzeh), a coloured tile."""

    def __init__(self, ic, color, alt=False, size=42, parent=None):
        super().__init__(parent)
        self.ic, self.color, self.alt = ic, color, alt
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = theme()
        c, s = QRectF(self.rect()).center(), self.width() / 2.0 - 1.5
        k = 0.50
        if t.key == "yaqut":
            col = (QColor("#8A4048") if self.alt else QColor("#7A4A3C")) if t.dark else \
                (QColor("#C07C78") if self.alt else QColor("#BC9455"))
            p.setPen(QPen(line_color() if t.dark else orn.mix(col, orn.BLACK, .12), 1.2))
            p.setBrush(col)
            p.drawPath(orn.scallop_path(c.x(), c.y(), s * .97, 12, .09))
            p.setPen(QPen(QColor(255, 255, 255, 150), .8))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(orn.scallop_path(c.x(), c.y(), s * .82, 12, .09))
            k = 0.46
        elif t.key == "firouzeh":
            col = QColor(*t.teal) if self.alt else orn.mix(QColor(*t.gold), orn.BLACK, .08 if not t.dark else .30)
            p.setPen(QPen(orn.mix(QColor(*t.gold), orn.WHITE, .25), 1.2))
            p.setBrush(col)
            p.drawPath(orn.star_path(c.x(), c.y(), s, 8, .82))
            k = 0.48
        elif t.key == "minimal":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(self.color))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 11, 11)
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(orn.mix(accent(), QColor(*t.accent), 0.45 if self.alt else 0))
            p.drawEllipse(c, s, s)
        fg = QColor("#FFFFFF")
        if themes.follows_wall(t.key) and style._lum(orn.mix(accent(), QColor(*t.accent), 0.45 if self.alt else 0).name()) > 165:
            fg = QColor("#1A1A1A")
        w = self.width() * k
        paint_icon(p, self.ic, QRectF(c.x() - w / 2, c.y() - w / 2, w, w), fg, 2.0)
        p.end()


class PageRow(QPushButton):
    """One row of the settings list: badge, title, a line with the current choices, and an arrow."""

    def __init__(self, title, sub, ic, color, alt=False, parent=None):
        super().__init__(parent)
        self.setAutoDefault(False)
        self.setAccessibleName(title)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(66)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.place = "only"                       # first | middle | last | only: neighbours in a joined group
        self.current = False                      # the open page, while the list stands beside it
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 8, 16, 8)
        lay.setSpacing(13)
        lay.addWidget(Badge(ic, color, alt))
        col = QVBoxLayout()
        col.setSpacing(0)
        self.t = QLabel(title)
        self.t.setStyleSheet("font-size: 14px; font-weight: 700;")
        self.s = QLabel(sub)
        self.s.setProperty("hint", True)
        self.s.setStyleSheet("font-size: 12px;")
        for w in (self.t, self.s):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            w.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        col.addStretch(1)
        col.addWidget(self.t)
        col.addWidget(self.s)
        col.addStretch(1)
        lay.addLayout(col, 1)
        lay.addSpacing(18)

    def sizeHint(self):
        return QSize(260, 66)

    def set_sub(self, text):
        self.s.setText(text)
        self.setToolTip(text)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t, pl = theme(), pal()
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        hov = self.underMouse() or self.hasFocus() or self.current
        if t.ornate:
            paint_card(p, r, hov)
        else:                                      # joined rows: only the outer corners are round
            q = QRectF(self.rect()).adjusted(1, 1, -1, -1)
            if self.place in ("middle", "last"):
                q.setTop(-20)
            if self.place in ("first", "middle"):
                q.setBottom(self.height() + 20)
            p.setClipRect(self.rect())
            paint_card(p, q)
            if hov:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(orn.alpha(accent(), 0.13))
                p.drawRoundedRect(r.adjusted(5, 4, -5, -4), 10, 10)
            if self.place in ("first", "middle"):
                p.setPen(QPen(QColor(pl["cardline"]), 1))
                p.drawLine(QPointF(18, self.height() - .5), QPointF(self.width() - 18, self.height() - .5))
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        s = 18
        x = 16 if rtl else self.width() - 16 - s
        paint_icon(p, "left" if rtl else "right", QRectF(x, self.height() / 2 - s / 2, s, s),
                   line_color() if t.ornate else QColor(pl["sub"]), 2.0)
        p.end()


class RowGroup(QWidget):
    """Rows that stand together: joined in the plain themes, separate cards in Yaqut and Firouzeh."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.rows = []
        self._gap()

    def add(self, row):
        self.lay.addWidget(row)
        self.rows.append(row)
        n = len(self.rows)
        for i, r in enumerate(self.rows):
            r.place = "only" if n == 1 else "first" if i == 0 else "last" if i == n - 1 else "middle"

    def _gap(self):
        self.lay.setSpacing(8 if theme().ornate else 0)

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.Type.StyleChange:
            self._gap()


# ------------------------------------------------------------------ switches and chips
class Switch(QCheckBox):
    """A check box drawn as an on / off switch; the text wraps when the window is narrow."""
    SW, SH = 42, 24

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        sp = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        fl = int(Qt.TextFlag.TextWordWrap)
        r = QFontMetrics(self.font()).boundingRect(QRect(0, 0, max(60, w - self.SW - 18), 2000), fl, self.text())
        return max(34, r.height() + 12)

    def sizeHint(self):
        w = min(420, QFontMetrics(self.font()).horizontalAdvance(self.text()) + self.SW + 24)
        return QSize(w, self.heightForWidth(w))

    def minimumSizeHint(self):
        return QSize(170, 34)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pl = pal()
        on, en = self.isChecked(), self.isEnabled()
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        W, H = self.width(), self.height()
        sr = QRectF(2 if rtl else W - self.SW - 2, H / 2 - self.SH / 2, self.SW, self.SH)
        track = accent() if on else QColor(pl["groove"])
        if self.underMouse() and en:
            track = orn.mix(track, QColor(pl["text"]), 0.12)
        p.setOpacity(1.0 if en else 0.45)
        p.setPen(QPen(accent(), 2) if self.hasFocus() else Qt.PenStyle.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(sr, self.SH / 2, self.SH / 2)
        k = self.SH - 7
        at_end = on != rtl                          # the knob moves towards the reading end when on
        x = sr.right() - k - 3.5 if at_end else sr.left() + 3.5
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(x, sr.top() + 3.5, k, k))
        p.setPen(QColor(pl["text"]))
        p.setFont(self.font())
        tr_ = QRectF(self.SW + 14, 0, W - self.SW - 16, H) if rtl else QRectF(2, 0, W - self.SW - 16, H)
        p.setLayoutDirection(self.layoutDirection())
        p.drawText(tr_, int(Qt.AlignmentFlag.AlignLeading | Qt.AlignmentFlag.AlignVCenter) | int(Qt.TextFlag.TextWordWrap),
                   self.text())
        p.end()

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)


class FlowLayout(QLayout):
    """Items side by side, wrapping to the next line when the width runs out (right-to-left aware)."""

    def __init__(self, parent=None, gap=8):
        super().__init__(parent)
        self._items, self._gap_ = [], gap
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, it):
        self._items.append(it)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._do(QRect(0, 0, w, 0), False)

    def setGeometry(self, r):
        super().setGeometry(r)
        self._do(r, True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        return s

    def _do(self, r, place):
        x, y, line = 0, 0, 0
        w = self.parentWidget()
        rtl = w is not None and w.layoutDirection() == Qt.LayoutDirection.RightToLeft
        for it in self._items:
            if it.widget() is not None and it.widget().isHidden():
                continue
            h = it.sizeHint()
            if x and x + h.width() > r.width():
                x, y, line = 0, y + line + self._gap_, 0
            if place:
                px = r.right() + 1 - x - h.width() if rtl else r.left() + x
                it.setGeometry(QRect(px, r.top() + y, h.width(), h.height()))
            x += h.width() + self._gap_
            line = max(line, h.height())
        return y + line


class Chips(QWidget):
    """The choices of a (hidden) combo box as a row of buttons. The combo stays the one that holds the value."""

    def __init__(self, combo, icons=(), parent=None):
        super().__init__(parent)
        self.combo = combo
        combo.setParent(self)
        combo.hide()
        lay = FlowLayout(self, 7)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = []
        for i in range(combo.count()):
            b = ThemedButton(combo.itemText(i), icons[i] if i < len(icons) else "")
            b.setCheckable(True)
            b.setAutoDefault(False)
            b.setProperty("chip", True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=i: combo.setCurrentIndex(k))
            self.group.addButton(b)
            lay.addWidget(b)
            self.buttons.append(b)
        sp = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)
        combo.currentIndexChanged.connect(self.sync)
        self.sync()

    def sync(self, *_):
        i = self.combo.currentIndex()
        if 0 <= i < len(self.buttons):
            self.buttons[i].setChecked(True)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self.layout().heightForWidth(w)

    def sizeHint(self):
        w = self.width() if self.width() > 120 else 420
        return QSize(260, self.heightForWidth(w))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        h = self.heightForWidth(self.width())
        if self.minimumHeight() != h:
            self.setMinimumHeight(h)


class ColorDot(QPushButton):
    """A round colour choice with a check mark on the chosen one."""

    def __init__(self, color, tip="", parent=None):
        super().__init__(parent)
        self.color = color
        self.setCheckable(True)
        self.setAutoDefault(False)
        self.setFixedSize(34, 34)
        self.setToolTip(tip)
        self.setAccessibleName(tip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c, col = QRectF(self.rect()).center(), QColor(self.color)
        on = self.isChecked()
        if on or self.underMouse() or self.hasFocus():
            p.setPen(QPen(orn.alpha(col, 1.0 if on else 0.5), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, 15.5, 15.5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawEllipse(c, 12, 12)
        if on:
            paint_icon(p, "check", QRectF(c.x() - 7, c.y() - 7, 14, 14), QColor("#FFFFFF"), 3)
        p.end()


# ------------------------------------------------------------------ theme picker
def paint_theme_tile(p: QPainter, r: QRectF, key: str, dark: bool):
    """A tiny calendar in the colours and shapes of a theme."""
    t = themes.resolve(key, "dark" if dark else "light")
    path = QPainterPath()
    path.addRoundedRect(r, 9, 9)
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    base, col = QColor(*t.base), QColor(*(t.gold if t.ornate else t.accent))
    if t.glass:
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, orn.mix(base, QColor(*t.accent), .65)); g.setColorAt(.5, base)
        g.setColorAt(1, orn.mix(base, QColor(*t.accent), .40))
        p.setBrush(g)
    else:
        p.setBrush(base)
    p.drawPath(path)
    p.setClipPath(path)
    cx = r.center().x()
    if t.ornate:
        head = QRectF(r.left() + 5, r.top() + 5, r.width() - 10, 25)
        orn.lattice(p, head, orn.alpha(col, .7), .7, 11)
        a = orn.arch_path(QRectF(cx - 22, head.top(), 44, 26), 19, 0)
        p.setPen(QPen(col, 1.1))
        p.setBrush(QColor("#A9B3D0") if key == "yaqut" and not dark else base)
        p.drawPath(a)
        p.setBrush(base)
        if key == "yaqut":
            p.drawPath(orn.arch_path(QRectF(cx - 18, head.top() + 4, 36, 22), 16, 0))
        orn.crescent(p, cx, head.top() + 17, 4, col, col, thin=False)
        p.setPen(QPen(col, 1))
        p.drawLine(QPointF(head.left(), head.bottom()), QPointF(head.right(), head.bottom()))
    else:
        orn.moon_line(p, cx, r.top() + 17, 8, col, 1.2)
    p.setPen(Qt.PenStyle.NoPen)
    cw = (r.width() - 14) / 7
    for i in range(3):
        for k in range(7):
            x, y = r.left() + 7 + (k + .5) * cw, r.top() + 41 + i * 11
            if (i, k) == (1, 2):
                p.setBrush(col)
                p.drawRoundedRect(QRectF(x - 5, y - 5, 10, 10), 3, 3)
            else:
                p.setBrush(orn.alpha(QColor(*(t.holiday if k == 0 else t.text)), .55))
                p.drawEllipse(QPointF(x, y), 1.8, 1.8)
    p.restore()


class ThemePicker(QWidget):
    """The five themes as little pictures, bound to the (hidden) theme combo box."""

    def __init__(self, combo, parent=None):
        super().__init__(parent)
        self.combo = combo
        combo.setParent(self)
        combo.hide()
        lay = FlowLayout(self, 8)
        self.tiles = []
        for i in range(combo.count()):
            b = _ThemeTile(combo.itemData(i), combo.itemText(i))
            b.clicked.connect(lambda _=False, k=i: combo.setCurrentIndex(k))
            lay.addWidget(b)
            self.tiles.append(b)
        sp = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)
        combo.currentIndexChanged.connect(self.sync)
        self.sync()

    hasHeightForWidth = Chips.hasHeightForWidth
    heightForWidth = Chips.heightForWidth
    sizeHint = Chips.sizeHint
    resizeEvent = lambda self, e: self.setMinimumHeight(self.heightForWidth(self.width()))  # noqa: E731

    def sync(self, *_):
        for i, b in enumerate(self.tiles):
            b.setChecked(i == self.combo.currentIndex())


class _ThemeTile(QPushButton):
    def __init__(self, key, label, parent=None):
        super().__init__(parent)
        self.key, self.label = key, label
        self.setCheckable(True)
        self.setAutoDefault(False)
        self.setAccessibleName(label)
        self.setToolTip(label)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self):                           # (a fixed size would be undone by the style sheet's min-height)
        return QSize(91, 124)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pl = pal()
        r = QRectF(4, 4, self.width() - 8, 76)
        paint_theme_tile(p, r, self.key, theme().dark)
        on = self.isChecked()
        hot = self.underMouse() or self.hasFocus()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(accent() if on or hot else QColor(pl["cardline"]), 2.6 if on else 1.4))
        p.drawRoundedRect(r.adjusted(-1.5, -1.5, 1.5, 1.5), 10, 10)
        if on:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(accent())
            c = QPointF(r.right() - 7, r.top() + 7)
            p.drawEllipse(c, 9, 9)
            paint_icon(p, "check", QRectF(c.x() - 6, c.y() - 6, 12, 12), QColor("#FFFFFF"), 3.2)
        f = QFont(self.font())
        f.setPixelSize(12)
        f.setBold(on)
        p.setFont(f)
        p.setPen(QColor(pl["text"]))
        p.setLayoutDirection(self.layoutDirection())
        p.drawText(QRectF(0, 84, self.width(), 38), int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
                   | int(Qt.TextFlag.TextWordWrap), self.label)
        p.end()


# ------------------------------------------------------------------ the right-click menu
class _MenuHead(QWidget):
    """Top of the menu: the moon badge, today's date, and the other calendars' dates."""

    def __init__(self, lines, parent=None):
        super().__init__(parent)
        self.lines = lines                       # function -> (title, sub)
        self.setFixedHeight(66)
        self.setMinimumWidth(300)

    def sizeHint(self):
        return QSize(300, 66)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t, pl = theme(), pal()
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        W, H = self.width(), self.height()
        col = line_color() if t.ornate else accent()
        r = QRectF(3, 2, W - 6, H - 8)
        path = QPainterPath()
        path.addRoundedRect(r, 11, 11)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(orn.mix(QColor(pl["menu"]), col, 0.13))
        p.drawPath(path)
        if t.ornate:
            p.setClipPath(path)
            half = QRectF(r.left(), r.top(), r.width() * .55, r.height()) if rtl else \
                QRectF(r.right() - r.width() * .55, r.top(), r.width() * .55, r.height())
            orn.lattice(p, half, orn.alpha(col, .5), .8, 22, fade="right" if rtl else "left")
            p.setClipping(False)
            p.setPen(QPen(orn.alpha(col, .8), 1.1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
        cx = r.right() - 30 if rtl else r.left() + 30
        cy = r.center().y()
        if t.key == "yaqut":
            orn.rosette(p, cx, cy, 21, col, orn.mix(QColor(pl["menu"]), col, .4), QColor(pl["card"]), False)
        else:
            p.setPen(QPen(col, 1.4))
            p.setBrush(QColor(pl["card"]))
            p.drawEllipse(QPointF(cx, cy), 20, 20)
        orn.moon_line(p, cx - 1, cy, 10, col, 1.4, col if t.ornate else None)
        title, sub = self.lines()
        tr_ = QRectF(r.left() + 10, r.top(), r.width() - 70, r.height())
        if not rtl:
            tr_.translate(50, 0)
        al = int(Qt.AlignmentFlag.AlignLeading | Qt.AlignmentFlag.AlignVCenter) | int(Qt.TextFlag.TextSingleLine)
        p.setLayoutDirection(self.layoutDirection())
        f = QFont(self.font())
        f.setPixelSize(15)
        f.setWeight(QFont.Weight.Bold)
        p.setFont(f)
        p.setPen(QColor(pl["text"]))
        p.drawText(QRectF(tr_.left(), cy - 24, tr_.width(), 26), al, title)
        f.setPixelSize(11)
        f.setWeight(QFont.Weight.Normal)
        p.setFont(f)
        p.setPen(QColor(pl["sub"]))
        p.drawText(QRectF(tr_.left(), cy + 1, tr_.width(), 20), al, sub)
        p.end()


class _MenuThemes(QWidget):
    """Quick choice in the menu: the five themes and light / automatic / dark."""
    picked = Signal(str)
    mode = Signal(str)

    def __init__(self, ss, parent=None):
        super().__init__(parent)
        self.ss = ss
        self.setFixedHeight(46)
        self.setMinimumWidth(300)
        self.setMouseTracking(True)
        self._hot = None

    def sizeHint(self):
        return QSize(300, 46)

    def _spots(self):
        """[(kind, key, rect)] from the reading start."""
        rtl = self.layoutDirection() == Qt.LayoutDirection.RightToLeft
        out, x = [], 12.0
        for k in themes.THEMES:
            out.append(("theme", k, QRectF(x, 8, 28, 28)))
            x += 32
        x = self.width() - 12 - 3 * 32 + 2
        for k in ("light", "auto", "dark"):
            out.append(("mode", k, QRectF(x, 7, 30, 30)))
            x += 32
        if rtl:
            out = [(a, b, QRectF(self.width() - r.right(), r.top(), r.width(), r.height())) for a, b, r in out]
        return out

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pl, s = pal(), self.ss.data
        for kind, key, r in self._spots():
            hot = self._hot == (kind, key)
            if kind == "theme":
                on = s.theme == key
                t = themes.resolve(key, "dark" if theme().dark else "light")
                a, b = QColor(*t.base), QColor(*(t.gold if t.ornate else t.accent))
                c = r.center()
                p.setPen(QPen(accent() if on or hot else QColor(pl["cardline"]), 2.4 if on else 1.2))
                p.setBrush(a)
                p.drawEllipse(c, 12.5, 12.5)
                p.setPen(Qt.PenStyle.NoPen)
                if key == "yaqut":
                    p.setBrush(b)
                    p.drawPath(orn.scallop_path(c.x(), c.y(), 8, 10, .12))
                elif key == "firouzeh":
                    p.setBrush(QColor(*t.teal))
                    p.drawPath(orn.star_path(c.x(), c.y(), 8.5, 8, .75))
                elif key == "minimal":
                    orn.moon_line(p, c.x() - .5, c.y(), 6.5, b, 1.3)
                else:
                    p.setBrush(b)
                    if t.glass:
                        p.setOpacity(.55)
                        p.drawEllipse(QPointF(c.x() - 2.5, c.y()), 6, 6)
                        p.drawEllipse(QPointF(c.x() + 2.5, c.y()), 6, 6)
                        p.setOpacity(1)
                    else:
                        p.drawEllipse(c, 7.5, 7.5)
            else:
                on = getattr(s, "theme_mode", "auto") == key
                if on or hot:
                    p.setPen(QPen(accent(), 1.3) if on else Qt.PenStyle.NoPen)
                    p.setBrush(orn.alpha(accent(), .22))
                    p.drawRoundedRect(r, 9, 9)
                paint_icon(p, {"light": "sun", "dark": "moon", "auto": "auto"}[key], r.adjusted(6, 6, -6, -6),
                           QColor(pl["text"]), 1.9)
        p.end()

    def _at(self, pos):
        for kind, key, r in self._spots():
            if r.contains(pos):
                return kind, key
        return None

    def mouseMoveEvent(self, e):
        h = self._at(e.position())
        if h != self._hot:
            self._hot = h
            tips = {"light": tr("همیشه روشن", "Always light"), "dark": tr("همیشه تیره", "Always dark"),
                    "auto": tr("خودکار با طلوع و غروب", "Automatic by sunrise and sunset")}
            tip = "" if h is None else tips.get(h[1], "")
            if h and h[0] == "theme":
                th = themes.THEMES[h[1]]
                tip = tr(th.label, th.label_en)
            self.setToolTip(tip)
            self.setCursor(Qt.CursorShape.PointingHandCursor if h else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, _e):
        self._hot = None
        self.update()

    def mousePressEvent(self, e):
        e.accept()

    def mouseReleaseEvent(self, e):
        h = self._at(e.position())
        if h:
            (self.picked if h[0] == "theme" else self.mode).emit(h[1])
            self.update()


class ThemedMenu(QMenu):
    """The calendar's right-click (and tray) menu in the theme's look. Icons and colours are renewed on every opening."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("mawaqitMenu")
        self.setLayoutDirection(layout_dir())
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._icons = []
        self.aboutToShow.connect(self.retint)

    def add(self, text, fn, ic, danger=False):
        a = QAction(text, self)
        a.triggered.connect(fn)
        self.addAction(a)
        self._icons.append((a, ic, danger))
        a.setIcon(icon(ic, pal()["danger"] if danger else (line_color().name() if theme().ornate else None)))
        return a

    def add_widget(self, w):
        w.setLayoutDirection(self.layoutDirection())
        a = QWidgetAction(self)
        a.setDefaultWidget(w)
        self.addAction(a)
        return a

    def retint(self):
        for a, ic, danger in self._icons:
            a.setIcon(icon(ic, pal()["danger"] if danger else (line_color().name() if theme().ornate else None)))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t, pl = theme(), pal()
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        col = line_color()
        p.setPen(QPen(col, 1.3))
        p.setBrush(QColor(pl["menu"]))
        p.drawRoundedRect(r, 14, 14)
        if t.ornate:
            p.setPen(QPen(orn.alpha(col, .4), .8))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(3, 3, -3, -3), 11, 11)
        p.end()
        super().paintEvent(e)
