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
    key = (color.rgba(), stroke, cell, dpr, round(r.width(), 2), round(r.height(), 2), round(r.left() % cell, 2),
           round(r.top() % cell, 2), fade)
    layer = _lattices.get(key)
    if layer is None:
        layer = _lattice_picture(r, color, stroke, cell, fade, dpr)
        if len(_lattices) >= 16:                 # (a month uses a handful; old themes and sizes are dropped)
            _lattices.pop(next(iter(_lattices)))
        _lattices[key] = layer
    p.drawPixmap(r.topLeft(), layer)


_lattices = {}


def _lattice_picture(r, color, stroke, cell, fade, dpr) -> QPixmap:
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
    return layer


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


# ------------------------------------------------------------------ 1.6: the shapes of Altaf's final theme pictures
# (mihrab arches, scalloped rosette, arabesque corners, mosque silhouettes, notched card frames)
def _foil(path: QPainterPath, x0, y0, w, h, right=False):
    """Append half a multifoil arch, from the spring point to the apex (left half), or apex to spring (right half).
    (x0, y0) = left end of the half's box, w = half width, h = arch height."""
    pts = [((0, .80), (.05, .68), (.17, .64)), ((.17, .46), (.30, .33), (.47, .30)), ((.52, .17), (.82, .17), (1, 0))]
    if not right:
        for a, b, c in pts:
            path.cubicTo(x0 + a[0] * w, y0 + a[1] * h, x0 + b[0] * w, y0 + b[1] * h, x0 + c[0] * w, y0 + c[1] * h)
        return
    seq = [(0, 1)] + [q for t in pts for q in t]
    seq.reverse()
    for i in range(1, len(seq), 3):
        (a, b, c) = seq[i:i + 3]
        path.cubicTo(x0 + (2 - a[0]) * w, y0 + a[1] * h, x0 + (2 - b[0]) * w, y0 + b[1] * h,
                     x0 + (2 - c[0]) * w, y0 + c[1] * h)


def arch_path(r: QRectF, rise: float, radius=6.0) -> QPainterPath:
    """A mihrab arch filling r: straight sides, round lower corners, a multifoil top of height `rise`."""
    rad = min(radius, r.width() / 4, max(0.0, r.height() - rise) / 2)
    p = QPainterPath()
    p.moveTo(r.left() + rad, r.bottom())
    p.quadTo(r.left(), r.bottom(), r.left(), r.bottom() - rad)
    p.lineTo(r.left(), r.top() + rise)
    _foil(p, r.left(), r.top(), r.width() / 2, rise)
    _foil(p, r.left(), r.top(), r.width() / 2, rise, right=True)
    p.lineTo(r.right(), r.bottom() - rad)
    p.quadTo(r.right(), r.bottom(), r.right() - rad, r.bottom())
    p.closeSubpath()
    return p


def notched_path(r: QRectF, n: float) -> QPainterPath:
    """A rectangle whose corners are cut inwards by quarter circles (the card frames of the Yaqut pages)."""
    p = QPainterPath()
    p.moveTo(r.left() + n, r.top())
    p.lineTo(r.right() - n, r.top())
    p.arcTo(QRectF(r.right() - n, r.top() - n, 2 * n, 2 * n), 180, 90)
    p.lineTo(r.right(), r.bottom() - n)
    p.arcTo(QRectF(r.right() - n, r.bottom() - n, 2 * n, 2 * n), 90, 90)
    p.lineTo(r.left() + n, r.bottom())
    p.arcTo(QRectF(r.left() - n, r.bottom() - n, 2 * n, 2 * n), 0, 90)
    p.lineTo(r.left(), r.top() + n)
    p.arcTo(QRectF(r.left() - n, r.top() - n, 2 * n, 2 * n), 270, 90)
    p.closeSubpath()
    return p


def scallop_path(cx, cy, r, n=16, depth=0.07) -> QPainterPath:
    """A flower-edged circle with n petals."""
    p = QPainterPath()
    ri = r * (1 - depth)
    for k in range(n + 1):
        a = 2 * math.pi * k / n - math.pi / 2
        x, y = cx + ri * math.cos(a), cy + ri * math.sin(a)
        if k == 0:
            p.moveTo(x, y)
        else:
            am = a - math.pi / n
            rc = r * (1 + depth * 0.9)
            p.quadTo(cx + rc * math.cos(am), cy + rc * math.sin(am), x, y)
    p.closeSubpath()
    return p


def rosette(p: QPainter, cx, cy, r, line: QColor, petal: QColor, inner: QColor, dark: bool):
    """The Yaqut day badge: a scalloped rosette around a plain dial with fine minute marks."""
    p.save()
    g = QRadialGradient(cx, cy + r * 0.06, r * 1.18)
    g.setColorAt(0.80, alpha(line, 0.40)); g.setColorAt(1, alpha(line, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(g))
    p.drawEllipse(QPointF(cx, cy + r * 0.05), r * 1.18, r * 1.18)
    p.setPen(QPen(line, 1.3))
    p.setBrush(petal)
    p.drawPath(scallop_path(cx, cy, r, 16, 0.075))
    p.setBrush(mix(petal, inner, 0.45))
    p.setPen(QPen(alpha(line, 0.8), 1.0))
    p.drawPath(scallop_path(cx, cy, r * 0.89, 16, 0.065))
    if dark:                                              # little petals inside the dark one, as in the picture
        p.setPen(QPen(alpha(line, 0.55), 0.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for k in range(16):
            a = 2 * math.pi * k / 16
            p.drawEllipse(QPointF(cx + r * 0.845 * math.cos(a), cy + r * 0.845 * math.sin(a)), r * 0.055, r * 0.055)
    p.setPen(QPen(line, 1.2))
    p.setBrush(inner)
    p.drawEllipse(QPointF(cx, cy), r * 0.76, r * 0.76)
    for k in range(60):
        a = 2 * math.pi * k / 60
        big = k % 5 == 0
        r1 = r * (0.655 if big else 0.685)
        p.setPen(QPen(alpha(line, 0.95 if big else 0.5), 1.1 if big else 0.7))
        p.drawLine(QPointF(cx + r1 * math.cos(a), cy + r1 * math.sin(a)),
                   QPointF(cx + r * 0.715 * math.cos(a), cy + r * 0.715 * math.sin(a)))
    p.restore()


def _curl(path: QPainterPath, x, y, r, a0, turns, sign):
    """A spiral that starts at (x, y) heading along a0 and rolls up; returns nothing, draws into path."""
    n = 26
    cx, cy = x - r * math.cos(a0 - sign * math.pi / 2), y - r * math.sin(a0 - sign * math.pi / 2)
    path.moveTo(x, y)
    for k in range(1, n + 1):
        t = k / n
        rr = r * (1 - 0.86 * t)
        a = a0 - sign * math.pi / 2 + sign * turns * 2 * math.pi * t
        path.lineTo(cx + rr * math.cos(a), cy + rr * math.sin(a))


def _leaf(path: QPainterPath, x, y, a, s):
    dx, dy = math.cos(a), math.sin(a)
    nx, ny = -dy, dx
    path.moveTo(x, y)
    path.quadTo(x + dx * s * .45 + nx * s * .38, y + dy * s * .45 + ny * s * .38, x + dx * s, y + dy * s)
    path.quadTo(x + dx * s * .45 - nx * s * .38, y + dy * s * .45 - ny * s * .38, x, y)


def arabesque(p: QPainter, x, y, size, color: QColor, flip_x=False, flip_y=False):
    """A scrolling vine that fills a corner. (x, y) is the corner; it grows right and down unless flipped."""
    p.save()
    p.translate(x, y)
    p.scale(-1 if flip_x else 1, -1 if flip_y else 1)
    k = size / 100.0
    p.scale(k, k)
    vine, leaves = QPainterPath(), QPainterPath()
    half_pi = math.pi / 2
    for swap in (False, True):                          # the same branch along the top and, mirrored, down the side
        v, lf = QPainterPath(), QPainterPath()
        v.moveTo(5, 5)
        v.cubicTo(26, 26, 40, 6, 58, 10)
        v.cubicTo(70, 13, 80, 5, 97, 5)
        _curl(v, 30, 16.5, 12, 0.1, 1.25, 1)
        _curl(v, 60, 10.5, 9, 0.2, 1.2, 1)
        _curl(v, 82, 7, 5.5, -0.1, 1.1, 1)
        for (lx, ly, la, ls) in ((20, 17, 1.0, 13), (44, 11, -0.9, 9), (50, 9, 0.9, 13), (74, 9, 0.8, 10),
                                 (70, 11, -0.7, 8), (92, 5, 0.5, 7), (36, 13, -1.0, 9)):
            _leaf(lf, lx, ly, la, ls)
        if swap:
            from PySide6.QtGui import QTransform
            m = QTransform(0, 1, 1, 0, 0, 0)
            v, lf = m.map(v), m.map(lf)
        vine.addPath(v)
        leaves.addPath(lf)
    _curl(vine, 24, 24, 9, half_pi / 2, 1.2, 1)
    _leaf(leaves, 26, 26, half_pi / 2, 16)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(color, 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPath(vine)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(alpha(color, 0.75))
    leaves.setFillRule(Qt.FillRule.WindingFill)
    p.drawPath(leaves)
    p.restore()


def dome(p: QPainter, cx, base, w, h, line: QColor, fill: QColor):
    """An onion dome on a small drum with arches; base = its ground line."""
    p.save()
    p.setPen(QPen(line, 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(fill)
    dh = h * 0.24
    p.drawRect(QRectF(cx - w * .46, base - dh, w * .92, dh))
    p.drawRect(QRectF(cx - w * .52, base - dh - h * .05, w * 1.04, h * .05))
    y0, top = base - dh - h * .05, base - h * .86
    d = QPainterPath()
    d.moveTo(cx - w * .36, y0)
    d.cubicTo(cx - w * .66, y0 - h * .22, cx - w * .34, top + h * .16, cx, top)
    d.cubicTo(cx + w * .34, top + h * .16, cx + w * .66, y0 - h * .22, cx + w * .36, y0)
    d.closeSubpath()
    p.drawPath(d)
    p.drawLine(QPointF(cx, top), QPointF(cx, base - h))
    p.setBrush(line)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(cx, base - h * .93), h * .022, h * .022)
    p.setBrush(alpha(line, 0.55))
    for i in range(3):
        aw = w * .15
        p.drawPath(arch_path(QRectF(cx - aw / 2 + (i - 1) * w * .27, base - dh * .80, aw, dh * .80), dh * .4, 0))
    p.restore()


def minaret(p: QPainter, cx, base, w, h, line: QColor, fill: QColor):
    p.save()
    p.setPen(QPen(line, 1.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(fill)
    p.drawRect(QRectF(cx - w * .30, base - h * .62, w * .60, h * .62))
    p.drawRect(QRectF(cx - w * .50, base - h * .66, w, h * .05))
    p.drawRect(QRectF(cx - w * .26, base - h * .79, w * .52, h * .13))
    p.drawRect(QRectF(cx - w * .40, base - h * .82, w * .80, h * .035))
    c = QPainterPath()
    y0, top = base - h * .82, base - h * .96
    c.moveTo(cx - w * .26, y0)
    c.cubicTo(cx - w * .5, y0 - h * .05, cx - w * .2, top + h * .03, cx, top)
    c.cubicTo(cx + w * .2, top + h * .03, cx + w * .5, y0 - h * .05, cx + w * .26, y0)
    c.closeSubpath()
    p.drawPath(c)
    p.drawLine(QPointF(cx, top), QPointF(cx, base - h))
    p.drawLine(QPointF(cx - w * .30, base - h * .36), QPointF(cx + w * .30, base - h * .36))
    p.restore()


def skyline(p: QPainter, x, base, h, line: QColor, fill: QColor, flip=False):
    """A minaret and a dome side by side (settings header, month panel). x = outer edge; it grows inwards."""
    s = -1 if flip else 1
    minaret(p, x + s * h * .16, base, h * .26, h, line, fill)
    dome(p, x + s * h * .70, base, h * .70, h * .70, line, fill)


def month_panel(p: QPainter, r: QRectF, strip: float, arch_w: float, line: QColor, fill: QColor, base: QColor,
                lat: QColor, radius: float, yaqut=None):
    """The framed month header of the final designs: a wide arch in the middle (month name), lattice in the spandrels,
    clear round corners for the moon and the gear, and the weekday strip underneath (`strip` high).
    yaqut = (band colour, dome colour) adds the coloured arch band and the domes of the Yaqut picture."""
    p.save()
    frame = QPainterPath()
    frame.addRoundedRect(r, radius, radius)
    top = QRectF(r.left(), r.top(), r.width(), r.height() - strip)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(fill)
    p.drawPath(frame)
    p.setClipPath(frame)
    cx = r.center().x()
    lattice(p, top, lat, 0.8, 24)
    # clear corners: a quarter of a foiled arch on both sides
    side = 58.0
    for sgn in (1, -1):
        edge = top.left() if sgn == 1 else top.right()
        c = QPainterPath()
        c.moveTo(edge, top.top())
        c.lineTo(edge + sgn * (side + 34), top.top())
        c.cubicTo(edge + sgn * (side + 16), top.top() + 6, edge + sgn * (side + 14), top.top() + 16,
                  edge + sgn * (side + 10), top.top() + 20)
        c.cubicTo(edge + sgn * (side - 2), top.top() + 24, edge + sgn * (side - 4), top.top() + 38,
                  edge + sgn * (side - 5), top.top() + 42)
        c.cubicTo(edge + sgn * (side - 14), top.top() + 48, edge + sgn * (side - 14), top.bottom() - 8,
                  edge + sgn * (side - 14), top.bottom())
        c.lineTo(edge, top.bottom())
        c.closeSubpath()
        p.setPen(QPen(alpha(line, 0.8), 1.1))
        p.setBrush(base)
        p.drawPath(c)
    if yaqut:
        band, dom = yaqut
        for sgn in (1, -1):
            dome(p, cx + sgn * (arch_w / 2 + 25), top.bottom(), 30, 44, line, dom)
        big = arch_path(QRectF(cx - arch_w / 2 - 9, top.top() - 5, arch_w + 18, top.height() + 6), top.height() * .86, 0)
        p.setPen(QPen(line, 1.1))
        p.setBrush(band)
        p.drawPath(big)
    a = arch_path(QRectF(cx - arch_w / 2, top.top() + (5 if yaqut else 0), arch_w, top.height() + 2),
                  top.height() * (.80 if yaqut else .86), 0)
    p.setPen(QPen(line, 1.4))
    p.setBrush(base)
    p.drawPath(a)
    if not yaqut:
        a2 = arch_path(QRectF(cx - arch_w / 2 - 5, top.top() - 5, arch_w + 10, top.height() + 7), top.height() * .88, 0)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(alpha(line, 0.5), 0.9))
        p.drawPath(a2)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(fill)
    p.drawRect(QRectF(r.left(), top.bottom(), r.width(), strip))
    p.setPen(QPen(line, 1.1))
    p.drawLine(QPointF(r.left(), top.bottom()), QPointF(r.right(), top.bottom()))
    p.setClipping(False)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(line, 1.3))
    p.drawPath(frame)
    p.restore()


def gear(p: QPainter, cx, cy, r, color: QColor, width=1.6):
    path = QPainterPath()
    n = 8
    for k in range(n):
        a = 2 * math.pi * k / n
        for da, rr in ((-.30, .76), (-.19, 1.0), (.19, 1.0), (.30, .76)):
            x, y = cx + r * rr * math.cos(a + da), cy + r * rr * math.sin(a + da)
            path.lineTo(x, y) if path.elementCount() else path.moveTo(x, y)
    path.closeSubpath()
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPath(path)
    p.drawEllipse(QPointF(cx, cy), r * .34, r * .34)


def moon_line(p: QPainter, cx, cy, r, color: QColor, width=1.6, fill=None):
    """A crescent with a star between its horns, outlined (Minimal) or filled."""
    outer, cut = QPainterPath(), QPainterPath()
    outer.addEllipse(QPointF(cx, cy), r, r)
    cut.addEllipse(QPointF(cx + r * .46, cy - r * .22), r * .82, r * .82)
    p.setBrush(fill if fill is not None else Qt.BrushStyle.NoBrush)
    p.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPath(outer.subtracted(cut))
    st = star_path(cx + r * .50, cy - r * .22, r * .34, 5, .45)
    p.setPen(QPen(color, width * .7) if fill is None else Qt.PenStyle.NoPen)
    p.drawPath(st)


def sun_line(p: QPainter, cx, cy, r, color: QColor, width=1.6):
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawEllipse(QPointF(cx, cy), r * .46, r * .46)
    for k in range(8):
        a = math.pi / 4 * k
        p.drawLine(QPointF(cx + r * .74 * math.cos(a), cy + r * .74 * math.sin(a)),
                   QPointF(cx + r * math.cos(a), cy + r * math.sin(a)))
