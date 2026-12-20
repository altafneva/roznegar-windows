"""Drawing helpers for the gold "Mawaqit" design (1.4): girih lattice, medallion with crescent, gold frames,
prayer glyphs. Same shapes as the Android app's Art.kt."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)


def alpha(c: QColor, a: float) -> QColor:
    q = QColor(c)
    q.setAlphaF(max(0.0, min(1.0, c.alphaF() * a)))
    return q


def mix(a: QColor, b: QColor, t: float) -> QColor:
    return QColor(round(a.red() + (b.red() - a.red()) * t), round(a.green() + (b.green() - a.green()) * t),
                  round(a.blue() + (b.blue() - a.blue()) * t), round(a.alpha() + (b.alpha() - a.alpha()) * t))


WHITE, BLACK = QColor(255, 255, 255), QColor(0, 0, 0)


def star_path(cx, cy, r, points=8, inner=0.62) -> QPainterPath:
    p = QPainterPath()
    for k in range(points * 2):
        ang = math.pi / points * k - math.pi / 2
        rr = r if k % 2 == 0 else r * inner
        x, y = cx + rr * math.cos(ang), cy + rr * math.sin(ang)
        if k == 0:
            p.moveTo(x, y)
        else:
            p.lineTo(x, y)
    p.closeSubpath()
    return p


_tiles = {}


def _tile(color: QColor, stroke: float, cell: float, dpr: float) -> QPixmap:
    """One repeat of the lattice (8-point star with crosses between), as a pixmap brush."""
    key = (color.rgba(), round(stroke * 10), round(cell), round(dpr * 100))
    pm = _tiles.get(key)
    if pm is not None:
        return pm
    n = max(1, round(cell * dpr))
    pm = QPixmap(n, n)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    q = QPainter(pm)
    q.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    q.setPen(QPen(color, stroke))
    q.setBrush(Qt.BrushStyle.NoBrush)
    sr = cell * 0.30
    for ox in (0, cell):
        for oy in (0, cell):
            q.drawPath(star_path(ox, oy, sr))
            q.drawEllipse(QPointF(ox, oy), sr * 0.38, sr * 0.38)
    m = cell / 2
    d = sr * 0.7071
    for (x0, y0, sx, sy) in ((0, 0, 1, 1), (cell, 0, -1, 1), (0, cell, 1, -1), (cell, cell, -1, -1)):
        q.drawLine(QPointF(x0 + sx * d, y0 + sy * d), QPointF(m - sx * cell * 0.12, m - sy * cell * 0.12))
    dia = QPainterPath()
    dia.moveTo(m, m - cell * 0.2); dia.lineTo(m + cell * 0.2, m); dia.lineTo(m, m + cell * 0.2); dia.lineTo(m - cell * 0.2, m)
    dia.closeSubpath()
    q.drawPath(dia)
    for o in (0, cell):
        q.drawLine(QPointF(sr, o), QPointF(cell - sr, o))
        q.drawLine(QPointF(o, sr), QPointF(o, cell - sr))
    q.end()
    if len(_tiles) > 24:
        _tiles.clear()
    _tiles[key] = pm
    return pm


def lattice(p: QPainter, r: QRectF, color: QColor, stroke=0.8, cell=34.0, fade=None):
    """Fill r with the lattice. fade: None | 'down' | 'up' | 'left' | 'right' | 'center' (the pattern fades out
    towards that side)."""
    if r.width() <= 0 or r.height() <= 0:
        return
    dpr = p.device().devicePixelRatioF() if p.device() is not None else 1.0
    tile = _tile(color, stroke, cell, dpr)
    layer = QPixmap(max(1, math.ceil(r.width() * dpr)), max(1, math.ceil(r.height() * dpr)))
    layer.setDevicePixelRatio(dpr)
    layer.fill(Qt.GlobalColor.transparent)
    q = QPainter(layer)
    br = QBrush(tile)
    q.setBrushOrigin(QPointF(-(r.left() % cell), -(r.top() % cell)))
    q.fillRect(QRectF(0, 0, r.width(), r.height()), br)
    if fade:
        w, h = r.width(), r.height()
        g = {"down": QLinearGradient(0, 0, 0, h), "up": QLinearGradient(0, h, 0, 0),
             "right": QLinearGradient(0, 0, w, 0), "left": QLinearGradient(w, 0, 0, 0)}.get(fade)
        if fade == "center":
            g = QLinearGradient(0, 0, w, 0)
            g.setColorAt(0, QColor(0, 0, 0, 255)); g.setColorAt(0.5, QColor(0, 0, 0, 0)); g.setColorAt(1, QColor(0, 0, 0, 255))
        else:
            g.setColorAt(0, QColor(0, 0, 0, 255)); g.setColorAt(1, QColor(0, 0, 0, 0))
        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        q.fillRect(QRectF(0, 0, w, h), QBrush(g))
    q.end()
    p.drawPixmap(r.topLeft(), layer)


def crescent(p: QPainter, cx, cy, r, color: QColor, shine: QColor, thin=True):
    outer = QPainterPath()
    outer.addEllipse(QPointF(cx, cy), r, r)
    cut = QPainterPath()
    if thin:
        cut.addEllipse(QPointF(cx + r * 0.20, cy - r * 0.10), r * 0.93, r * 0.93)
    else:
        cut.addEllipse(QPointF(cx + r * 0.42, cy - r * 0.22), r * 0.86, r * 0.86)
    g = QLinearGradient(cx - r, cy - r, cx + r, cy + r)
    g.setColorAt(0, shine); g.setColorAt(1, color)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawPath(outer.subtracted(cut))


def star(p: QPainter, cx, cy, r, color: QColor, points=5):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawPath(star_path(cx, cy, r, points, 0.45))


def medallion(p: QPainter, cx, cy, r, gold: QColor, inner: QColor, dark: bool):
    """The round gold day badge with a thin crescent (the number goes on top)."""
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    g = QRadialGradient(cx, cy, r * 1.3)
    g.setColorAt(0.6, alpha(gold, 0.38 if dark else 0.30)); g.setColorAt(1, alpha(gold, 0))
    p.setBrush(QBrush(g))
    p.drawEllipse(QPointF(cx, cy), r * 1.3, r * 1.3)
    ring = QLinearGradient(cx - r, cy - r, cx + r, cy + r)
    ring.setColorAt(0, mix(gold, WHITE, 0.45)); ring.setColorAt(0.5, gold); ring.setColorAt(1, mix(gold, BLACK, 0.25))
    p.setBrush(QBrush(ring))
    p.drawEllipse(QPointF(cx, cy), r, r)
    fill = QRadialGradient(cx - r * 0.2, cy - r * 0.3, r)
    fill.setColorAt(0, mix(inner, WHITE, 0.10 if dark else 0.5)); fill.setColorAt(1, inner)
    p.setBrush(QBrush(fill))
    p.drawEllipse(QPointF(cx, cy), r * 0.86, r * 0.86)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(alpha(gold, 0.55), max(0.8, r * 0.02)))
    p.drawEllipse(QPointF(cx, cy), r * 0.80, r * 0.80)
    if dark:
        crescent(p, cx, cy, r * 0.74, alpha(gold, 0.9), mix(gold, WHITE, 0.5))
    else:
        crescent(p, cx, cy, r * 0.74, mix(gold, BLACK, 0.12), mix(gold, WHITE, 0.2))
    star(p, cx + r * 0.46, cy - r * 0.48, r * 0.11, mix(gold, WHITE, 0.35))
    p.restore()


def gold_line(p: QPainter, x1, x2, y, gold: QColor, width=1.2, dot=True):
    """A gold divider that fades out at both ends, with a small dot in the middle."""
    g = QLinearGradient(x1, y, x2, y)
    g.setColorAt(0, alpha(gold, 0)); g.setColorAt(0.5, alpha(gold, 0.85)); g.setColorAt(1, alpha(gold, 0))
    p.setPen(QPen(QBrush(g), width))
    p.drawLine(QPointF(x1, y), QPointF(x2, y))
    if dot:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(gold)
        m = (x1 + x2) / 2
        p.drawEllipse(QPointF(m, y), 2.6, 2.6)
        p.setBrush(alpha(gold, 0.6))
        p.drawEllipse(QPointF(m - 9, y), 1.5, 1.5)
        p.drawEllipse(QPointF(m + 9, y), 1.5, 1.5)


def ornate_card(p: QPainter, r: QRectF, radius: float, fill: QColor, gold: QColor, dark: bool, corners=True):
    """A card with a thin gold border and faint lattice in two corners (like the design's cards)."""
    path = QPainterPath()
    path.addRoundedRect(r, radius, radius)
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(fill)
    p.drawPath(path)
    if corners and r.width() > 120:
        p.setClipPath(path)
        c = min(78.0, r.height() * 0.9)
        col = alpha(gold, 0.30 if dark else 0.38)
        lattice(p, QRectF(r.right() - c, r.top(), c, c), col, 0.7, 26, fade="left")
        lattice(p, QRectF(r.left(), r.bottom() - c, c, c), col, 0.7, 26, fade="right")
        p.setClipping(False)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(alpha(gold, 0.75 if dark else 0.65), 1.2))
    p.drawPath(path)
    p.restore()


def arrow_button(p: QPainter, c: QPointF, r: float, gold: QColor, fill: QColor, direction: int, hover=False):
    """Gold-ringed round month arrow. direction: +1 points right, -1 points left."""
    p.save()
    p.setPen(QPen(gold, 1.5))
    p.setBrush(mix(fill, gold, 0.25) if hover else fill)
    p.drawEllipse(c, r, r)
    path = QPainterPath()
    path.moveTo(c.x() - 3 * direction, c.y() - 6.5)
    path.lineTo(c.x() + 3.5 * direction, c.y())
    path.lineTo(c.x() - 3 * direction, c.y() + 6.5)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(gold, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPath(path)
    p.restore()


def prayer_glyph(p: QPainter, key: str, cx, cy, s, gold: QColor, sun: QColor):
    """Small icon of a prayer time: crescent for the night ones, sun for the day, half sun at sunrise/sunset."""
    p.save()
    if key in ("isha", "midnight", "maghrib"):
        crescent(p, cx, cy, s * 0.42, gold, mix(gold, WHITE, 0.4), thin=False)
        star(p, cx + s * 0.40, cy - s * 0.34, s * 0.10, gold)
    else:
        half = key in ("fajr", "sunrise", "sunset")
        rr = s * 0.24
        y = cy + (s * 0.12 if half else 0)
        p.setPen(QPen(sun, max(1.0, s * 0.07), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for k in range(9 if half else 8):
            a = (math.pi / 8 * k + math.pi) if half else (math.pi / 4 * k)
            p.drawLine(QPointF(cx + math.cos(a) * rr * 1.45, y + math.sin(a) * rr * 1.45),
                       QPointF(cx + math.cos(a) * rr * 1.95, y + math.sin(a) * rr * 1.95))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(sun)
        if half:
            p.drawChord(QRectF(cx - rr, y - rr, rr * 2, rr * 2), 0, 180 * 16)
            p.setPen(QPen(sun, max(1.0, s * 0.07)))
            p.drawLine(QPointF(cx - s * 0.45, y + 0.5), QPointF(cx + s * 0.45, y + 0.5))
        else:
            p.drawEllipse(QPointF(cx, y), rr, rr)
    p.restore()
