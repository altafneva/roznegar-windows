"""Modern (Windows 11 / Fluent-like) look for all dialogs and menus: rounded cards, flat inputs with an accent
underline, pill tabs, thin scroll bars. Follows the widget theme (light / dark) and the accent color."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QApplication, QDialog

from . import themes, winapi
from .themes import effective_accent
from .util import resource_path



def _hex(t) -> str:
    return "#%02X%02X%02X" % tuple(int(c) for c in t[:3])


def ui_palette(t) -> dict:
    """The dialog colours of a Theme (1.6: every window takes the colours of the chosen theme)."""
    base, text, sub = _hex(t.base), _hex(t.text), _hex(t.sub)
    if themes.follows_wall(t.key):                     # these keep translucent white / tinted parts: make them solid
        sub = _mix(text, base, 0.30)
        card = _mix(base, "#FFFFFF", 0.07 if t.dark else 0.62)
        line = _mix(base, text, 0.18)
    else:
        card = _hex(t.card)
        line = _mix(base, _hex(t.gold), 0.42) if t.ornate else _mix(base, text, 0.13)
    inbg = _mix(card, "#FFFFFF", 0.45) if not t.dark else _mix(card, "#000000", 0.16)
    return dict(bg=base, card=card, cardline=line, text=text, sub=sub, dis=_mix(sub, base, 0.45), inbg=inbg,
                inline=_mix(card, _hex(t.gold), 0.40) if t.ornate else _mix(card, text, 0.18),
                btn=_mix(card, text, 0.045) if not t.dark else _mix(card, "#FFFFFF", 0.06),
                btnhover=_mix(card, text, 0.09), btnpress=_mix(card, text, 0.15), btnline=line,
                hover="rgba(255,255,255,0.08)" if t.dark else "rgba(60,40,20,0.06)",
                groove=_mix(base, text, 0.22), check=_mix(sub, card, 0.2), chev="d" if t.dark else "l",
                menu=_mix(card, "#FFFFFF", 0.3) if not t.dark else card, danger=_hex(t.holiday))


TEMPLATE = """
QDialog { background: @bg@; color: @text@; }
QDialog QLabel { background: transparent; color: @text@; }
QDialog QLabel[hint="true"] { color: @sub@; }
QDialog QScrollArea { background: transparent; border: none; }
QDialog QScrollArea > QWidget > QWidget { background: transparent; }
QDialog QWidget:disabled { color: @dis@; }

QDialog QGroupBox { background: @card@; border: 1px solid @cardline@; border-radius: 10px;
    margin-top: 28px; padding: 14px 12px 10px 12px; font-weight: 600; }
QDialog QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top @side@; padding: 0 6px;
    color: @text@; font-size: 14px; }
QDialog QGroupBox QLabel, QDialog QGroupBox QCheckBox, QDialog QGroupBox QRadioButton { font-weight: 400; }

QDialog QPushButton { background: @btn@; color: @text@; border: 1px solid @btnline@; border-radius: 9px;
    padding: 6px 18px; min-height: 22px; }
QDialog QPushButton:hover { background: @btnhover@; }
QDialog QPushButton:pressed { background: @btnpress@; color: @sub@; }
QDialog QPushButton:disabled { color: @dis@; background: transparent; }
QDialog QPushButton:default, QDialog QPushButton[primary="true"] { background: @prim@; color: @onprim@;
    border: 1px solid @accent@; font-weight: 600; }
QDialog QPushButton:default:hover, QDialog QPushButton[primary="true"]:hover { background: @prim_hover@; }
QDialog QPushButton:default:pressed, QDialog QPushButton[primary="true"]:pressed { background: @prim_press@; }
QDialog QPushButton[danger="true"] { color: @danger@; }
QDialog QPushButton[primary="true"]:disabled, QDialog QPushButton[danger="true"]:disabled { color: @dis@;
    background: transparent; border: 1px solid @btnline@; }
QDialog QPushButton[chip="true"] { border-radius: 9px; padding: 6px 14px; background: @btn@; }
QDialog QPushButton[chip="true"]:hover { border-color: @accent@; }
QDialog QPushButton[chip="true"]:checked { background: @accent_soft@; border: 1.5px solid @accent@; font-weight: 600; }
QDialog QLabel[danger="true"] { color: @danger@; font-weight: 600; }

QDialog QLineEdit, QDialog QPlainTextEdit, QDialog QTextEdit, QDialog QKeySequenceEdit,
QDialog QComboBox, QDialog QAbstractSpinBox {
    background: @inbg@; color: @text@; border: 1px solid @inline@;
    border-radius: 9px; padding: 5px 10px; selection-background-color: @accent@; selection-color: @onaccent@; }
QDialog QLineEdit:focus, QDialog QPlainTextEdit:focus, QDialog QTextEdit:focus, QDialog QComboBox:focus,
QDialog QAbstractSpinBox:focus { border: 1.5px solid @accent@; }
QDialog QLineEdit:disabled, QDialog QComboBox:disabled, QDialog QAbstractSpinBox:disabled { background: transparent; }

QDialog QComboBox { padding-@pad_side@: 32px; min-height: 22px; }
QDialog QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: center @dd_side@; width: 28px;
    border: none; background: transparent; }
QDialog QComboBox::down-arrow { image: url(@ui@/down_@chev@.png); width: 12px; height: 12px; }
QDialog QComboBox QAbstractItemView { background: @menu@; color: @text@; border: 1px solid @cardline@;
    border-radius: 8px; padding: 4px; outline: none; selection-background-color: @accent_soft@;
    selection-color: @text@; }
QDialog QComboBox QAbstractItemView::item { min-height: 28px; padding: 0 10px; border-radius: 5px; }
QDialog QComboBox QAbstractItemView::item:hover { background: @hover@; }

QDialog QAbstractSpinBox { padding-@pad_side@: 26px; min-width: 56px; }
QDialog QAbstractSpinBox::up-button { subcontrol-origin: border; subcontrol-position: top @dd_side@; width: 22px;
    border: none; background: transparent; margin-top: 3px; }
QDialog QAbstractSpinBox::down-button { subcontrol-origin: border; subcontrol-position: bottom @dd_side@; width: 22px;
    border: none; background: transparent; margin-bottom: 3px; }
QDialog QAbstractSpinBox::up-arrow { image: url(@ui@/up_@chev@.png); width: 10px; height: 10px; }
QDialog QAbstractSpinBox::down-arrow { image: url(@ui@/down_@chev@.png); width: 10px; height: 10px; }

QDialog QCheckBox, QDialog QRadioButton { spacing: 10px; background: transparent; color: @text@; }
QDialog QCheckBox::indicator, QDialog QAbstractItemView::indicator { width: 18px; height: 18px; border-radius: 5px; border: 1.5px solid @check@;
    background: transparent; }
QDialog QCheckBox::indicator:hover, QDialog QAbstractItemView::indicator:hover { border-color: @text@; }
QDialog QCheckBox::indicator:checked, QDialog QAbstractItemView::indicator:checked { background: @accent@; border: 1.5px solid @accent@;
    image: url(@ui@/check.png); }
QDialog QCheckBox::indicator:disabled, QDialog QAbstractItemView::indicator:disabled { border-color: @dis@; }
QDialog QRadioButton::indicator { width: 18px; height: 18px; border-radius: 10px; border: 1.5px solid @check@;
    background: transparent; }
QDialog QRadioButton::indicator:checked { background: @accent@; border: 1.5px solid @accent@;
    image: url(@ui@/dot.png); }

QDialog QSlider::groove:horizontal { height: 4px; background: @groove@; border-radius: 2px; }
QDialog QSlider::sub-page:horizontal { background: @accent@; border-radius: 2px; }
QDialog QSlider::add-page:horizontal { background: @groove@; border-radius: 2px; }
QDialog QSlider::handle:horizontal { width: 10px; height: 10px; border: 4px solid @card@; background: @accent@;
    border-radius: 9px; margin: -7px 0; }

QDialog QTabWidget::pane { border: none; background: transparent; top: 6px; }
QDialog QTabBar { background: transparent; }
QDialog QTabBar::tab { background: transparent; color: @sub@; padding: 8px 18px; margin: 0 3px; border-radius: 7px; }
QDialog QTabBar::tab:hover { background: @hover@; color: @text@; }
QDialog QTabBar::tab:selected { background: @card@; color: @text@; font-weight: 600; border: 1px solid @cardline@; }

QDialog QListWidget, QDialog QTableWidget, QDialog QListView, QDialog QTreeView { background: @card@; color: @text@;
    border: 1px solid @cardline@; border-radius: 10px; padding: 4px; outline: none; gridline-color: transparent;
    alternate-background-color: transparent; }
QDialog QListWidget::item, QDialog QTableWidget::item { padding: 6px 8px; border-radius: 6px; }
QDialog QListWidget::item:hover, QDialog QTableWidget::item:hover { background: @hover@; }
QDialog QListWidget::item:selected, QDialog QTableWidget::item:selected { background: @accent_soft@; color: @text@; }
QDialog QHeaderView::section { background: transparent; color: @sub@; border: none; padding: 6px 8px;
    font-weight: 600; }
QDialog QTableCornerButton::section { background: transparent; border: none; }

QDialog QScrollBar:vertical { background: transparent; width: 12px; margin: 2px; }
QDialog QScrollBar::handle:vertical { background: @groove@; border-radius: 4px; min-height: 36px; margin: 0 2px; }
QDialog QScrollBar::handle:vertical:hover { background: @check@; }
QDialog QScrollBar:horizontal { background: transparent; height: 12px; margin: 2px; }
QDialog QScrollBar::handle:horizontal { background: @groove@; border-radius: 4px; min-width: 36px; margin: 2px 0; }
QDialog QScrollBar::handle:horizontal:hover { background: @check@; }
QDialog QScrollBar::add-line, QDialog QScrollBar::sub-line { width: 0; height: 0; background: none; border: none; }
QDialog QScrollBar::add-page, QDialog QScrollBar::sub-page { background: none; }

QDialog QFrame[frameShape="4"], QDialog QFrame[frameShape="5"] { color: @cardline@; background: @cardline@; }
QDialog QProgressBar { background: @groove@; border: none; border-radius: 4px; height: 8px; text-align: center; }
QDialog QProgressBar::chunk { background: @accent@; border-radius: 4px; }
QDialog QToolButton { background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 4px; color: @text@; }
QDialog QToolButton:hover { background: @hover@; }

QComboBox QAbstractItemView, QCompleter QAbstractItemView, QListView#qt_completer_popup {
    background: @menu@; color: @text@; selection-background-color: @accent_soft@; selection-color: @text@; }
QMessageBox, QInputDialog { background: @bg@; color: @text@; }
QMessageBox QLabel { color: @text@; }
QMenu#mawaqitMenu { background: transparent; border: none; padding: 9px; }
QMenu#mawaqitMenu::item { padding: 7px 14px 7px 14px; border-radius: 8px; margin: 1px 2px; color: @text@; background: transparent; }
QMenu#mawaqitMenu::item:selected { background: @accent_soft@; }
QMenu#mawaqitMenu::icon { padding-left: 10px; padding-right: 10px; }
QMenu { background: @menu@; color: @text@; border: 1px solid @cardline@; border-radius: 10px; padding: 5px; }
QMenu::item { padding: 7px 26px; border-radius: 6px; margin: 1px 2px; }
QMenu::item:selected { background: @hover@; }
QMenu::item:disabled { color: @dis@; }
QMenu::separator { height: 1px; background: @cardline@; margin: 5px 8px; }
QToolTip { background: @menu@; color: @text@; border: 1px solid @cardline@; border-radius: 6px; padding: 5px 8px; }
"""


def _lum(hex_):
    h = hex_.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.299 * r + 0.587 * g + 0.114 * b


def _mix(hex_, other, t):
    h, o = hex_.lstrip("#"), other.lstrip("#")
    c = [round(int(h[i:i + 2], 16) * (1 - t) + int(o[i:i + 2], 16) * t) for i in (0, 2, 4)]
    return "#%02X%02X%02X" % tuple(c)


def _good_accent(accent: str) -> str:
    return accent if (accent or "").startswith("#") and len(accent) == 7 else "#2BA7A0"


def build_qss(dark: bool, accent: str, rtl: bool, theme=None) -> str:
    theme = theme or themes.VARIANTS[("minimal", dark)]
    pal = ui_palette(theme)
    accent = _good_accent(accent)
    pal["accent"] = accent
    pal["onaccent"] = "#1A1A1A" if _lum(accent) > 160 else "#FFFFFF"
    if theme.key == "minimal":                         # Minimal's main buttons are softly tinted, not filled
        pal["prim"], pal["onprim"] = _mix(pal["card"], accent, 0.20), pal["text"]
    else:
        pal["prim"], pal["onprim"] = accent, pal["onaccent"]
    pal["prim_hover"] = _mix(pal["prim"], "#FFFFFF" if dark else "#000000", 0.10)
    pal["prim_press"] = _mix(pal["prim"], "#000000" if dark else "#FFFFFF", 0.18)
    h = accent.lstrip("#")
    pal["accent_soft"] = "rgba(%d,%d,%d,%s)" % (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), "0.32" if dark else "0.20")
    pal["side"] = "right" if rtl else "left"           # group-box title side
    pal["dd_side"] = "left" if rtl else "right"        # combo / spin arrows
    pal["pad_side"] = "left" if rtl else "right"       # room for the arrows
    pal["ui"] = str(resource_path("assets/ui")).replace("\\", "/")
    out = TEMPLATE
    for k, v in pal.items():
        out = out.replace(f"@{k}@", v)
    return out


def build_palette(dark: bool, accent: str, theme=None):
    """A full palette in the dialog colours (so nothing falls back to black text on a dark background)."""
    from PySide6.QtGui import QColor, QPalette
    pal = ui_palette(theme or themes.VARIANTS[("minimal", dark)])
    accent = _good_accent(accent)
    P = QPalette()
    R = QPalette.ColorRole
    for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive, QPalette.ColorGroup.Disabled):
        dis = group == QPalette.ColorGroup.Disabled
        txt = QColor(pal["dis"] if dis else pal["text"])
        P.setColor(group, R.Window, QColor(pal["bg"]))
        P.setColor(group, R.WindowText, txt)
        P.setColor(group, R.Base, QColor(pal["inbg"]))
        P.setColor(group, R.AlternateBase, QColor(pal["card"]))
        P.setColor(group, R.Text, txt)
        P.setColor(group, R.Button, QColor(pal["btn"]))
        P.setColor(group, R.ButtonText, txt)
        P.setColor(group, R.BrightText, QColor("#FFFFFF"))
        P.setColor(group, R.ToolTipBase, QColor(pal["menu"]))
        P.setColor(group, R.ToolTipText, QColor(pal["text"]))
        P.setColor(group, R.PlaceholderText, QColor(pal["sub"]))
        P.setColor(group, R.Highlight, QColor(accent))
        P.setColor(group, R.HighlightedText, QColor("#1A1A1A" if _lum(accent) > 160 else "#FFFFFF"))
        P.setColor(group, R.Link, QColor(accent))
        for role, key in ((R.Light, "btnhover"), (R.Midlight, "btnline"), (R.Mid, "groove"), (R.Dark, "cardline"),
                          (R.Shadow, "bg")):
            P.setColor(group, role, QColor(pal[key]))
    return P


class _DialogPolish(QObject):
    """Title bar of every window in the theme's colours (Windows 11; only dark / light on Windows 10)."""

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Show and isinstance(obj, QDialog) and obj.isWindow():
            paint_caption(obj)
        return False


def paint_caption(dlg):
    try:
        t = current_theme()
        pal = ui_palette(t)
        hwnd = int(dlg.winId())
        winapi.set_dark_titlebar(hwnd, t.dark)
        winapi.set_caption_colors(hwnd, pal["bg"], pal["text"], pal["cardline"])
    except Exception:  # noqa: BLE001
        pass


# what the windows are drawn with right now (set by apply(); the painted parts in look.py read it)
_now = {"theme": None, "accent": "#2BA7A0"}


def current_theme():
    return _now["theme"] or themes.VARIANTS[(themes.DEFAULT_THEME, False)]


def current_accent() -> str:
    return _now["accent"]


def ui_accent(s, theme) -> str:
    """Accent of the app's windows: the user's own or the wallpaper's, else the one of the theme's page designs."""
    if not getattr(s, "accent", "") and not themes.accent_follows(s):
        own = {("yaqut", False): "#B07D3C", ("yaqut", True): "#DBA06A", ("minimal", False): "#2F7F78",
               ("minimal", True): "#4FB3A8"}.get((theme.key, theme.dark))
        if own:
            return own
    return effective_accent(s, theme.dark)


_polish = None


def system_dark(app=None) -> bool:
    """Whether Windows (or the OS) is currently in dark mode."""
    try:
        from PySide6.QtCore import Qt
        hints = (app or QApplication.instance()).styleHints()
        sch = hints.colorScheme()
        if sch != Qt.ColorScheme.Unknown:
            return sch == Qt.ColorScheme.Dark
    except Exception:
        pass
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except Exception:
        return False


def ui_dark(app, ss) -> bool:
    m = getattr(ss.data, "ui_theme", "widget")
    if m == "widget":                                  # 1.5 default: the same version as the widget (auto by the sun)
        return themes.current(ss.data).dark
    return system_dark(app) if m == "system" else m == "dark"


_watched = False


def apply(app: QApplication, ss) -> None:
    """(Re)apply the look; call at start and whenever theme / accent / language changes."""
    global _polish
    from . import i18n
    global _watched
    dark = ui_dark(app, ss)
    theme = themes.resolve(getattr(ss.data, "theme", themes.DEFAULT_THEME), "dark" if dark else "light")
    accent = ui_accent(ss.data, theme)
    _now["theme"], _now["accent"] = theme, accent
    # Windows 11's own style ("windows11") paints some parts (combo-box lists, group titles, item views) with the
    # system palette and ignores the style sheet, which gave black text on the dark dialogs. Fusion follows the
    # style sheet everywhere; the palette below covers anything still drawn from it (pop-ups, message boxes).
    try:
        if app.style().name().lower() != "fusion":
            app.setStyle("Fusion")
    except Exception:
        pass
    app.setPalette(build_palette(dark, accent, theme))
    app.setStyleSheet(build_qss(dark, accent, i18n.is_fa(), theme))
    for w in app.topLevelWidgets():
        if isinstance(w, QDialog) and w.isVisible():
            paint_caption(w)
    if not _watched:
        _watched = True
        try:   # follow the system when Windows switches between light and dark
            app.styleHints().colorSchemeChanged.connect(
                lambda *_: apply(app, ss) if getattr(ss.data, "ui_theme", "") == "system" else None)
        except Exception:
            pass
    if _polish is None and getattr(app, "_nowheel", None) is None:      # (that filter paints the title bars as well)
        _polish = _DialogPolish(app)
        app.installEventFilter(_polish)
