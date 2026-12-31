"""The desktop widget (frameless, draggable, frosted-glass look)."""
from __future__ import annotations

import math
import os
import time
from datetime import date, datetime, timedelta

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QCursor, QFont, QFontMetrics, QImage, QImageIOHandler, QImageReader, QInputDevice,
                           QLinearGradient, QPainter, QPainterPath, QPen, QPixmap)
from PySide6.QtWidgets import (QDialog, QApplication, QGraphicsBlurEffect, QGraphicsPixmapItem, QGraphicsScene,
                               QMenu, QWidget)

from dataclasses import astuple, dataclass

from . import APP_NAME_EN, APP_NAME_FA
from . import calview, holidays, i18n, look, occasions, prayer, winapi
from .edgeline import EdgeLine
from .repeat import age_on
from . import ornament as orn
from . import themes
from .i18n import is_fa, tr
from .util import fa, sat_index, week_col, week_head, weekday_full

FAMILY = "Vazirmatn"
BASE_W = 560
PAD = 26
RH = 62            # grid row height
RADIUS = 28
MAX_EVENT_LINES = 8          # the window grows with the events up to this many lines; the rest is reached by scrolling
WHEEL_STEP = 96              # how far one notch of the mouse wheel scrolls
EVENT_LH = 25
EV_LEAD = 6        # the picture of the events starts this far above their dividing line
OCC_LH = 24        # one line of the day's occasions box
TILE_SMALL, TILE_BIG = 96, 256          # tile mode sizes (Explorer's "large" / "extra large" icons)
TILE_DWELL = 0.15                       # seconds the mouse must rest on the tile before it opens
TOUCH_IDLE = 8.0                        # touch has no hover: the calendar opened by a tap shrinks after this many
                                        # seconds without a tap on it (a tap anywhere else shrinks it at once)



def _smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def _ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


@dataclass
class Ev:
    d: date
    kind: str              # holiday | note
    text: str
    color: str = ""        # hex, notes only
    done: bool = False
    note_id: str = ""


def qcolor(t, alpha=None) -> QColor:
    c = QColor(t[0], t[1], t[2], t[3] if len(t) > 3 else 255)
    if alpha is not None:
        c.setAlpha(int(alpha))
    return c


def hexcolor(h: str, alpha: int = 255) -> QColor:
    c = QColor(h)
    if not c.isValid():
        c = QColor("#F5B700")
    c.setAlpha(alpha)
    return c


def _blur(img: QImage, radius: float) -> QImage:
    scene = QGraphicsScene()
    item = QGraphicsPixmapItem(QPixmap.fromImage(img))
    eff = QGraphicsBlurEffect()
    eff.setBlurRadius(radius)
    eff.setBlurHints(QGraphicsBlurEffect.BlurHint.QualityHint)
    item.setGraphicsEffect(eff)
    scene.addItem(item)
    out = QImage(img.size(), QImage.Format.Format_ARGB32_Premultiplied)
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    scene.render(p, QRectF(out.rect()), QRectF(img.rect()))
    p.end()
    return out


_FONTS = {}


def make_font(px: int, weight=QFont.Weight.Normal) -> QFont:
    """A font of the widget's family (made once per size/weight; a copy is returned, as callers may change it)."""
    k = (px, weight)
    f = _FONTS.get(k)
    if f is None:
        f = _FONTS[k] = _new_font(px, weight)
    return QFont(f)


def _new_font(px, weight):
    f = QFont(FAMILY)
    f.setPixelSize(px)
    f.setWeight(weight)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


class CalendarWidget(QWidget):
    settingsRequested = Signal()          # the gear, or the right-click menu
    themePicked = Signal(str, str)        # (theme, light/auto/dark) chosen in the right-click menu; "" = unchanged
    notesManagerRequested = Signal()
    quitRequested = Signal()
    aboutRequested = Signal()
    dayClicked = Signal(object)          # datetime.date
    yearViewRequested = Signal()
    dateToolsRequested = Signal(int)     # 0 = converter, 1 = days between
    searchRequested = Signal()
    wallpaperColorChanged = Signal()     # the wallpaper's colours were (re)read
    lookChanged = Signal()               # light <-> dark changed (moon/sun button, or sunrise / sunset in auto mode)
    weeklyReviewRequested = Signal()
    exportRequested = Signal()

    def __init__(self, settings_store, note_store):
        super().__init__(None)
        self._paint_theme = None              # the theme while the calendar picture is being drawn
        self.ss = settings_store
        self.store = note_store
        self.today = date.today()
        self.sel = self.today                 # the day shown in the top card
        self.user_hidden = False
        self._closing = False
        self._view_cal = self.s.primary_cal
        self.vy, self.vm, _ = calview.ymd(self.cal, self.today, self.s.hijri_adjust)

        self._cells = []          # (QRectF, date)
        self._ev_rects = []       # (QRectF, date)
        self._nav = {}            # name -> QRectF
        self._hover = None
        self._press_pos = None
        self._press_date = None
        self._cover = None
        self._cover_key = None
        self._glass = None
        self._glass_key = None
        self._sys_wall = ""
        # tile mode: a small tile that grows into the full calendar (see the "tile mode" section below)
        self._tile_pos = None            # top-left of the tile on the screen
        self._anc = (1, 0)               # corner the calendar grows from: (0 = left / 1 = right, 0 = top / 1 = bottom)
        self._tk = 1.0                   # 0 = tile ... 1 = full calendar (while animating: in between)
        self._tk_target = 1.0
        self._tk_from = 1.0
        self._tk_t0 = 0.0
        self._tk_dur = 0.3
        self._tile_moving = False
        self._tile_press = None
        self._t_hover = None
        self._t_away = None
        self._out_click = False          # the mouse button went down outside the open calendar
        self._touch = False              # the last input on the calendar was a finger (no hover to go by)
        self._touch_t = 0.0
        self._touch_cur = None           # where the pointer was left by that tap
        self._park = None                # pointer left on the tile by a tap: it does not count as hovering
        self._was_down = False
        self._diag_t = 0.0
        self._t_open_at = 0.0
        self._full_w = self._full_h = 0  # the calendar's window
        self._layer_h = 0                # the whole calendar, down to the last event (taller than the window: it scrolls)
        self._scroll = 0.0               # how far it is scrolled (window pixels)
        self._scroll_to = 0.0
        self._scroll_grab = None         # distance of the mouse from the top of the scroll bar's handle while dragging it
        self._scroll_anim = QTimer(self)
        self._scroll_anim.setInterval(15)
        self._scroll_anim.timeout.connect(self._scroll_step)
        self._coff = QPointF(0, 0)       # where the full calendar's top-left lies inside the window while it grows
        self._anim_rect = None           # tile animation: the visible shape (screen coords); the window stays put
        # the calendar drawn once into a picture; repaints (hover, animation) copy it instead of redrawing it all
        self._layer_gen = 0
        self._layer_key = None
        self._layer_pm = None
        self._layer_data = ([], [], {})
        self._ev_key = None              # the list of events is a picture of its own: choosing a day leaves it as it is
        self._ev_pm = None
        self._ev_data = []
        self._in_layer = False
        self._tile_px_last = 0
        self._tile_active = self._tile_on()
        if self._tile_active:
            self._tk = self._tk_target = 0.0

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setWindowTitle(tr(APP_NAME_FA, APP_NAME_EN))
        self._apply_flags(first=True)
        self._ah_shown = 1.0
        self.setWindowOpacity(max(0.3, min(1.0, self.s.widget_opacity / 100.0)))
        self.relayout()
        self._place_initial()

        self._ah_home = self.pos()                 # where the widget sits when shown (auto-hide slides it from/to the edge)
        self._ah_shown = 1.0
        self._ah_target = 1.0
        self._ah_moving = False
        self._ah_away = None
        self._ah_from = 1.0
        self._ah_t0 = 0.0
        self._ah_dur = 0.34
        self._drag_started = False
        self._line = EdgeLine()
        self._ah_anim = QTimer(self)
        self._ah_anim.setTimerType(Qt.TimerType.PreciseTimer)
        self._ah_anim.setInterval(16)            # ~60 frames a second (Windows timers tick about every 15.6 ms)
        self._ah_anim.timeout.connect(self._ah_step)
        self._ah_poll = QTimer(self)
        self._ah_poll.setInterval(100)
        self._ah_poll.timeout.connect(lambda: self._guarded(self._ah_check))
        if self._ah_active():                      # only needed while auto-hide is on
            self._ah_poll.start()
        self._tile_anim = QTimer(self)
        self._tile_anim.setTimerType(Qt.TimerType.PreciseTimer)
        self._tile_anim.setInterval(16)
        self._tile_anim.timeout.connect(self._tile_step)
        self._tile_poll = QTimer(self)
        self._tile_poll.setInterval(30)
        self._tile_poll.timeout.connect(lambda: self._guarded(self._tile_check))
        if self._tile_active:
            self._tile_poll.start()
        self.apply_position(save=False)

        self._alive = QTimer(self)                 # brings the widget back after "Show desktop"
        self._alive.timeout.connect(self._keep_alive)
        self._alive.start(400)
        self._tick = QTimer(self)
        self._tick.timeout.connect(self._on_tick)
        self._tick.start(30_000)
        self._wall_poll = QTimer(self)               # safety net: notices a new wallpaper even if Windows sends no message
        self._wall_poll.timeout.connect(self._check_wallpaper)
        self._wall_poll.start(3_000)               # some wallpaper apps (e.g. Bing Wallpaper) change it without telling
                                                   # Windows' listeners; this check only compares a name and a date
        self._save_pos_timer = QTimer(self)
        self._save_pos_timer.setSingleShot(True)
        self._save_pos_timer.timeout.connect(self._save_position)
        self._glass_timer = QTimer(self)
        self._glass_timer.setSingleShot(True)
        self._glass_timer.timeout.connect(self._invalidate_glass)

    # ------------------------------------------------------------------ helpers
    @property
    def s(self):
        return self.ss.data

    @property
    def theme(self):
        if self._paint_theme is not None:          # while the picture is drawn: worked out once, not for every text
            return self._paint_theme
        _n, lat, lng, tz = self._prayer_loc()
        themes.set_location(lat, lng, tz)
        if themes.follows_wall(self.s.theme):
            self._wall_color()
        return themes.current(self.s)

    def _wall_color(self):
        """Main colour of the desktop wallpaper (worked out once per wallpaper file). The file is only looked at again
        after the wallpaper changed or the settings were applied (it used to be checked many times per repaint)."""
        if not getattr(self, "_wall_dirty", True):
            return
        self._wall_dirty = False
        path = self._wallpaper_path()
        try:
            key = (path, os.path.getmtime(path)) if path else None
        except OSError:
            key = None
        if key != getattr(self, "_wallc_key", 0):
            self._wallc_key = key
            rgb = acc = None
            if key:
                img = QImage(path)
                if not img.isNull():
                    rgb, acc = themes.palette(img)
                    self._wall_retries = 0
                elif getattr(self, "_wall_retries", 0) < 6:
                    # the wallpaper app may still be writing the file: keep the old colours and try again shortly
                    self._wall_retries = getattr(self, "_wall_retries", 0) + 1
                    self._wallc_key = 0                # (_wall_dirty stays off: no re-reading on every repaint)
                    QTimer.singleShot(1000, self._retry_wall_color)
                    return
            themes.set_wallpaper_color(rgb, acc)
            QTimer.singleShot(0, self.wallpaperColorChanged.emit)   # dialogs, tray icon: take the new accent

    def _retry_wall_color(self):
        self._wall_dirty = True
        self._cover_fail_key = None
        self._invalidate_glass(full=True)          # the glass reads the file again too; the repaint asks for the colour
        self.refresh()

    @property
    def cal(self) -> str:
        return self.s.primary_cal if self.s.primary_cal in calview.CALS else "solar"

    @property
    def mirror(self) -> bool:
        """English interface: the whole layout runs left-to-right."""
        return not is_fa()

    def mr(self, r: QRectF) -> QRectF:
        return QRectF(BASE_W - r.right(), r.y(), r.width(), r.height()) if self.mirror else r

    def mx(self, x: float) -> float:
        return BASE_W - x if self.mirror else x

    @property
    def sc(self) -> float:
        return max(0.4, min(1.6, self.s.scale / 100.0))

    def _apply_flags(self, first=False):
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        flags |= (Qt.WindowType.WindowStaysOnBottomHint if self.s.always_on_bottom
                  else Qt.WindowType.WindowStaysOnTopHint)
        was_visible = self.isVisible()
        self.setWindowFlags(flags)
        if was_visible and not first:
            self.show()
            if winapi.IS_WIN:
                winapi.attach_to_desktop(int(self.winId()))

    def _avail(self):
        scr = self.screen() or QApplication.primaryScreen()
        return scr.availableGeometry()     # the screen without the taskbar

    # ------------------------------------------------------------------ auto-hide at the screen edge
    def _ah_active(self):
        return bool(getattr(self.s, "autohide", False)) and not self._tile_on()

    def _ah_pos(self, shown):
        a = self._avail()
        hx, hy = self._ah_home.x(), self._ah_home.y()
        if hx + self.width() / 2 < a.center().x():
            hidden = a.left() - self.width() + 4
        else:
            hidden = a.right() + 1 - 4
        return QPoint(round(hidden + (hx - hidden) * shown), hy)

    def _ah_move(self):
        if self._tile_on():
            return
        self._ah_moving = True
        try:
            self.move(self._ah_pos(self._ah_shown))
        finally:
            self._ah_moving = False

    def _ah_step(self):
        pr = (time.perf_counter() - self._ah_t0) / self._ah_dur
        if pr >= 1.0:
            self._ah_shown = self._ah_target
            self._ah_anim.stop()
        else:
            e = _ease_out(pr) if self._ah_target > self._ah_from else _ease_in_out(pr)
            self._ah_shown = self._ah_from + (self._ah_target - self._ah_from) * e
        self._ah_move()
        self._set_opacity()
        if self._ah_shown <= 0.0 and self._ah_target <= 0.0:
            self._show_line()

    def _ah_set(self, target):
        if self._ah_target != target:
            self._ah_target = target
            self._ah_from = self._ah_shown
            self._ah_t0 = time.perf_counter()
            self._ah_dur = 0.34 if target > self._ah_from else 0.42
            if target > 0.0:
                self._line.hide()
            self._ah_anim.start()

    def _set_opacity(self):
        base = max(0.3, min(1.0, self.s.widget_opacity / 100.0))
        fade = _smooth(min(1.0, self._ah_shown * 1.6)) if self._ah_active() else 1.0
        self.setWindowOpacity(base * fade)

    def _show_line(self):
        if not (self.s.edge_line and self._ah_active()) or self._line.isVisible():
            return
        a = (self.screen() or QApplication.primaryScreen()).availableGeometry()
        left_side = self._ah_home.x() + self.width() / 2 < a.center().x()
        self._line.place(left_side, a, self._ah_home.y() + self.height() // 2)
        self._line.show()

    # ------------------------------------------------------------------ automatic positions
    def _preset_pos(self, w=None, h=None, full=True):
        a = self._avail()
        w = self.width() if w is None else w
        h = self.height() if h is None else h
        m = 24
        x = a.left() + m if self.s.pos_side == "left" else a.right() + 1 - w - m
        if self.s.position == "top":
            y = a.top() + m
        elif self.s.position == "center":
            y = a.top() + (a.height() - h) // 2
        else:
            y = a.bottom() + 1 - h - m
        if full and getattr(self.s, "full_height", False):
            y = a.top()
        return QPoint(max(a.left(), x), max(a.top(), y))

    def apply_position(self, save=True):
        """Move to the chosen automatic position (top / center / bottom); 'custom' leaves the widget where it is."""
        if self._tile_on():
            self._tile_apply_position(save)
            return
        if self.s.position == "custom" or not hasattr(self, "_ah_home"):
            return
        self._ah_home = self._preset_pos()
        self.s.x, self.s.y = self._ah_home.x(), self._ah_home.y()
        self._ah_move()
        self._glass_timer.start(60)
        if save:
            self.ss.save()

    def _ah_check(self):
        if not self._ah_active():
            if self._ah_shown != 1.0 or self._ah_target != 1.0:
                self._ah_target = 1.0
                self._ah_anim.start()
            return
        if self.user_hidden or not self.isVisible():
            return
        cur = QCursor.pos()
        a = (self.screen() or QApplication.primaryScreen()).geometry()
        g = self.geometry()
        left_side = self._ah_home.x() + self.width() / 2 < a.center().x()
        on_edge = (a.top() <= cur.y() <= a.bottom() and g.top() <= cur.y() <= g.bottom() and
                   (cur.x() <= a.left() + 1 if left_side else cur.x() >= a.right() - 1))
        over = g.adjusted(-6, -6, 6, 6).contains(cur) and self._ah_shown > 0.6
        dialog_open = self._dialog_open()                 # (reminder popups do not count)
        self._clear_stale_press()
        if self._ah_shown < 0.6:
            if on_edge or g.contains(cur):
                self._ah_away = None
                self._ah_set(1.0)
        elif over or dialog_open or self._press_pos is not None:
            self._ah_away = None
        else:
            if self._ah_away is None:
                self._ah_away = time.monotonic()
            elif time.monotonic() - self._ah_away > self.s.hide_delay:
                self._ah_set(0.0)

    def _fit_to_screen(self, snap_top=False):
        """Keep the whole widget inside the visible screen area (and snap to the top in full-height mode)."""
        if self._tile_on() or (self._ah_active() and getattr(self, "_ah_shown", 1.0) < 1.0):
            return
        a = self._avail()
        x = min(max(self.x(), a.left()), max(a.left(), a.right() + 1 - self.width()))
        y = a.top() if snap_top else min(max(self.y(), a.top()), max(a.top(), a.bottom() + 1 - self.height()))
        if (x, y) != (self.x(), self.y()):
            self.move(x, y)

    def _place_initial(self):
        if self._tile_on():
            self._tile_load_pos()
            self._tile_apply_geometry()
            return
        scr = QApplication.primaryScreen().availableGeometry()
        if self.s.x is not None and self.s.y is not None:
            x, y = self.s.x, self.s.y
            # make sure it is still on a visible screen
            ok = any(sc.availableGeometry().contains(x + 20, y + 20) for sc in QApplication.screens())
            if ok:
                self.move(x, y)
                self._fit_to_screen(bool(getattr(self.s, "full_height", False)))
                return
        self.move(scr.right() - self.width() - 44, scr.top() + 34)

    # ------------------------------------------------------------------ data
    def _month(self):
        """The viewed month's days, with each day's notes and holidays, worked out once and reused until the month,
        the notes, the date or the language change (before, every repaint matched every note against every day)."""
        adj = self.s.hijri_adjust
        key = (self.cal, self.vy, self.vm, adj, self.store.rev, len(self.store.notes), self.today, i18n.lang())
        if getattr(self, "_month_key", None) != key:
            days = calview.month_days(self.cal, self.vy, self.vm, adj)
            self._month_data = (days, {d: self.store.notes_for(d, adj) for d in days},
                                {d: holidays.holidays_for(d, adj) for d in days})
            self._month_key = key
        return self._month_data

    def days_of_view(self):
        return self._month()[0]

    def _day_notes(self, d):
        m = self._month()
        return m[1][d] if d in m[1] else self.store.notes_for(d, self.s.hijri_adjust)

    def _day_hol(self, d):
        m = self._month()
        return m[2][d] if d in m[2] else holidays.holidays_for(d, self.s.hijri_adjust)

    def events(self):
        """[Ev] for the viewed month (official holidays and notes)."""
        out = []
        adj = self.s.hijri_adjust
        for d in self.days_of_view():
            names = self._day_hol(d)
            if names:
                out.append(Ev(d, "holiday", " / ".join(names)))
            for n in self._day_notes(d):
                text = n.text.replace("\n", " ")
                if n.items:
                    ticked = len(set(n.ticks.get(d.isoformat(), [])) & set(range(len(n.items))))
                    text += f"  ({fa(ticked)}/{fa(len(n.items))})"
                age = age_on(n.rule, d, adj)
                if age:
                    text += tr(f"  — {fa(age)} ساله", f"  — turns {age}")
                out.append(Ev(d, "note", text, n.color, self.store.is_done(n, d), n.id))
        return out

    def live_notes(self, d, day_notes=None):
        """Notes of day d that are not done yet and want the day marked (dot or full)."""
        return [n for n in (self._day_notes(d) if day_notes is None else day_notes)
                if n.highlight in ("dot", "full") and not self.store.is_done(n, d)]

    def _reset_view(self):
        self._view_cal = self.cal
        self.vy, self.vm, _ = calview.ymd(self.cal, self.today, self.s.hijri_adjust)

    def jump_to(self, d: date):
        self.scroll_to(0, smooth=False)
        self.vy, self.vm, _ = calview.ymd(self.cal, d, self.s.hijri_adjust)
        self.vy, self.vm = calview.clamp_month(self.cal, self.vy, self.vm)
        self.refresh()

    def refresh(self):
        self.relayout()
        self.update()

    def select_day(self, d: date):
        self.sel = d
        self.refresh()

    def go_today(self):
        self.today = date.today()
        self.sel = self.today
        self.scroll_to(0, smooth=False)
        self._reset_view()
        self.refresh()

    def shift_month(self, delta):
        self.scroll_to(0, smooth=False)
        self.vy, self.vm = calview.clamp_month(self.cal, *calview.add_months(self.cal, self.vy, self.vm, delta))
        self.refresh()

    def _keep_alive(self):
        if winapi.IS_WIN and not self.user_hidden:
            hwnd = int(self.winId())
            winapi.attach_to_desktop(hwnd)
            winapi.keep_visible(hwnd, self.s.always_on_bottom)
            if not self.isVisible() or self.isMinimized():
                self.showNormal()

    def changeEvent(self, e):
        super().changeEvent(e)
        if (e.type() == QEvent.Type.WindowStateChange and self.isMinimized() and not self.user_hidden
                and winapi.IS_WIN):
            QTimer.singleShot(0, self.showNormal)         # "Show desktop" minimised us: undo it

    def hideEvent(self, e):
        super().hideEvent(e)
        if winapi.IS_WIN and not self.user_hidden and not self._closing:
            QTimer.singleShot(150, self._restore_if_hidden)

    def _restore_if_hidden(self):
        if not self.user_hidden and not self._closing and not self.isVisible():
            self.show()

    def _on_tick(self):
        self._check_look()
        d = date.today()
        changed = False
        if d != self.today:
            if self.sel == self.today:
                self.sel = d
            self.today = d
            changed = True
        if changed:
            self.refresh()          # the new day's occasions box may have another height

    def _check_look(self):
        """Automatic light / dark: switch at sunrise and sunset of the prayer-times place."""
        _n, lat, lng, tz = self._prayer_loc()
        themes.set_location(lat, lng, tz)
        dark = self.theme.dark
        if getattr(self, "_look_dark", None) is None:
            self._look_dark = dark
        elif dark != self._look_dark:
            self._look_dark = dark
            self.apply_settings()
            self.lookChanged.emit()

    # ------------------------------------------------------------------ wallpaper changes
    def _check_wallpaper(self, force=False):
        """Re-read the wallpaper if it changed (or if forced) so the glass and the wallpaper-colour themes follow it."""
        if not winapi.IS_WIN:
            return False
        cur = winapi.get_current_wallpaper()
        try:
            stamp = os.path.getmtime(cur) if cur else 0
        except OSError:
            stamp = 0
        changed = force or cur != self._sys_wall or stamp != getattr(self, "_sys_wall_stamp", stamp)
        self._sys_wall_stamp = stamp
        if changed:
            self._sys_wall = cur
            self._cover_fail_key = None
            self._wallc_key = object()                # forget the colour worked out for the old wallpaper
            self._wall_dirty = True
            self._wall_retries = 0
            self._invalidate_glass(full=True)
        return changed

    def wallpaper_changed(self):
        """Windows says the wallpaper changed: update at once, and look again shortly (the file may be written late)."""
        self._check_wallpaper(force=True)
        for ms in (600, 2000):
            QTimer.singleShot(ms, self._check_wallpaper)

    def woke_from_sleep(self):
        """The PC woke up (or the display changed): redo the wallpaper look now and again while Windows settles."""
        self._check_wallpaper(force=True)
        self._after_display_change()
        for ms in (1500, 4000, 10000):
            QTimer.singleShot(ms, self._wake_step)

    def _wake_step(self):
        self._check_wallpaper()
        self._after_display_change()

    def _after_display_change(self):
        if self._tile_on():
            if self._tk <= 0.0 and self._tile_pos is not None:
                self._tile_pos = self._tile_clamp(self._tile_pos)
                self._tile_apply_geometry()
        else:
            self._fit_to_screen(bool(getattr(self.s, "full_height", False)))
        if self._avail().height() != self._avail_h:
            self.relayout()                           # another screen height: more or less of the calendar fits

    # ------------------------------------------------------------------ scrolling
    def _max_scroll(self) -> float:
        return float(max(0, self._layer_h - self._full_h))

    def scroll_to(self, y, smooth=True):
        """Scroll the calendar so that `y` window pixels are hidden above."""
        self._scroll_to = max(0.0, min(self._max_scroll(), float(y)))
        if smooth and self.isVisible():
            if self._scroll_to != self._scroll:
                self._scroll_anim.start()
            return
        self._scroll_anim.stop()
        if self._scroll != self._scroll_to:
            self._scroll = self._scroll_to
            self.update()

    def _scroll_step(self):
        if isinstance(self._hover, date):
            self._hover = None                        # another day is under the mouse now
        d = self._scroll_to - self._scroll
        if abs(d) < 1.0:
            self._scroll = self._scroll_to
            self._scroll_anim.stop()
        else:
            self._scroll += d * 0.34
        self.update()

    def _bar_rects(self):
        """(track, handle) of the slim scroll bar in the window's margin, or None when everything fits."""
        m = self._max_scroll()
        if m <= 0:
            return None
        k = self.sc
        x = (BASE_W - 18) * k if self.mirror else 12 * k       # the reading end: right in English, left in Persian
        track = QRectF(x, 30 * k, 6 * k, self._full_h - 60 * k)
        h = max(36 * k, track.height() * self._full_h / self._layer_h)
        return track, QRectF(track.x(), track.y() + (track.height() - h) * self._scroll / m, track.width(), h)

    def _on_bar(self, pos) -> bool:
        b = self._bar_rects()
        return b is not None and b[0].adjusted(-5 * self.sc, 0, 5 * self.sc, 0).contains(pos)

    def _bar_drag(self, y):
        track, handle = self._bar_rects()
        room = track.height() - handle.height()
        if room > 0:
            self.scroll_to((y - self._scroll_grab - track.y()) / room * self._max_scroll(), smooth=False)

    def _draw_scroll(self, p, t):
        """Over the calendar: a fade where more is hidden, and the scroll bar."""
        b = self._bar_rects()
        if b is None:
            return
        k, H = self.sc, float(self._full_h)
        inset = 9.5 * k if t.ornate else 1.5
        base, col = QColor(*t.base), self._frame_col(t)
        fade = 34 * k
        for shown, y0, y1 in ((self._scroll, inset, inset + fade * .7),
                              (self._max_scroll() - self._scroll, H - inset, H - inset - fade)):
            a = min(1.0, shown / (20 * k))                       # comes in softly as the scrolling starts
            if a <= 0.01:
                continue
            g = QLinearGradient(0, y0, 0, y1)
            g.setColorAt(0, orn.alpha(base, 0.94 * a))
            g.setColorAt(1, orn.alpha(base, 0.0))
            p.fillRect(QRectF(inset, min(y0, y1), self._full_w - 2 * inset, abs(y1 - y0)), g)
        track, handle = b
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(orn.alpha(col, 0.16))
        p.drawRoundedRect(track, track.width() / 2, track.width() / 2)
        p.setBrush(orn.alpha(col, 0.95 if self._scroll_grab is not None or self._hover == "bar" else 0.62))
        p.drawRoundedRect(handle, handle.width() / 2, handle.width() / 2)

    # ------------------------------------------------------------------ layout
    def relayout(self):
        s = self.s
        self._layer_gen += 1                     # the calendar picture must be drawn again
        self._events = self.events()
        n_ev = len(self._events)
        days = self.days_of_view()
        rows = -(-(week_col(self.cal, days[0]) + len(days)) // 7)
        self._rows = rows
        y = PAD - 6
        self._card_rect = None
        if s.show_today_card:
            ch = 126 if self.s.theme == "yaqut" else 112
            self._card_rect = QRectF(PAD, y, BASE_W - 2 * PAD, ch)
            y += ch + 16
        self._pray_rect = None
        if s.show_prayer:
            ph = 122 if self.theme.ornate else 112
            self._pray_rect = QRectF(PAD, y - 4, BASE_W - 2 * PAD, ph)
            y += ph + 10
        self._title_y = y
        y += 86
        self._wd_y = y
        y += 40
        self._grid_y = y
        y += rows * RH
        # the selected day's official occasions, under the grid; its height fits the busiest day of the month,
        # so picking another day never moves the calendar or resizes the window
        self._occ_rect, self._occ = None, ()
        if getattr(s, "show_occasions", True) or getattr(s, "show_indian", False):
            self._occ = occasions.day_items(self.sel, s.hijri_adjust, s)
            lines = max([len(self._occ)] + [len(occasions.day_items(d, s.hijri_adjust, s)) for d in days])
            if lines:
                h = 12 + lines * OCC_LH
                self._occ_rect = QRectF(PAD, y + 8, BASE_W - 2 * PAD, h)
                y += h + 14
        self._ev_y = y + 6
        full = bool(getattr(s, "full_height", False))
        self._avail_h = self._avail().height()
        avail = self._avail_h / self.sc
        # everything down to the last event is drawn; the window shows as much as is comfortable (and fits the screen),
        # the rest is reached with the mouse wheel. A half line at the bottom shows that there is more.
        content = self._ev_y + 14 + max(1, n_ev) * EVENT_LH + 14
        lines = n_ev if n_ev <= MAX_EVENT_LINES else MAX_EVENT_LINES + 0.5
        view = avail if full else min(avail, self._ev_y + 14 + max(1, lines) * EVENT_LH + 14)
        self._view_h = view
        self._full_w, self._full_h = round(BASE_W * self.sc), min(self._avail_h, round(view * self.sc))
        self._layer_h = max(self._full_h, round(content * self.sc))
        if self._layer_h - self._full_h < 3:
            self._layer_h = self._full_h
        self.scroll_to(self._scroll_to, smooth=False)
        if self._tile_on():
            self._tile_apply_geometry()               # tile mode: the window size follows the tile / calendar animation
            return
        self.setFixedSize(self._full_w, self._full_h)
        if self.s.position != "custom" and hasattr(self, "_ah_home"):
            self.apply_position(save=False)
        else:
            self._fit_to_screen(snap_top=full)
        if self._ah_active() and getattr(self, "_ah_shown", 1.0) < 1.0:
            self._ah_move()
        self.update()            # (the glass is rebuilt only if the size or place changed: its cache key has both)

    # ------------------------------------------------------------------ background
    def _wallpaper_path(self) -> str:
        test = os.environ.get("ROZNEGAR_WALLPAPER", "")
        if test and os.path.exists(test):
            return test
        if winapi.IS_WIN:
            self._sys_wall = self._sys_wall or winapi.get_current_wallpaper()
            if self._sys_wall and os.path.exists(self._sys_wall):
                return self._sys_wall
        return ""

    def _screen_rect(self):
        scr = self.screen() or QApplication.primaryScreen()
        return scr.geometry()

    def _invalidate_glass(self, full=False):
        self._glass = None
        self._glass_key = None
        if full:
            self._cover = None
            self._cover_key = None
        self.update()

    def _cover_image(self):
        scr = self._screen_rect()
        if self._cover is not None and getattr(self, "_cover_scr", None) == (scr.width(), scr.height()):
            return self._cover                    # kept until the wallpaper changes (_invalidate_glass(full=True))
        path = self._wallpaper_path()
        if not path:
            return None
        try:
            key = (path, os.path.getmtime(path), scr.width(), scr.height())
        except OSError:
            return None
        if key == self._cover_key and self._cover is not None:
            self._cover_scr = (scr.width(), scr.height())
            return self._cover
        if key == getattr(self, "_cover_fail_key", None):
            return None                           # this file could not be read: do not try again on every repaint
        img = self._read_wallpaper(path, scr)
        if img.isNull():
            self._cover_fail_key = key            # (a new date or a wallpaper change tries again)
            return None
        w, h = scr.width(), scr.height()
        k = max(w / img.width(), h / img.height())
        scaled = img.scaled(round(img.width() * k), round(img.height() * k),
                            Qt.AspectRatioMode.IgnoreAspectRatio,
                            Qt.TransformationMode.SmoothTransformation)
        x0 = max(0, (scaled.width() - w) // 2)
        y0 = max(0, (scaled.height() - h) // 2)
        self._cover = scaled.copy(x0, y0, w, h)
        self._cover_key = key
        self._cover_scr = (w, h)
        return self._cover

    @staticmethod
    def _read_wallpaper(path, scr) -> QImage:
        """The wallpaper file. A JPEG much larger than the screen is read at a smaller size (several times quicker)."""
        rd = QImageReader(path)
        rd.setAutoTransform(True)
        size = rd.size()
        if (bytes(rd.format()) == b"jpeg" and size.isValid()
                and rd.transformation() == QImageIOHandler.Transformation.TransformationNone):
            k = max(scr.width() / size.width(), scr.height() / size.height())
            if k <= 0.75:
                rd.setScaledSize(QSize(math.ceil(size.width() * k), math.ceil(size.height() * k)))
        img = rd.read()
        return img if not img.isNull() else QImage(path)

    def _blurred_cover(self, cover):
        """Blurred copy of the whole wallpaper, made once at a quarter of the size (fast), reused when moving/resizing."""
        if getattr(self, "_blur_key", None) == self._cover_key and getattr(self, "_blur_pm", None) is not None:
            return self._blur_pm
        small = cover.scaled(max(1, cover.width() // 4), max(1, cover.height() // 4),
                             Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        small = small.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        big = _blur(small, 8)
        self._blur_pm = QPixmap.fromImage(big).scaled(cover.width(), cover.height(),
                                                      Qt.AspectRatioMode.IgnoreAspectRatio,
                                                      Qt.TransformationMode.SmoothTransformation)
        self._blur_key = self._cover_key
        return self._blur_pm

    def _glass_pixmap(self):
        """Blurred piece of the wallpaper that lies behind the widget."""
        cover = self._cover_image()
        if cover is None:
            return None
        scr = self._screen_rect()
        gx, gy = self.x() - scr.x(), self.y() - scr.y()
        dpr = self.devicePixelRatioF()
        key = (gx, gy, self.width(), self.height(), self._cover_key, dpr)
        if key == self._glass_key and self._glass is not None:
            return self._glass
        w, h = self.width(), self.height()
        full = self._blurred_cover(cover)
        # made at the screen's real resolution once, so each repaint copies it 1:1 instead of enlarging it again
        crop = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
        crop.setDevicePixelRatio(dpr)
        crop.fill(Qt.GlobalColor.black)
        p = QPainter(crop)          # (the picture is heavily blurred, so a plain enlargement looks the same and is faster)
        p.drawPixmap(QRectF(-gx, -gy, full.width(), full.height()), full, QRectF(full.rect()))
        p.end()
        self._glass = crop
        self._glass_key = key
        return self._glass

    # ------------------------------------------------------------------ painting
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        t = self.theme
        tile = self._tile_on()
        ar = self._anim_rect if tile and 0.0 < self._tk < 1.0 else None
        if ar is not None:          # tile animation: the window stays put, the shape grows / shrinks inside it
            g0 = self.geometry()
            full = QRectF(ar.x() - g0.x() + 0.5, ar.y() - g0.y() + 0.5, ar.width() - 1, ar.height() - 1)
        else:
            full = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        path = QPainterPath()
        k = self.sc if not tile else 1.0 + (self.sc - 1.0) * self._tk       # tile: same roundness, calendar scale blended in
        rad = max(0, min(30, getattr(self.s, "corner_radius", RADIUS))) * k
        rad = min(rad, full.width() / 2, full.height() / 2)
        path.addRoundedRect(full, rad, rad)

        # panel background (its own opacity; text drawn later stays fully opaque)
        p.save()
        p.setOpacity(max(0.0, min(1.0, self.s.bg_opacity / 100.0)))
        p.setClipPath(path)
        if t.glass:
            g = self._glass_pixmap()
            strength = max(0, min(100, self.s.glass_strength)) / 100.0
            if g is not None:
                p.drawPixmap(0, 0, g)
                tint_a = 80 + strength * 150
                if t.dark != themes.wall_is_dark():       # a light panel on a dark wallpaper (or the other way round)
                    tint_a = 150 + strength * 90          # needs more of its own colour to stay readable
            else:
                tint_a = 120 + strength * 100
            p.fillRect(self.rect(), QColor(t.base[0], t.base[1], t.base[2], int(tint_a)))
            p.fillRect(self.rect(), QColor(255, 255, 255, 14 if t.dark else 40))
        else:
            p.fillRect(self.rect(), QColor(*t.base, 255))
        p.restore()
        p.setOpacity(max(0.0, min(1.0, 0.25 + 0.75 * self.s.bg_opacity / 100.0)))
        p.setPen(QPen(qcolor(t.border), 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.setOpacity(1.0)

        self._cells = []
        self._ev_rects = []
        self._nav = {}
        if tile and self._tk < 1.0:
            # tile, or the tile growing into the calendar: the tile fades out, the calendar fades in
            tk = self._tk
            a_tile = 1.0 - _smooth(tk / 0.45)
            if a_tile > 0.01:
                tr, g = self._tile_rect(), self.geometry()
                p.save()
                p.setClipPath(path)
                p.setOpacity(a_tile)
                self._draw_tile(p, t, QRectF(tr.x() - g.x(), tr.y() - g.y(), tr.width(), tr.height()))
                p.restore()
            a_full = _smooth((tk - 0.25) / 0.75)
            if a_full > 0.01:
                p.save()
                p.setClipPath(path)
                p.setOpacity(a_full)
                self._paint_layer(p, t, self._coff, hover=False)
                p.restore()
            p.end()
            return
        self._paint_layer(p, t, QPointF(0, 0), hover=True)
        p.end()

    # ------------------------------------------------------------------ the calendar picture
    def _next_prayer(self):
        if self._pray_rect is None or self.sel != date.today():        # another day's times: none of them is "next"
            return None
        return prayer.next_key(self._prayer_times(), datetime.now(), self._prayer_keys())

    def _layer(self, t):
        """The calendar (everything above the background) drawn once into a picture at full screen resolution.
        It is drawn again only when something it shows changes; hover and animation frames just copy it."""
        dpr = self.devicePixelRatioF()
        key = (self._layer_gen, self.store.rev, self._next_prayer(), self.today, self.sel, self.vy,
               self.vm, dpr, self._full_w, self._layer_h, self.sc, t, self._accent().name())
        if key != self._layer_key or self._layer_pm is None:
            pm = QPixmap(max(1, round(self._full_w * dpr)), max(1, round(self._layer_h * dpr)))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.GlobalColor.transparent)
            q = QPainter(pm)
            q.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            q.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            q.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            q.scale(self.sc, self.sc)
            self._cells, self._ev_rects, self._nav = [], [], {}
            self._in_layer = True
            self._paint_theme = t
            try:
                self._draw_full(q, t)
                ev_pm, ev_top, self._ev_rects = self._events_picture(t, dpr)
                q.resetTransform()                       # copied 1:1, so the text stays as sharp as if drawn here
                q.drawPixmap(QPointF(0, ev_top / dpr), ev_pm)
            finally:
                self._in_layer = False
                self._paint_theme = None
                q.end()
            self._layer_pm = pm
            self._layer_data = (list(self._cells), list(self._ev_rects), dict(self._nav))
            self._layer_key = key
        return self._layer_pm, self._layer_data

    def _events_picture(self, t, dpr):
        """(picture, its top in screen pixels, click areas) of the month's events. It starts EV_LEAD above their dividing
        line and is drawn again only when the list itself or its colours change, not when another day is selected."""
        top = math.floor((self._ev_y - EV_LEAD) * self.sc * dpr)
        key = ([astuple(ev) for ev in self._events], t, dpr, self.sc, self._ev_y, self._layer_h, self.today, self.cal,
               self.mirror, i18n.lang(), self.s.hijri_adjust, self.s.note_color)
        if key != self._ev_key or self._ev_pm is None:
            size = QSize(max(1, round(self._full_w * dpr)), max(1, round(self._layer_h * dpr) - top))
            pm, self._ev_pm = self._ev_pm, None                # the same picture is used again when it has the right size
            if pm is None or pm.size() != size:
                pm = QPixmap(size)
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.GlobalColor.transparent)
            q = QPainter(pm)
            q.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            q.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            q.translate(0, -top / dpr)
            q.scale(self.sc, self.sc)
            keep, self._ev_rects = self._ev_rects, []
            try:
                self._draw_events(q, t)
                self._ev_data = self._ev_rects
            finally:
                self._ev_rects = keep
                q.end()
            self._ev_pm, self._ev_key = pm, key
        return self._ev_pm, top, list(self._ev_data)

    def _nav_tint(self, p, t):
        """The button under the mouse: a light tint over the finished picture (which is not drawn again for it)."""
        r = self._nav.get(self._hover)
        if r is None or self._hover == "title":
            return
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(orn.alpha(self._frame_col(t), 0.22))
        if self._hover == "today":
            p.drawRoundedRect(r, 11, 11)
        else:
            p.drawEllipse(r.center(), 16, 16)

    def _paint_layer(self, p, t, off, hover):
        """Copy the visible part of the calendar picture to `off`; the hovered day's tint goes underneath it. The inner
        frame, the fades and the scroll bar stay in place while the calendar scrolls."""
        pm, (cells, ev_rects, nav) = self._layer(t)
        self._cells, self._ev_rects, self._nav = list(cells), list(ev_rects), dict(nav)
        view = QRectF(off.x(), off.y(), self._full_w, self._full_h)
        rad = max(0, min(30, getattr(self.s, "corner_radius", RADIUS)))
        p.save()
        p.setClipRect(view, Qt.ClipOperation.IntersectClip)
        if self._max_scroll() > 0:
            e = 9.0 * self.sc if t.ornate else 1.0
            clip = QPainterPath()
            r_ = max(0.0, rad * self.sc - e)
            clip.addRoundedRect(view.adjusted(e, e, -e, -e), r_, r_)
            p.setClipPath(clip, Qt.ClipOperation.IntersectClip)
        top = QPointF(off.x(), off.y() - self._scroll)
        h = self._hover
        if hover and isinstance(h, date):
            for r, d in cells:
                if d == h:
                    p.save()
                    p.translate(top)
                    p.scale(self.sc, self.sc)
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(255, 255, 255, 28 if t.dark else 55))
                    p.setBrush(orn.alpha(self._frame_col(t), 0.20))
                    p.drawRoundedRect(r, 12, 12)
                    p.restore()
                    break
        p.drawPixmap(top, pm)
        if hover and isinstance(h, str) and h != "bar":
            p.translate(top)
            p.scale(self.sc, self.sc)
            self._nav_tint(p, t)
        p.restore()
        p.save()
        p.translate(off)
        self._draw_scroll(p, t)
        if t.ornate:
            p.scale(self.sc, self.sc)
            gold = self._gold(t)
            p.setBrush(Qt.BrushStyle.NoBrush)
            for o, a, w in ((5.5, 0.75, 1.2), (8.5, 0.32, 0.8)):
                p.setPen(QPen(orn.alpha(gold, a), w))
                p.drawRoundedRect(QRectF(o, o, BASE_W - 2 * o, self._view_h - 2 * o), max(0, rad - o), max(0, rad - o))
        p.restore()

    def _draw_full(self, p, t):
        if t.ornate:
            self._draw_ornate_back(p, t)
        self._draw_today_card(p, t)
        self._draw_prayer(p, t)
        self._draw_title(p, t)
        self._draw_grid(p, t)
        self._draw_occasions(p, t)          # (the events below are a picture of their own: _events_picture)

    # the gold design (1.4) -------------------------------------------------------
    def _gold(self, t) -> QColor:
        return qcolor(t.gold)

    def _second(self, t) -> QColor:
        """The theme's second colour (next prayer, small dates), or the accent when it follows the wallpaper."""
        if themes.follows_wall(t.key):
            return self._on_theme(self._accent())
        if getattr(self.s, "accent_follow", None):
            return self._on_theme(self._accent())
        return qcolor(t.teal)

    def _frame_col(self, t) -> QColor:
        """Colour of the frames and arches: the theme's ornament colour, the accent for the plain themes."""
        if t.ornate:
            return self._gold(t)
        a = self._accent()
        return a if t.key == "minimal" and not (self.s.accent or self.s.accent_follow) else self._on_theme(a)

    def _fit(self, txt, px, weight, width, least=9):
        """A font of size px, made smaller until txt fits into width."""
        while px > least and QFontMetrics(make_font(px, weight)).horizontalAdvance(txt) > width:
            px -= 1
        return make_font(px, weight)

    def _draw_ornate_back(self, p, t):
        """The theme's background: Firouzeh has a faint lattice, Yaqut a banner behind the day badge with a lattice
        ribbon and arabesque corners. (Their thin inner frames are drawn in _paint_layer: they do not scroll.)"""
        gold = self._gold(t)
        rad = max(0, min(30, getattr(self.s, "corner_radius", RADIUS)))
        W = BASE_W
        if t.key == "yaqut":
            r = self._card_rect
            if r is not None:
                clip = QPainterPath()
                clip.addRoundedRect(QRectF(5.5, 5.5, W - 11, self._layer_h / self.sc - 11), max(0, rad - 5), max(0, rad - 5))
                p.save()
                p.setClipPath(clip)
                orn.lattice(p, QRectF(0, 0, W, r.top() + 24), orn.alpha(gold, 0.30), 0.8, 30)
                band = QRectF(0, r.top() + 24, W, r.height() - 30)
                p.fillRect(band, orn.alpha(gold, 0.13) if not t.dark else qcolor(t.card, 150))
                p.setPen(QPen(orn.alpha(gold, 0.85), 1.4))
                for yy in (band.top(), band.bottom()):
                    p.drawLine(QPointF(0, yy), QPointF(W, yy))
                p.setPen(QPen(orn.alpha(gold, 0.4), 0.9))
                for yy in (band.top() + 4, band.bottom() - 4):
                    p.drawLine(QPointF(0, yy), QPointF(W, yy))
                p.restore()
                c = orn.alpha(gold, 0.6)                 # vines under the banner, clear of the prayer tiles
                orn.arabesque(p, 9, band.bottom() + 2, 40, c)
                orn.arabesque(p, W - 9, band.bottom() + 2, 40, c, flip_x=True)
        else:
            top_h = (self._wd_y if self._card_rect is None else self._card_rect.bottom() + 30)
            orn.lattice(p, QRectF(0, 0, W, top_h), orn.alpha(gold, 0.16 if t.dark else 0.22), 0.8, 38, fade="down")

    def _card(self, p, t, r, radius):
        """Card background: framed in the theme's ornament colour, the theme's plain card otherwise."""
        if t.ornate:
            q = self.mr(r)
            if t.key == "yaqut":
                n = min(9.0, r.height() / 5)
                p.setPen(QPen(orn.alpha(self._gold(t), 0.8), 1.2))
                p.setBrush(qcolor(t.card))
                p.drawPath(orn.notched_path(q, n))
                p.setPen(QPen(orn.alpha(self._gold(t), 0.35), 0.8))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(orn.notched_path(q.adjusted(3, 3, -3, -3), n))
            else:
                orn.ornate_card(p, q, radius, qcolor(t.card), self._gold(t), t.dark)
        else:
            self._rr(p, r, radius, qcolor(t.card), qcolor(t.line, 40 if t.key == "minimal" else 26), 1.0)

    def _accent(self) -> QColor:
        """The accent colour in use (it follows the wallpaper when that switch is on)."""
        if themes.follows_wall(self.s.theme) or getattr(self.s, "accent_follow", None):
            self._wall_color()
        return hexcolor(themes.effective_accent(self.s, self.theme.dark))

    def _on_theme(self, c: QColor) -> QColor:
        """Darken pale accent colors so they stay readable on light themes."""
        return c if self.theme.dark else c.darker(150)

    # text helper -------------------------------------------------------------
    def _text(self, p, s, font, color, rect, align, rtl=True):
        p.setFont(font)
        p.setPen(color)
        flags = int(align)
        if self.mirror:
            # English layout: mirror the rectangle and the physical side we align to, draw left-to-right
            rtl = False
            rect = self.mr(rect)
            left, right = int(Qt.AlignmentFlag.AlignLeft), int(Qt.AlignmentFlag.AlignRight)
            if flags & left and not flags & right:
                flags = (flags & ~left) | right
            elif flags & right and not flags & left:
                flags = (flags & ~right) | left
            p.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            p.drawText(rect, flags | int(Qt.TextFlag.TextSingleLine), s)
            return
        p.setLayoutDirection(Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight)
        if rtl:
            # Qt mirrors Left/Right in RTL mode; we always mean the physical side
            left, right = int(Qt.AlignmentFlag.AlignLeft), int(Qt.AlignmentFlag.AlignRight)
            if flags & left and not flags & right:
                flags = (flags & ~left) | right
            elif flags & right and not flags & left:
                flags = (flags & ~right) | left
        p.drawText(rect, flags | int(Qt.TextFlag.TextSingleLine), s)

    def _rr(self, p, rect, r, fill=None, pen=None, width=1.5):
        rect = self.mr(rect)
        p.setBrush(fill if fill is not None else Qt.BrushStyle.NoBrush)
        if pen is not None:
            p.setPen(QPen(pen, width))
        else:
            p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(rect, r, r)

    # sections ------------------------------------------------------------------
    def _fmt_date(self, cal, d):
        """(text, is_rtl) of date d written in calendar cal."""
        if not calview.has_date(cal, d):
            return tr("— (پیش از هجرت)", "— (before 1 AH)"), is_fa()
        y, m, dd = calview.ymd(cal, d, self.s.hijri_adjust)
        return f"{calview.num(cal, dd)} {calview.month_name(cal, m)} {calview.num(cal, y)}", cal != "gregorian" and is_fa()

    def _weekday(self, cal, d):
        if cal == "gregorian" and is_fa():
            return ["Saturday", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday"][sat_index(d)]
        return weekday_full(sat_index(d))

    def _draw_today_card(self, p, t):
        """The day card: a badge with the day number in the middle, the weekday and the Islamic (or other) date on one
        side, the main month-year and the remaining calendar's date on the other (mirrored in English)."""
        r = self._card_rect
        if r is None:
            return
        td = self.sel
        cal = self.cal
        y, m, dd = calview.ymd(cal, td, self.s.hijri_adjust)
        rtl = cal != "gregorian"
        text, sub, col = qcolor(t.text), qcolor(t.sub), self._frame_col(t)
        cx, cy = BASE_W / 2, r.top() + r.height() / 2
        mx = self.mx(cx)
        num = calview.num(cal, dd)
        yaqut, minimal = t.key == "yaqut", t.key == "minimal"
        if yaqut:
            rad, cy = 63, cy + 3
            petal = QColor(0xF3, 0xCF, 0xC4) if not t.dark else QColor(0x4A, 0x2A, 0x3E)
            inner = QColor(0xFF, 0xFC, 0xF8) if not t.dark else QColor(*t.base)
            orn.rosette(p, mx, cy, rad, col, petal, inner, t.dark)
            orn.crescent(p, mx, cy + 28, 7, col, orn.mix(col, orn.WHITE, 0.3), thin=False)
            num_c = text if not t.dark else col
            self._text(p, num, make_font(37, QFont.Weight.Bold), num_c, QRectF(cx - rad, cy - 34, rad * 2, 54),
                       Qt.AlignmentFlag.AlignCenter, rtl=rtl)
        elif t.ornate:
            rad = 52
            orn.medallion(p, mx, cy, rad, col, QColor(*t.base) if t.dark else QColor(255, 251, 240), t.dark)
            self._text(p, num, make_font(34, QFont.Weight.Bold), col if t.dark else QColor(0x7A, 0x5A, 0x1E),
                       QRectF(cx - rad, cy - rad + 2, rad * 2, rad * 2), Qt.AlignmentFlag.AlignCenter, rtl=rtl)
        else:
            rad = 52
            c = QPointF(mx, cy)
            if not minimal:
                self._rr(p, r, 20, qcolor(t.card), qcolor(t.line, 30), 1.0)
            for k in range(5, 0, -1):                       # a soft shadow under the disc
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(0, 0, 0, 5 if not t.dark else 12))
                p.drawEllipse(QPointF(mx, cy + 2), rad + k * 1.3, rad + k * 1.3)
            p.setBrush(qcolor(t.card, 255) if minimal else QColor(*t.base, 235))
            p.setPen(QPen(orn.alpha(col, 0.35), 1.0))
            p.drawEllipse(c, rad, rad)
            outer, cutp = QPainterPath(), QPainterPath()
            outer.addEllipse(QPointF(mx - 1, cy), 43, 43)
            cutp.addEllipse(QPointF(mx + 8, cy - 5), 38, 38)
            p.setPen(QPen(col, 1.5))
            p.setBrush(orn.alpha(col, 0.14))
            p.drawPath(outer.subtracted(cutp))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(col, 1.2))
            p.drawPath(orn.star_path(mx + 24, cy - 27, 7, 4, 0.36))
            self._text(p, num, make_font(35, QFont.Weight.Bold), col, QRectF(cx - rad + 6, cy - rad + 2, rad * 2, rad * 2),
                       Qt.AlignmentFlag.AlignCenter, rtl=rtl)
        pad = 4 if (t.ornate or minimal) else 18
        half = (r.width() - 2 * rad) / 2 - 14 - pad
        c1, c2 = calview.others(cal)
        right_c, left_c = (c1, c2) if c1 == "hijri" or c2 != "hijri" else (c2, c1)
        ra = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        la = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        rx, lx = r.right() - pad - half, r.left() + pad
        extra = ""
        if td != self.today:
            rel = (td - self.today).days
            extra = (tr(f"{fa(rel)} روز دیگر", f"in {rel}d") if rel > 0
                     else tr(f"{fa(-rel)} روز پیش", f"{-rel}d ago"))
        hol = holidays.holidays_for(td, self.s.hijri_adjust)
        if hol:
            extra = (extra + "  ·  " if extra else "") + hol[0]
        # the lines of both sides, centred together on the badge
        right = [(self._weekday(cal, td), 24, QFont.Weight.Bold, text, rtl)]
        if self._show_cal(right_c):
            sx, srtl = self._fmt_date(right_c, td)
            right.append((sx, 15, QFont.Weight.Medium, sub, srtl))
        if extra:
            right.append((extra, 13, QFont.Weight.Medium, qcolor(t.holiday) if hol else self._second(t), True))
        left = [(calview.title(cal, y, m), 21, QFont.Weight.Bold, col if t.dark and t.ornate else text, rtl)]
        if self._show_cal(left_c):
            sx, srtl = self._fmt_date(left_c, td)
            left.append((sx, 15, QFont.Weight.Medium, sub, srtl))
        mid = cy + (4 if yaqut else 0)
        for x0, al, lines in ((rx, ra, right), (lx, la, left)):
            hs = [34 if px > 18 else 24 for _s, px, *_r in lines]
            yy = mid - sum(hs) / 2
            for (txt, px, wt, cl, rr), h in zip(lines, hs):
                f = self._fit(txt, px, wt, half, 12)
                txt = QFontMetrics(f).elidedText(txt, Qt.TextElideMode.ElideRight, int(half))
                self._text(p, txt, f, cl, QRectF(x0, yy, half, h), al, rtl=rr)
                yy += h

    def _draw_side_buttons(self, p, t, cy):
        """The moon / sun (light or dark version) and the gear (settings) at the two ends of the month header, as in
        Altaf's designs. The moon is shown on the light version (click = dark), the sun on the dark one."""
        col = self._frame_col(t)
        for name, x in (("mode", PAD + 26), ("gear", BASE_W - PAD - 26)):
            rect = self.mr(QRectF(x - 17, cy - 17, 34, 34))
            self._nav[name] = rect
            c = rect.center()
            if name == "gear":
                orn.gear(p, c.x(), c.y(), 10, col)
            elif t.dark:
                orn.sun_line(p, c.x(), c.y(), 11, col)
            else:
                orn.moon_line(p, c.x() - 1, c.y(), 10, col, 1.5, col if t.ornate else None)

    def toggle_dark(self):
        """The moon / sun button: the other version, fixed (automatic light/dark is switched off, as on the phone)."""
        self.s.theme_mode = "light" if self.theme.dark else "dark"
        try:
            self.ss.save()
        except Exception:
            pass
        self._look_dark = self.theme.dark
        self.apply_settings()
        self.lookChanged.emit()

    def _draw_occasions(self, p, t):
        """The selected day's official occasions (as the official Iranian calendar lists them), one per line."""
        r = getattr(self, "_occ_rect", None)
        if r is None:
            return
        self._card(p, t, r, 16)
        accent = self._second(t) if t.ornate else self._on_theme(self._accent())
        text = qcolor(t.text)
        f = make_font(14, QFont.Weight.Medium)
        fm = QFontMetrics(f)
        y = r.top() + 6
        avail = r.width() - 44
        if not self._occ:
            self._text(p, tr("مناسبتی برای این روز نیست", "No occasion on this day"), f, qcolor(t.sub),
                       QRectF(r.left(), y, r.width(), OCC_LH), Qt.AlignmentFlag.AlignCenter)
            return
        for name in self._occ:          # Persian titles: always right-aligned, right-to-left (also in English mode)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(accent)
            p.drawEllipse(QPointF(r.right() - 16, y + OCC_LH / 2), 3, 3)
            p.setFont(f)
            p.setPen(text)
            p.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
            el = fm.elidedText(name, Qt.TextElideMode.ElideRight, int(avail))
            p.drawText(QRectF(r.left() + 16, y, avail, OCC_LH),
                       int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter) | int(Qt.TextFlag.TextSingleLine), el)
            y += OCC_LH

    def _prayer_times(self):
        """The times of the selected day (today, unless another day was picked)."""
        s = self.s
        key = (self.sel, s.prayer_city, s.prayer_method, s.prayer_lat, s.prayer_lng, s.prayer_tz)
        if getattr(self, "_pt_key", None) != key:
            _n, lat, lng, tz = self._prayer_loc()
            self._pt_key, self._pt = key, prayer.times_for(self.sel, lat, lng, tz, s.prayer_method)
        return self._pt

    def _prayer_keys(self):
        s = self.s
        shown = s.prayer_shown if isinstance(s.prayer_shown, list) else prayer.DEFAULT_SHOWN
        return [k for k in prayer.KEYS if k in shown] or ["fajr", "dhuhr", "maghrib"]

    def _show_cal(self, c):
        """Whether the small dates of calendar c are shown (the main calendar is always shown)."""
        if c != self.cal and self.sc < 0.55:          # too small to read: only the main calendar's dates
            return False
        return c == self.cal or bool(getattr(self.s, "show_cal_" + c, True))

    def _prayer_loc(self):
        s = self.s
        return prayer.location(s.prayer_city, (s.prayer_custom_name or tr("مکان دلخواه", "Custom place"),
                                               s.prayer_lat, s.prayer_lng, s.prayer_tz))

    def _prayer_head(self):
        """The line above the times: the place, and the date when it is not today."""
        parts = [tr("اوقات شرعی", "Prayer times")]
        if self.sel != self.today:
            _y, m, d = calview.ymd(self.cal, self.sel, self.s.hijri_adjust)
            parts.append(f"{calview.num(self.cal, d)} {calview.month_name(self.cal, m)}")
        return "  ·  ".join(parts + [self._prayer_loc()[0]])

    def _draw_prayer(self, p, t):
        """One tile per time with its little sun / moon: mihrab arches in Yaqut and Firouzeh, rounded cards in the plain
        themes. The next time is highlighted."""
        r = self._pray_rect
        if r is None:
            return
        times = self._prayer_times()
        text, sub, col, second = qcolor(t.text), qcolor(t.sub), self._frame_col(t), self._second(t)
        keys = self._prayer_keys()
        nxt = self._next_prayer()
        head = self._prayer_head()
        self._text(p, head, self._fit(head, 13, QFont.Weight.DemiBold, r.width() - 8),
                   sub if self.sel == self.today else second, QRectF(r.left() + 4, r.top(), r.width() - 8, 20),
                   Qt.AlignmentFlag.AlignCenter)
        cw = (r.width() + 6) / len(keys)
        sun = QColor(0xE8, 0x94, 0x3A) if not t.dark else QColor(0xF2, 0xB8, 0x4B)
        yaqut = t.key == "yaqut"
        for i, k in enumerate(keys):
            cx = r.right() + 3 - (i + 0.5) * cw
            tile = QRectF(cx - cw / 2 + 3, r.top() + 24, cw - 6, r.height() - 28)
            q, on = self.mr(tile), k == nxt
            c = q.center().x()
            if t.ornate:
                rise = min(46.0, q.width() * 0.52)
                arch = orn.arch_path(q, rise, 5) if yaqut else QPainterPath()
                if not yaqut:
                    arch.addRoundedRect(q, 9, 9)
                if on:
                    for w_, a_ in ((8, .10), (5, .16), (3, .22)):           # a soft glow
                        p.setPen(QPen(orn.alpha(col if yaqut else second, a_), w_))
                        p.setBrush(Qt.BrushStyle.NoBrush)
                        p.drawPath(arch)
                p.save()
                p.setPen(Qt.PenStyle.NoPen)
                outer = orn.alpha(col, 0.32) if yaqut else (orn.mix(qcolor(t.card), col, 0.55 if on else 0.10))
                p.setBrush(outer)
                p.drawPath(arch)
                p.setClipPath(arch)
                orn.lattice(p, QRectF(q.left(), q.top(), q.width(), rise + 8), orn.alpha(col, 0.45), 0.7, 15)
                p.restore()
                p.setPen(QPen(col, 1.8 if on else 1.1))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(arch)
                inner = orn.arch_path(q.adjusted(5, 7 if yaqut else 6, -5, -5), rise * 0.92, 4)
                fill = qcolor(t.card, 255)
                if on:
                    fill = orn.mix(fill, second, 0.75) if t.dark else orn.mix(fill, second if yaqut else col, 0.22)
                p.setPen(QPen(orn.alpha(col, 0.75), 0.9))
                p.setBrush(fill)
                p.drawPath(inner)
                gy = q.top() + rise * 0.62 + 9
            else:
                fill = qcolor(t.card)
                if on:
                    fill = orn.mix(fill, second, 0.30) if t.dark else orn.mix(qcolor(t.card, 255), second, 0.12)
                p.setPen(QPen(col, 1.8) if on else QPen(qcolor(t.line, 46), 1.0))
                p.setBrush(fill)
                p.drawRoundedRect(q, 12, 12)
                gy = q.top() + 19
            orn.prayer_glyph(p, k, c, gy, 19, col if t.ornate else sub, sun)
            nm = prayer.name(k)
            for w_ in ("اذان ", " شرعی"):                    # the short names of the designs: صبح، ظهر، مغرب، نیمه‌شب
                nm = nm.replace(w_, "")
            strong = text if (on or t.ornate) else sub
            self._text(p, nm, self._fit(nm, 13, QFont.Weight.Medium, tile.width() - 12), strong,
                       QRectF(tile.left(), tile.bottom() - 45, tile.width(), 18), Qt.AlignmentFlag.AlignCenter)
            tm = times.get(k)
            stm = fa(f"{tm:%H:%M}") if tm else "—"
            self._text(p, stm, self._fit(stm, 17, QFont.Weight.Bold, tile.width() - 14),
                       second if on and not t.ornate else text,
                       QRectF(tile.left(), tile.bottom() - 28, tile.width(), 22), Qt.AlignmentFlag.AlignCenter, rtl=False)

    def _draw_title(self, p, t):
        """The month header of the final designs: the month between its two arrows with the other calendars' months
        under it (inside an arch in Yaqut and Firouzeh), moon and gear at the ends, the weekday strip below."""
        y = self._title_y
        cal = self.cal
        rtl = cal != "gregorian"
        text, sub, col = qcolor(t.text), qcolor(t.sub), self._frame_col(t)
        days = self.days_of_view()
        cx = BASE_W / 2
        top_h = self._wd_y - y
        arch_w = 316 if t.key == "yaqut" else 336
        if t.ornate:
            panel = QRectF(PAD - 8, y, BASE_W - 2 * PAD + 16, top_h + 34)
            base = QColor(*t.base)
            fill = orn.mix(base, col, 0.10) if not t.dark else qcolor(t.card, 255)
            yq = None
            if t.key == "yaqut":
                yq = ((QColor(0xA9, 0xB3, 0xD0), QColor(0xF6, 0xDC, 0xD2)) if not t.dark
                      else (QColor(0x5A, 0x32, 0x46), QColor(0x2A, 0x3A, 0x5C)))
            orn.month_panel(p, panel, 34, arch_w, col, fill, orn.mix(base, qcolor(t.card, 255), 0.6),
                            orn.alpha(col, 0.55 if t.dark else 0.65), 10, yq)
        parts = []
        c1, c2 = calview.others(cal)
        for c in ((c2, c1) if c1 != "hijri" else (c1, c2)):
            if self._show_cal(c):
                parts.append((calview.range_label(c, days, self.s.hijri_adjust), c != "gregorian"))
        ty = y + (22 if t.ornate else 10) + (0 if parts else 8)
        title_txt = calview.title(cal, self.vy, self.vm)
        f_title = self._fit(title_txt, 27 if t.ornate else 31, QFont.Weight.Bold, 190)
        tw = QFontMetrics(f_title).horizontalAdvance(title_txt)
        title_rect = QRectF(cx - tw / 2 - 6, ty, tw + 12, 40)
        self._nav["title"] = self.mr(title_rect)
        self._text(p, title_txt, f_title, col if t.dark and t.ornate else text, title_rect, Qt.AlignmentFlag.AlignCenter,
                   rtl=rtl)
        ax = max(tw / 2 + 26, 84)                        # the arrows keep their place for most month names
        for name, x, d in (("prev", cx + ax, 1), ("next", cx - ax, -1)):
            rect = QRectF(x - 18, ty + 2, 36, 36)
            self._nav[name] = self.mr(rect)
            c = self.mr(rect).center()
            d = -d if self.mirror else d
            if not t.ornate:
                p.setPen(QPen(qcolor(t.line, 60), 1.0))
                p.setBrush(qcolor(t.card))
                p.drawEllipse(c, 16, 16)
            path = QPainterPath()
            path.moveTo(c.x() - 3.5 * d, c.y() - 7)
            path.lineTo(c.x() + 3.5 * d, c.y())
            path.lineTo(c.x() - 3.5 * d, c.y() + 7)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(col if t.ornate else text, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            p.drawPath(path)
        if parts:                                        # "رجب – شعبان ۱۴۴۸ • December 2026 – January 2027", centred
            room = arch_w - 44 if t.ornate else 380
            px = 13
            while px > 9:
                f = make_font(px, QFont.Weight.Medium)
                ws = [QFontMetrics(f).horizontalAdvance(a) + 2 for a, _r in parts]
                if sum(ws) + 18 * (len(ws) - 1) <= room:
                    break
                px -= 1
            total = sum(ws) + 18 * (len(ws) - 1)
            x = cx + total / 2
            for i, ((txt, rr), w_) in enumerate(zip(parts, ws)):
                self._text(p, txt, f, sub, QRectF(x - w_, ty + 38, w_, 20), Qt.AlignmentFlag.AlignCenter, rtl=rr)
                x -= w_ + 18
                if i + 1 < len(parts):
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(col)
                    p.drawEllipse(QPointF(self.mx(x + 9), ty + 49), 2, 2)
        self._draw_side_buttons(p, t, y + (36 if t.ornate else 30))
        if not t.ornate:
            p.setPen(QPen(qcolor(t.line), 1))
            for yy in (self._wd_y - 1, self._wd_y + 34):
                p.drawLine(QPointF(PAD, yy), QPointF(BASE_W - PAD, yy))

    def _away_from_today(self):
        """True when another day is selected or another month is shown (then the Today button appears)."""
        if self.sel != self.today:
            return True
        ty, tm, _ = calview.ymd(self.cal, self.today, self.s.hijri_adjust)
        return (self.vy, self.vm) != (ty, tm)

    def _draw_today_button(self, p, t, cell):
        """The round "go to today" arrow in a box, in an empty cell of the month (Altaf's rule: the first one after the
        last day, else one before day 1). A month without an empty cell has it beside the month name."""
        col = self._frame_col(t)
        if cell is None:
            cell = QRectF(PAD + 62, self._title_y + 24, 34, 34)
        k = min(cell.width(), cell.height(), 42)
        rect = self.mr(QRectF(cell.center().x() - k / 2, cell.center().y() - k / 2, k, k))
        self._nav["today"] = rect
        p.setPen(QPen(orn.alpha(col, 0.75), 1.4))
        p.setBrush(orn.alpha(col, 0.12))
        p.drawRoundedRect(rect, 11, 11)
        c, r = rect.center(), 8.0
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(col, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawArc(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), 60 * 16, 290 * 16)
        tip = QPointF(c.x() + r * 0.5, c.y() - r * 0.866)
        p.drawLine(tip, QPointF(tip.x() + 4.6, tip.y() - 2.6))
        p.drawLine(tip, QPointF(tip.x() + 4.0, tip.y() + 4.6))

    def _draw_grid(self, p, t):
        s = self.s
        cal = self.cal
        c1, c2 = calview.others(cal)
        text, sub = qcolor(t.text), qcolor(t.sub)
        red = qcolor(t.holiday)
        accent = self._accent()
        cw = (BASE_W - 2 * PAD) / 7.0
        right = BASE_W - PAD
        adj = s.hijri_adjust
        orn_ = t.ornate
        gold, second = self._gold(t), self._second(t)
        for c in range(7):
            cx = right - (c + 0.5) * cw
            self._text(p, week_head(cal, c), make_font(18, QFont.Weight.Bold), red if c == 6 else text,
                       QRectF(cx - cw / 2, self._wd_y, cw, 34), Qt.AlignmentFlag.AlignCenter)

        days, day_notes, day_hol = self._month()
        f_big = make_font(25, QFont.Weight.Bold)
        f_small = make_font(13, QFont.Weight.Medium)
        row, last_col = 0, -1
        yaqut = t.key == "yaqut"
        frame = self._frame_col(t)
        for d in days:
            col = week_col(cal, d)
            if col <= last_col:
                row += 1
            last_col = col
            main_d = calview.ymd(cal, d, adj)[2]
            d1 = calview.ymd(c1, d, adj)[2]
            d2 = calview.ymd(c2, d, adj)[2]
            cx = right - (col + 0.5) * cw
            top = self._grid_y + row * RH
            rect = QRectF(cx - cw / 2 + 3, top + 2, cw - 6, RH - 4)
            self._cells.append((self.mr(rect), d))
            hol = day_hol[d]
            notes = self.live_notes(d, day_notes[d])
            is_fri = col == 6
            is_today = d == self.today
            if self._hover == d and not self._in_layer:      # (the cached picture leaves the hover tint out)
                self._rr(p, rect, 12, QColor(255, 255, 255, 28 if t.dark else 55))
            if hol and not (is_today and s.mark_today):
                self._rr(p, rect, 12, qcolor(t.holiday, 26 if orn_ else 34), qcolor(t.holiday, 120), 1.2)
            if notes and s.highlight_notes:
                past = d < self.today                 # days gone by: the marking is faded
                full = [n for n in notes if n.highlight == "full"]
                if full:                              # whole border + tint, in the color of the first such note
                    note_c = hexcolor(full[0].color or s.note_color, 85 if past else 255)
                    tint = QColor(note_c)
                    tint.setAlpha(18 if past else 60)
                    self._rr(p, rect, 12, tint, note_c, 1.6 if past else 2.0)
                for i, n in enumerate(notes[:3]):     # small dots in the corner, one per note color
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(hexcolor(n.color or s.note_color, 90 if past else 255))
                    p.drawEllipse(QPointF(self.mx(rect.left() + 8 + i * 8), rect.top() + 8), 2.8, 2.8)
            today_disc = is_today and s.mark_today
            if today_disc:
                self._draw_today_cell(p, t, self.mr(rect), frame)
            if d == self.sel and d != self.today:
                self._rr(p, rect, 12, orn.alpha(frame, 0.16), orn.alpha(frame, 0.9), 1.5)
            col_main = red if (is_fri or hol) else text
            col_sub = red if (is_fri or hol) else sub
            if today_disc:
                if orn_ and t.dark:
                    col_main = QColor(255, 255, 255)
                elif not (is_fri or hol):
                    col_main = text if yaqut else second if orn_ or t.key == "minimal" else text
                col_sub = orn.alpha(col_main, 0.85) if t.dark else sub
            sh1, sh2 = self._show_cal(c1), self._show_cal(c2)
            if sh1 or sh2:
                main_rect = QRectF(cx - cw / 2, top + 6, cw, 34)
            else:                                       # only the main calendar: its digits sit in the middle
                main_rect = QRectF(cx - cw / 2, top + 2, cw, RH - 4)
            self._text(p, calview.num(cal, main_d), f_big, col_main, main_rect,
                       Qt.AlignmentFlag.AlignCenter, rtl=cal != "gregorian")
            acc = frame if not today_disc else col_main
            sh1 = sh1 and calview.has_date(c1, d)          # no Islamic digit before 1 AH
            sh2 = sh2 and calview.has_date(c2, d)
            c1_col = c2_col = col_sub
            if orn_ and not (is_fri or hol or today_disc):  # the Islamic digits in the ornament colour, the other in the second
                hc, oc = orn.mix(gold, text, 0.25), (second if not yaqut else sub)
                c1_col, c2_col = (hc if c1 == "hijri" else oc), (hc if c2 == "hijri" else oc)
            if sh1:
                self._text(p, calview.num(c1, d1), f_small, acc if d1 == 1 else c1_col,
                           QRectF(cx - (17 if sh2 else 0) - 15, top + 40, 30, 18), Qt.AlignmentFlag.AlignCenter,
                           rtl=c1 != "gregorian")
            if sh2:
                self._text(p, calview.num(c2, d2), f_small, acc if d2 == 1 else c2_col,
                           QRectF(cx + (17 if sh1 else 0) - 15, top + 40, 30, 18), Qt.AlignmentFlag.AlignCenter,
                           rtl=c2 != "gregorian")

        if self._away_from_today():
            first, last = week_col(cal, days[0]), last_col
            cell = None
            if last < 6:
                cell = (last + 1, row)
            elif first > 0:
                cell = (first - 1, 0)
            if cell:
                cell = QRectF(right - (cell[0] + 1) * cw, self._grid_y + cell[1] * RH, cw, RH)
            self._draw_today_button(p, t, cell)

    def _draw_today_cell(self, p, t, r, frame):
        """Today's box: an arch in Yaqut, a gradient box with a glowing edge in the other themes."""
        path = QPainterPath()
        if t.key == "yaqut":
            path = orn.arch_path(r.adjusted(4, -5, -4, 1), 20, 6)
        else:
            path.addRoundedRect(r.adjusted(2, 0, -2, 0), 12, 12)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for w_, a_ in ((7, .10), (4, .18)):
            p.setPen(QPen(orn.alpha(frame, a_), w_))
            p.drawPath(path)
        g = orn.QLinearGradient(r.left(), r.top(), r.right(), r.bottom())
        base = QColor(*t.base)
        if t.dark:
            c = QColor(0xA8, 0x4F, 0x4A) if t.key == "yaqut" else self._second(t) if t.key != "minimal" else frame
            g.setColorAt(0, orn.mix(base, c, 0.95 if t.ornate else 0.30)); g.setColorAt(1, orn.mix(base, c, 0.60 if t.ornate else 0.12))
        else:
            g.setColorAt(0, orn.mix(base, frame, 0.10)); g.setColorAt(1, orn.mix(base, frame, 0.42))
        p.setPen(QPen(frame, 1.7))
        p.setBrush(orn.QBrush(g))
        p.drawPath(path)

    def _countdown(self, d):
        k = (d - self.today).days
        if k < 0:
            return ""
        return (tr("امروز", "Today") if k == 0 else tr("فردا", "Tomorrow") if k == 1
                else tr(f"{fa(k)} روز دیگر", f"in {k} days"))

    def _draw_events(self, p, t):
        text, sub = qcolor(t.text), qcolor(t.sub)
        red = qcolor(t.holiday)
        y = self._ev_y
        cal = self.cal
        if t.ornate:
            orn.gold_line(p, PAD, BASE_W - PAD, y, self._gold(t))
        else:
            p.setPen(QPen(qcolor(t.line), 1))
            p.drawLine(QPointF(PAD, y), QPointF(BASE_W - PAD, y))
        y += 10
        f = make_font(15, QFont.Weight.Medium)
        fm = QFontMetrics(f)
        right = BASE_W - PAD
        if not self._events:
            self._text(p, tr("رویدادی برای این ماه ثبت نشده است", "No events this month"), f, sub,
                       QRectF(PAD, y, BASE_W - 2 * PAD, EVENT_LH), Qt.AlignmentFlag.AlignCenter)
            return
        label_w, cd_w = 104, 84
        for ev in self._events:
            _y, jm, jd = calview.ymd(cal, ev.d, self.s.hijri_adjust)
            if ev.kind == "holiday":
                colr = red
            else:
                colr = self._on_theme(hexcolor(ev.color or self.s.note_color))
            dim = ev.done
            if dim:
                colr = QColor(colr)
                colr.setAlpha(110)
            row_rect = QRectF(PAD, y, BASE_W - 2 * PAD, EVENT_LH)
            self._ev_rects.append((row_rect, ev.d))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(colr)
            p.drawEllipse(QPointF(self.mx(right - 7), y + EVENT_LH / 2), 4, 4)
            label = f"{calview.num(cal, jd)} {calview.month_name(cal, jm)}"
            self._text(p, label, make_font(15, QFont.Weight.Bold), colr,
                       QRectF(right - 24 - label_w, y, label_w, EVENT_LH),
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, rtl=cal != "gregorian")
            cd = self._countdown(ev.d)
            avail = (BASE_W - 2 * PAD) - 24 - label_w - 12 - (cd_w if cd else 0)
            fx = make_font(15, QFont.Weight.Medium)
            fx.setStrikeOut(dim)
            fmx = QFontMetrics(fx)
            el = fmx.elidedText(ev.text, Qt.TextElideMode.ElideRight, int(avail))
            tc = QColor(text)
            if dim:
                tc.setAlpha(120)
            self._text(p, el, fx, tc, QRectF(PAD + (cd_w if cd else 0), y, avail, EVENT_LH),
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if cd:
                self._text(p, cd, make_font(13, QFont.Weight.Medium), sub, QRectF(PAD, y, cd_w - 6, EVENT_LH),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            y += EVENT_LH

    # ------------------------------------------------------------------ mouse
    def _logical(self, pos):
        return QPointF((pos.x() - self._coff.x()) / self.sc, (pos.y() - self._coff.y() + self._scroll) / self.sc)

    def _hit(self, pt):
        for name in ("mode", "gear", "today", "prev", "next", "title"):
            r = self._nav.get(name)
            if r is not None and r.contains(pt):
                return name
        for r, d in self._cells:
            if r.contains(pt):
                return d
        for r, d in self._ev_rects:
            if r.contains(pt):
                return ("ev", d)
        return None

    def mouseMoveEvent(self, e):
        self._note_input(e)
        if self._tile_on() and self._tk < 1.0:
            self._tile_mouse_move(e)
            return
        if self._scroll_grab is not None:
            if e.buttons() & Qt.MouseButton.LeftButton:
                self._bar_drag(e.position().y())
                return
            self._scroll_grab = None                   # (the release never reached us)
        pt = self._logical(e.position())
        h = "bar" if self._on_bar(e.position()) else self._hit(pt)
        tip = ""
        if h == "today":
            tip = tr("رفتن به امروز", "Go to today")
        elif h == "mode":
            tip = tr("نسخه‌ی روشن", "Light version") if self.theme.dark else tr("نسخه‌ی تیره", "Dark version")
        elif h == "gear":
            tip = tr("تنظیمات", "Settings")
        if isinstance(h, date):
            adj = self.s.hijri_adjust
            parts = self._day_hol(h) + [
                ("✓ " if self.store.is_done(n, h) else "") + n.text for n in self._day_notes(h)]
            tip = "\n".join(parts)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        elif h is not None and h != "bar":
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.unsetCursor()
        if isinstance(h, tuple):
            h = None   # event rows do not use hover tint (kept simple)
        if h != self._hover:
            self._hover = h
            self.update()
        self.setToolTip(tip)

    def leaveEvent(self, _e):
        if self._hover is not None:
            self._hover = None
            self.update()

    def mousePressEvent(self, e):
        self._note_input(e)
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self._tile_on() and self._tk < 1.0:
            self._tile_press = e.position()            # a click opens the calendar, a drag moves the tile
            return
        if self._on_bar(e.position()):                 # the scroll bar: drag the handle, or jump to the place clicked
            handle = self._bar_rects()[1]
            y = e.position().y()
            self._scroll_grab = y - handle.y() if handle.top() <= y <= handle.bottom() else handle.height() / 2
            self._press_pos, self._press_t, self._press_hit = e.position(), time.monotonic(), "bar"   # (keeps it open)
            self._bar_drag(y)
            return
        pt = self._logical(e.position())
        h = self._hit(pt)
        if h is None:
            if not self.s.locked and self.windowHandle() is not None:
                self._drag_started = True
                self.windowHandle().startSystemMove()
            return
        self._press_pos = e.position()
        self._press_t = time.monotonic()
        self._press_hit = h

    def mouseReleaseEvent(self, e):
        self._note_input(e)
        if self._tile_on() and self._tk < 1.0:
            if e.button() == Qt.MouseButton.LeftButton and self._tile_press is not None:
                moved = (e.position() - self._tile_press).manhattanLength()
                self._tile_press = None
                if moved <= 6:
                    self._tile_open()                  # a click opens it at once (no waiting for the 0.15 s)
            return
        if e.button() == Qt.MouseButton.LeftButton and self._scroll_grab is not None:
            self._scroll_grab = self._press_pos = None
            self.update()
            return
        if e.button() != Qt.MouseButton.LeftButton or self._press_pos is None:
            return
        moved = (e.position() - self._press_pos).manhattanLength()
        h = self._press_hit
        self._press_pos = None
        if moved > 6:
            return
        pt = self._logical(e.position())
        if self._hit(pt) != h:
            return
        if h == "mode":
            self.toggle_dark()
        elif h == "gear":
            self.settingsRequested.emit()
        elif h == "prev":
            self.shift_month(-1)
        elif h == "next":
            self.shift_month(1)
        elif h in ("title", "today"):
            self.go_today()
        elif isinstance(h, date):
            self.select_day(h)
        elif isinstance(h, tuple):
            self.select_day(h[1])

    def wheelEvent(self, e):
        """The wheel scrolls the calendar to the events hidden below. (It never changes the month: Altaf, 1.6.1.)"""
        e.accept()
        if self._tile_on() and self._tk < 1.0:
            return
        px = e.pixelDelta().y()
        if px:                                         # a touchpad: follow the fingers
            self.scroll_to(self._scroll_to - px, smooth=False)
        elif e.angleDelta().y():
            self.scroll_to(self._scroll_to - e.angleDelta().y() / 120 * WHEEL_STEP * self.sc)

    def mouseDoubleClickEvent(self, e):
        self._note_input(e)
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self._tile_on() and (self._tk < 1.0 or time.monotonic() - self._t_open_at < 0.6):
            return                                     # the second click of a double-click on the tile: ignore
        h = None if self._on_bar(e.position()) else self._hit(self._logical(e.position()))
        if isinstance(h, date):
            self.select_day(h)
            self.dayClicked.emit(h)
        elif isinstance(h, tuple):
            self.select_day(h[1])
            self.dayClicked.emit(h[1])
        else:
            self.mousePressEvent(e)

    def contextMenuEvent(self, e):
        m = self.build_menu()
        m.exec(e.globalPos())
        m.deleteLater()

    def _menu_dates(self):
        d, adj = date.today(), self.s.hijri_adjust
        rest = [c for c in calview.CALS if c != self.cal and calview.has_date(c, d)]

        def full(c):
            y, m, dd = calview.ymd(c, d, adj)
            return f"{calview.num(c, dd)} {calview.month_name(c, m)} {calview.num(c, y)}"
        return f"{weekday_full(sat_index(d))} {full(self.cal)}", " • ".join(full(c) for c in rest)

    def build_menu(self, parent=None) -> QMenu:
        m = look.ThemedMenu(parent or self)
        m.add_widget(look._MenuHead(self._menu_dates))
        quick = look._MenuThemes(self.ss)
        quick.picked.connect(lambda key: self.themePicked.emit(key, ""))
        quick.mode.connect(lambda key: self.themePicked.emit("", key))
        quick.picked.connect(lambda _k: m.retint())
        quick.mode.connect(lambda _k: m.retint())
        m.add_widget(quick)
        m.addSeparator()
        m.add(tr("رفتن به امروز", "Go to today"), self.go_today, "today")
        m.add(tr("یادداشت تازه برای امروز…", "New note for today…"), lambda: self.dayClicked.emit(date.today()), "plus")
        m.add(tr("مدیریت و جستجوی یادداشت‌ها…", "Manage and search notes…"), self.notesManagerRequested.emit, "search")
        m.add(tr("مرور هفتگی…", "Weekly review…"), self.weeklyReviewRequested.emit, "week")
        m.addSeparator()
        m.add(tr("نمای سالانه…", "Year view…"), self.yearViewRequested.emit, "year")
        m.add(tr("مبدل تاریخ…", "Date converter…"), lambda: self.dateToolsRequested.emit(0), "convert")
        m.add(tr("فاصله‌ی دو تاریخ…", "Days between dates…"), lambda: self.dateToolsRequested.emit(1), "between")
        m.add(tr("خروجی گرفتن (PDF / اکسل)…", "Export (PDF / Excel)…"), self.exportRequested.emit, "export")
        m.addSeparator()
        m.add(tr("تنظیمات…", "Settings…"), self.settingsRequested.emit, "gear")
        m.add(tr(f"دربارهٔ {APP_NAME_FA}…", f"About {APP_NAME_EN}…"), self.aboutRequested.emit, "info")
        m.add(tr("خروج", "Quit"), self.quitRequested.emit, "power", danger=True)
        return m

    # ------------------------------------------------------------------ move / save
    def moveEvent(self, e):
        super().moveEvent(e)
        self._clear_stale_drag()               # a move with the button up is not the user dragging
        if self._tile_on():
            if not self._tile_moving:
                self._tile_user_moved()
            return
        if getattr(self, "_ah_moving", False) or (self._ah_active() and getattr(self, "_ah_shown", 1.0) < 1.0):
            return                       # a slide of the auto-hide: not a new position chosen by the user
        if hasattr(self, "_ah_home"):
            self._ah_home = self.pos()
        if self._drag_started and self.s.position != "custom":
            self.s.position = "custom"           # the user moved it by hand
            self.ss.save()
        self._glass_timer.start(60)
        self._save_pos_timer.start(500)

    def _save_position(self):
        if self._tile_on():
            self._tile_save_position()
            return
        self._drag_started = False
        if self.isVisible() and not (self._ah_active() and self._ah_shown < 1.0):
            self._fit_to_screen(bool(getattr(self.s, "full_height", False)))
            self.s.x, self.s.y = self.x(), self.y()
            self.ss.save()

    def apply_opacity(self):
        self._set_opacity()
        self.update()

    def reveal(self):
        """Slide fully into view (used when the user shows the widget by shortcut or tray)."""
        self._ah_away = None
        self._ah_anim.stop()
        self._ah_target = self._ah_shown = 1.0
        self._line.hide()
        self._ah_move()
        self._set_opacity()

    def apply_settings(self):
        on = self._tile_on()
        if on != self._tile_active:
            self._tile_switch(on)
        elif on:
            self._tile_size_changed()
        if not self._ah_active():
            self.reveal()
            self._ah_poll.stop()
        elif not self._ah_poll.isActive():
            self._ah_poll.start()
        if self._view_cal != self.cal:
            self._reset_view()
        self.apply_position()
        self._set_opacity()
        if not (self._ah_active() and self._ah_shown <= 0.0 and self.s.edge_line):
            self._line.hide()
        else:
            self._line.hide()
            self._show_line()
        self._apply_flags()
        self._wall_dirty = True                   # theme / wallpaper may have changed: look at the wallpaper once
        self._invalidate_glass(full=True)
        self.relayout()
        self.update()

    # ------------------------------------------------------------------ tile mode
    # A small tile (96 or 256 px) sits on the desktop. When the mouse rests on it for TILE_DWELL seconds (or it is
    # clicked) the window grows from the tile's corner into the full calendar; when the mouse has been away for the
    # hide-delay (and no dialog is open) it shrinks back. _tk is the progress: 0 = tile, 1 = full calendar.
    def _tile_on(self):
        return bool(getattr(self.s, "tile_mode", False))

    def _tile_px(self):
        return TILE_BIG if getattr(self.s, "tile_size", "large") == "xlarge" else TILE_SMALL

    def _tile_rect(self):
        if self._tile_pos is None:
            self._tile_load_pos()
        t = self._tile_px()
        return QRect(self._tile_pos, QSize(t, t))

    def _tile_clamp(self, pos):
        a, t = self._avail(), self._tile_px()
        return QPoint(min(max(pos.x(), a.left()), max(a.left(), a.right() + 1 - t)),
                      min(max(pos.y(), a.top()), max(a.top(), a.bottom() + 1 - t)))

    def _tile_set_anchor(self):
        """The calendar grows from the tile's corner that is nearest to the screen's corner."""
        a, t = self._avail(), self._tile_px()
        cx, cy = self._tile_pos.x() + t // 2, self._tile_pos.y() + t // 2
        self._anc = (0 if cx < a.center().x() else 1, 0 if cy < a.center().y() else 1)

    def _tile_load_pos(self):
        """Where the tile is: the chosen automatic position, else the saved spot, else near the top right."""
        a, t = self._avail(), self._tile_px()
        x, y = self.s.tile_x, self.s.tile_y
        if self.s.position != "custom":
            pos = self._preset_pos(t, t, full=False)
        elif (x is not None and y is not None and
              any(sc.availableGeometry().contains(x + 20, y + 20) for sc in QApplication.screens())):
            pos = QPoint(x, y)
        else:
            pos = QPoint(a.right() + 1 - t - 44, a.top() + 34)
        self._tile_pos = self._tile_clamp(pos)
        self._tile_px_last = t
        self._tile_set_anchor()

    def _tile_open_rect(self):
        """The full calendar's window, grown from the tile's corner (and kept inside the screen)."""
        a, tr = self._avail(), self._tile_rect()
        w, h = self._full_w, self._full_h
        x = tr.left() if self._anc[0] == 0 else tr.left() + tr.width() - w
        if getattr(self.s, "full_height", False):
            y = a.top()
        else:
            y = tr.top() if self._anc[1] == 0 else tr.top() + tr.height() - h
        x = min(max(x, a.left()), max(a.left(), a.right() + 1 - w))
        y = min(max(y, a.top()), max(a.top(), a.bottom() + 1 - h))
        return QRect(x, y, w, h)

    def _tile_pos_from_open(self, g):
        """The tile's place that matches a calendar window g (when the calendar itself was moved)."""
        t = self._tile_px()
        x = g.left() if self._anc[0] == 0 else g.left() + g.width() - t
        y = g.top() if self._anc[1] == 0 else g.top() + g.height() - t
        return self._tile_clamp(QPoint(x, y))

    def _tile_apply_geometry(self):
        """Place the window for the current animation step. While animating, the window covers the tile and the open
        calendar together and stays put (resizing a see-through window on every frame is slow on Windows); the
        growing shape is drawn inside it, and its fully transparent parts let clicks through to the desktop."""
        tr, orc, k = self._tile_rect(), self._tile_open_rect(), self._tk
        if k <= 0.0:
            g, self._anim_rect = tr, None
        elif k >= 1.0:
            g, self._anim_rect = orc, None
        else:
            g = tr.united(orc)
            self._anim_rect = QRect(round(tr.x() + (orc.x() - tr.x()) * k), round(tr.y() + (orc.y() - tr.y()) * k),
                                    round(tr.width() + (orc.width() - tr.width()) * k),
                                    round(tr.height() + (orc.height() - tr.height()) * k))
        self._coff = QPointF(0, 0) if k >= 1.0 else QPointF(orc.x() - g.x(), orc.y() - g.y())
        if self.geometry() != g:
            self._tile_moving = True
            try:
                self.setMinimumSize(1, 1)
                self.setMaximumSize(16777215, 16777215)
                self.setGeometry(g)
            finally:
                self._tile_moving = False
        self.update()

    def _tile_visible_rect(self):
        """The part of the screen the tile / calendar shows right now."""
        return QRect(self._anim_rect) if self._anim_rect is not None and 0.0 < self._tk < 1.0 else self.geometry()

    def _tile_apply_position(self, save=True):
        """Automatic position (top / center / bottom) applies to the tile; 'custom' leaves it where it is."""
        if self.s.position == "custom":
            return
        self._tile_pos = self._tile_clamp(self._preset_pos(self._tile_px(), self._tile_px(), full=False))
        if self._tk <= 0.0:
            self._tile_set_anchor()
        self.s.tile_x, self.s.tile_y = self._tile_pos.x(), self._tile_pos.y()
        self._tile_apply_geometry()
        if save:
            self.ss.save()

    def _tile_switch(self, on):
        """Tile mode was turned on or off in Settings."""
        self._tile_stop()
        if on:
            g = self.geometry()
            a, t = self._avail(), self._tile_px()
            # the calendar folds into its own corner that is nearest to the screen's corner
            self.s.tile_x = g.left() if g.center().x() < a.center().x() else g.left() + g.width() - t
            self.s.tile_y = g.top() if g.center().y() < a.center().y() else g.top() + g.height() - t
            self._tile_active = True
            self._tk = self._tk_target = 0.0
            self._tile_load_pos()
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self._line.hide()
            self._tile_poll.start()
            self.relayout()
        else:
            g = QRect(self.geometry()) if self._tk >= 1.0 else self._tile_open_rect()
            self._tile_active = False
            self._tk = self._tk_target = 1.0
            self._tile_poll.stop()
            self._t_hover = self._t_away = None
            self._coff = QPointF(0, 0)
            self.unsetCursor()
            self.relayout()                            # fixed size again
            if self.s.position == "custom":
                self.move(g.topLeft())
                self._fit_to_screen(bool(getattr(self.s, "full_height", False)))
                self.s.x, self.s.y = self.x(), self.y()
            self._ah_home = self.pos()
            self._ah_shown = self._ah_target = 1.0
        self.ss.save()

    def _tile_size_changed(self):
        """96 <-> 256 px: the tile keeps the corner the calendar grows from."""
        t = self._tile_px()
        if t == self._tile_px_last or self._tile_pos is None:
            return
        old, self._tile_px_last = self._tile_px_last, t
        if self._tk <= 0.0:
            x = self._tile_pos.x() + (old - t if self._anc[0] == 1 else 0)
            y = self._tile_pos.y() + (old - t if self._anc[1] == 1 else 0)
            self._tile_pos = self._tile_clamp(QPoint(x, y))
            self.s.tile_x, self.s.tile_y = self._tile_pos.x(), self._tile_pos.y()
            self._tile_set_anchor()
        self._tile_apply_geometry()

    def _tile_stop(self):
        self._tile_anim.stop()
        self._tk_target = self._tk
        self._tile_press = None
        self._t_hover = self._t_away = None

    # opening / closing -------------------------------------------------------
    def _tile_set_target(self, target):
        if self._tk_target == target and (self._tile_anim.isActive() or self._tk == target):
            return
        self._tk_target = target
        self._tk_from = self._tk
        self._tk_t0 = time.perf_counter()
        self._tk_dur = 0.30 if target > self._tk else 0.26
        self._tile_anim.start()

    def _prepare_open(self):
        """The mouse is on the tile: draw the calendar now, so that the first frames of the animation do not wait for it."""
        if self._tile_on() and self._tk <= 0.0:
            self._layer(self.theme)

    def _tile_open(self):
        if not self._tile_on() or self.user_hidden:
            return
        if self._tk <= 0.0:
            self._tile_set_anchor()
            self.scroll_to(0, smooth=False)                            # it always opens at the top
        self._t_hover = self._t_away = None
        self._out_click = False
        self._was_down = self._button_down()
        winapi.left_pressed_since()                                    # forget the click that opened it
        self._t_open_at = time.monotonic()
        self._tile_set_target(1.0)

    def _tile_close(self):
        self._t_hover = self._t_away = None
        self._out_click = False
        self._tile_set_target(0.0)

    def _tile_step(self):
        pr = (time.perf_counter() - self._tk_t0) / self._tk_dur
        if pr >= 1.0:
            self._tk = self._tk_target
            self._tile_anim.stop()
        else:
            e = _ease_out(pr) if self._tk_target > self._tk_from else _ease_in_out(pr)
            self._tk = self._tk_from + (self._tk_target - self._tk_from) * e
        self._tile_apply_geometry()

    def _button_down(self):
        """Is the primary mouse button held down right now?"""
        v = winapi.left_button_down()
        return bool(QApplication.mouseButtons() & Qt.MouseButton.LeftButton) if v is None else v

    def _clear_stale_drag(self):
        """A press on an empty spot starts a window drag; when the button is up again without any move, Windows
        reports nothing, so the drag flag would stay on (the tile-mode calendar then never closed). Clear it."""
        if self._drag_started and not self._button_down():
            self._drag_started = False

    def _clear_stale_press(self):
        """A press whose release never reached us (a popup took the mouse) would keep the calendar open for good.
        Forget it once the button has been up for a moment (not at once: the release event may still be queued)."""
        if self._press_pos is not None and time.monotonic() - getattr(self, "_press_t", 0.0) > 0.6 \
                and not self._button_down():
            self._press_pos = None

    def _tile_check(self):
        """Every 30 ms: open after the mouse rested on the tile; close after it has been away for the hide-delay."""
        if not self._tile_on() or self.user_hidden or not self.isVisible():
            return
        self._clear_stale_drag()
        self._clear_stale_press()
        cur, g = QCursor.pos(), self._tile_visible_rect()
        if self._tk_target <= 0.0:                                   # the tile (or closing)
            pressed = self._button_down()
            if self._park is not None and cur != self._park:
                self._park = None                                    # the pointer moved: hovering counts again
            if self._park is None and g.contains(cur) and not pressed \
                    and winapi.window_under_cursor(int(self.winId())):
                if self._tk > 0.0:
                    self._tile_open()                                # the mouse came back while it was closing
                elif self._t_hover is None:
                    self._t_hover = time.monotonic()
                    self._prepare_open()
                elif time.monotonic() - self._t_hover >= TILE_DWELL:
                    self._tile_open()
            else:
                self._t_hover = None
        elif self._tk >= 1.0:                                        # the full calendar is open
            over = self._pointer_on(cur, g)
            dialog_open = self._dialog_open()
            popup = QApplication.activePopupWidget() is not None
            if self._touch and self._touch_check(
                    cur, g, dialog_open or popup or self._press_pos is not None or self._drag_started):
                self._was_down = self._button_down()
                return
            # a click somewhere else (another program, the desktop, the taskbar) closes it at once, like a flyout
            down = self._button_down()
            quick = winapi.left_pressed_since()                    # a click too quick for the 30 ms check
            if (down and not self._was_down or quick and not down) and not over and not dialog_open and not popup \
                    and self._press_pos is None and not self._drag_started:
                self._out_click = True
            self._was_down = down
            if self._out_click and not down:
                self._out_click = False
                self._tile_close()
                return
            busy = (over or dialog_open or popup or self._press_pos is not None or self._drag_started)
            if busy:
                self._t_away = None
            elif self._t_away is None:
                self._t_away = time.monotonic()
            elif time.monotonic() - self._t_away >= self.s.hide_delay:
                self._tile_close()
            if not over:
                self._stuck_diag(cur, g, dialog_open, popup)

    def _note_input(self, e):
        """Remember whether the calendar is being used with a finger (mouse events made from a touch)."""
        touch = False
        try:
            dev = e.pointingDevice()
            touch = dev is not None and dev.type() == QInputDevice.DeviceType.TouchScreen
            touch = touch or e.source() != Qt.MouseEventSource.MouseEventNotSynthesized
        except Exception:  # noqa: BLE001
            pass
        if touch:
            self._touch, self._touch_t, self._touch_cur = True, time.monotonic(), QCursor.pos()
        elif e.type() != QEvent.Type.MouseMove or self._touch_cur is None or QCursor.pos() != self._touch_cur:
            self._touch = False                                        # a real mouse is used
        self._park = None

    def _touch_check(self, cur, g, busy):
        """The open calendar after a tap: the pointer stays where the finger was, so hovering means nothing.
        A tap (or the mouse) somewhere else shrinks it at once; no tap on it for TOUCH_IDLE seconds shrinks it too.
        Returns True when it handled this check."""
        now = time.monotonic()
        if busy:
            self._touch_t = now
            return True
        if cur != self._touch_cur and now - getattr(self, "_moved_t", 0.0) < 0.6:
            self._touch_cur, self._touch_t = QPoint(cur), now          # the calendar is being dragged by a finger
            return True
        if cur != self._touch_cur:
            if g.contains(cur):
                self._touch = False                                    # the mouse moved on the calendar
                return False
            self._touch = False
            self._tile_close()                                         # a tap (or the mouse) somewhere else
            return True
        if now - self._touch_t >= max(TOUCH_IDLE, self.s.hide_delay):
            self._touch = False
            self._park = QPoint(cur)
            self._tile_close()
        return True

    def _pointer_on(self, cur, g):
        """Is the mouse really on the calendar g? Not when another program's window or the taskbar is under it (a
        tall calendar can reach under the taskbar: the mouse on the taskbar kept it open for good)."""
        if not g.adjusted(-6, -6, 6, 6).contains(cur):
            return False
        return not winapi.covered_by_other_program(taskbar_covers=True)

    @staticmethod
    def _dialog_open():
        """A window of ours that the user is working in (a reminder popup or a minimised window does not count)."""
        for w in QApplication.topLevelWidgets():
            if isinstance(w, QDialog) and w.isVisible() and not w.isMinimized() \
                    and getattr(w, "keeps_calendar_open", True):
                return True
        return False

    def _guarded(self, fn):
        """Run a hover check; an error in it must not leave the calendar open for good: log it and carry on."""
        try:
            fn()
        except Exception:  # noqa: BLE001
            import traceback
            self._debug_log("hover check failed:\n" + traceback.format_exc())
            if self._tile_on() and self._tk >= 1.0 and not self.geometry().contains(QCursor.pos()):
                self._tile_close()

    def _stuck_diag(self, cur, g, dialog_open, popup):
        """The mouse is away but the calendar stays open for long: write down why (tile-debug.log in the data
        folder), at most every 30 s, so a "stays open" report can be traced."""
        if self._t_away is not None and time.monotonic() - self._t_away < self.s.hide_delay + 8:
            return
        if self._t_away is None and not (dialog_open or popup or self._press_pos is not None or self._drag_started):
            return
        now = time.monotonic()
        if now - self._diag_t < 30:
            return
        self._diag_t = now
        dlgs = [type(w).__name__ for w in QApplication.topLevelWidgets() if isinstance(w, QDialog) and w.isVisible()]
        self._debug_log(f"open with the mouse away: cursor={cur.x()},{cur.y()} rect={g.x()},{g.y()},{g.width()}x"
                        f"{g.height()} dialogs={dlgs} popup={popup} press={self._press_pos is not None} "
                        f"drag={self._drag_started} button={self._button_down()} t_away={self._t_away} "
                        f"hide_delay={self.s.hide_delay} tk={self._tk}/{self._tk_target}")

    def _debug_log(self, text):
        try:
            from .util import data_dir
            path = data_dir() / "tile-debug.log"
            if path.exists() and path.stat().st_size > 200_000:
                path.unlink()
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {text}\n")
        except Exception:  # noqa: BLE001
            pass

    def _tile_mouse_move(self, e):
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("")
        if (self._tile_press is not None and self._tk <= 0.0 and (e.buttons() & Qt.MouseButton.LeftButton)
                and (e.position() - self._tile_press).manhattanLength() > 6):
            self._tile_press = None
            if not self.s.locked and self.windowHandle() is not None:
                self._drag_started = True
                self.windowHandle().startSystemMove()

    # moving the tile / the open calendar by hand ----------------------------------
    def _tile_user_moved(self):
        self._moved_t = time.monotonic()                               # (a finger dragging the calendar moves the pointer)
        if self._tk <= 0.0 and self._tk_target <= 0.0:
            self._tile_pos = self.pos()
        elif self._tk >= 1.0:
            self._tile_pos = self._tile_pos_from_open(self.geometry())
        else:
            return
        if self._drag_started and self.s.position != "custom":
            self.s.position = "custom"
            self.ss.save()
        self._glass_timer.start(60)
        self._save_pos_timer.start(500)

    def _tile_save_position(self):
        self._drag_started = False
        if not self.isVisible() or self._tile_pos is None:
            return
        if self._tk <= 0.0 and self._tk_target <= 0.0:
            fixed = self._tile_clamp(self._tile_pos)
            if fixed != self._tile_pos:
                self._tile_pos = fixed
                self._tile_apply_geometry()
        elif self._tk >= 1.0:
            self._tile_pos = self._tile_clamp(self._tile_pos)
            self._tile_apply_geometry()                              # also pulls a dragged calendar back into view
        else:
            return
        self.s.tile_x, self.s.tile_y = self._tile_pos.x(), self._tile_pos.y()
        self.ss.save()

    # drawing the tile ---------------------------------------------------------------
    def _tline(self, p, txt, px, weight, color, rect, rtl, minpx=8):
        """One centred line of text, made smaller if it does not fit the width."""
        f = make_font(px, weight)
        fm = QFontMetrics(f)
        while px > minpx and fm.horizontalAdvance(txt) > rect.width():
            px -= 1
            f = make_font(px, weight)
            fm = QFontMetrics(f)
        p.setFont(f)
        p.setPen(color)
        p.setLayoutDirection(Qt.LayoutDirection.RightToLeft if rtl else Qt.LayoutDirection.LeftToRight)
        p.drawText(rect, int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextSingleLine), txt)

    def _draw_tile(self, p, t, R):
        """Today's date on the tile R: day number, month name, weekday (256 px: also the other two calendars)."""
        cal, d, adj = self.cal, self.today, self.s.hijri_adjust
        y, m, dd = calview.ymd(cal, d, adj)
        rtl = cal != "gregorian"
        text, sub = qcolor(t.text), qcolor(t.sub)
        accent = self._on_theme(self._accent())
        W, x0, y0 = R.width(), R.x(), R.y()
        month, num, wd = calview.month_name(cal, m), calview.num(cal, dd), self._weekday(cal, d)
        if W < 200:                                                  # 96 px
            self._tline(p, month, 14, QFont.Weight.DemiBold, sub, QRectF(x0 + 6, y0 + 7, W - 12, 20), rtl)
            self._tline(p, num, 46, QFont.Weight.Bold, accent, QRectF(x0, y0 + 24, W, 50), rtl)
            self._tline(p, wd, 14, QFont.Weight.Medium, text, QRectF(x0 + 6, y0 + W - 27, W - 12, 20), rtl)
            return
        self._tline(p, month, 28, QFont.Weight.Bold, text, QRectF(x0 + 16, y0 + 12, W - 32, 38), rtl)       # 256 px
        self._tline(p, num, 100, QFont.Weight.Bold, accent, QRectF(x0, y0 + 46, W, 106), rtl)
        self._tline(p, wd, 21, QFont.Weight.Medium, sub, QRectF(x0 + 16, y0 + 148, W - 32, 30), rtl)
        p.setPen(QPen(qcolor(t.line), 1))
        p.drawLine(QPointF(x0 + 28, y0 + 186), QPointF(x0 + W - 28, y0 + 186))
        c1, c2 = calview.others(cal)
        for c, (dy, hh, px, col) in zip((c1, c2), ((192, 28, 17, text), (220, 26, 15, sub))):
            txt, rx = self._fmt_date(c, d)
            self._tline(p, txt, px, QFont.Weight.Medium, col, QRectF(x0 + 12, y0 + dy, W - 24, hh), rx)
