"""Headless test of the wallpaper accent colour (palette, switch, widget / dialogs / tray). Usage: python tests/test_accent.py [outdir]"""
import colorsys
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ROZNEGAR_DATA"] = tempfile.mkdtemp()
os.environ["MAWAQIT_NO_FIRSTRUN"] = "1"           # (the 1.5 first-run questions have their own test)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import themes  # noqa: E402
from app.controller import Controller  # noqa: E402
from app.dialogs import SettingsDialog  # noqa: E402
from app.util import resource_path  # noqa: E402


def image(*parts):
    img = QImage(400, 300, QImage.Format.Format_RGB32)
    img.fill(QColor(parts[0]))
    p = QPainter(img)
    for col, rect in parts[1:]:
        p.fillRect(QRect(*rect), QColor(col))
    p.end()
    return img


def hls(hexcol):
    c = QColor(hexcol)
    return colorsys.rgb_to_hls(c.redF(), c.greenF(), c.blueF())


class S:                                   # a stand-in for the settings
    theme, theme_mode, accent, accent_follow = "minimal", "light", "#F5B700", None


def main(outdir=None):
    app = QApplication(sys.argv)
    for n in ("Regular", "Medium", "SemiBold", "Bold"):
        QFontDatabase.addApplicationFont(str(resource_path(f"fonts/Vazirmatn-{n}.ttf")))
    app.setFont(QFont("Vazirmatn", 10))

    # --- palette: a second vivid colour wins; one colour gives a more vivid version; grey gives none
    main_rgb, acc = themes.palette(image("#1F3A5F", ("#E8742A", (0, 0, 120, 300))))
    assert acc and abs(acc[0] - hls("#E8742A")[0]) < 0.03, acc               # orange next to the blue
    main_rgb, acc = themes.palette(image("#3C6E71"))
    assert acc and abs(acc[0] - hls("#3C6E71")[0]) < 0.03 and acc[1] >= 0.65, acc
    _, acc = themes.palette(image("#808080"))
    assert acc is None
    _, acc = themes.palette(image("#20304C", ("#2A3C5E", (0, 0, 200, 300))))   # a second colour too close to the background
    assert acc and abs(acc[0] - hls("#20304C")[0]) < 0.04

    # --- the switch: own setting, off by default (1.5: no wallpaper-colour themes any more)
    s = S()
    themes.set_wallpaper_color((30, 44, 70), (0.07, 0.8))
    assert not themes.accent_follows(s) and themes.effective_accent(s) == "#F5B700"
    s.accent_follow = True                                                    # works with any theme
    assert themes.accent_follows(s) and themes.effective_accent(s) != "#F5B700"
    d, l_ = hls(themes.effective_accent(s, True)), hls(themes.effective_accent(s, False))
    assert l_[1] < d[1]                                                       # lighter on dark, deeper on light
    s.accent_follow = False
    assert themes.effective_accent(s) == "#F5B700"
    s.accent = ""                                                             # no own colour: the theme's accent
    assert themes.effective_accent(s) == "#%02X%02X%02X" % themes.resolve("minimal", "light").accent[:3]
    s.accent = "#F5B700"
    themes.set_wallpaper_color(None, None)                                    # no wallpaper colour: the chosen accent
    s.accent_follow = None
    assert themes.effective_accent(s) == "#F5B700"

    # --- the app: widget, dialogs and tray take the wallpaper's accent
    wall = Path(tempfile.mkdtemp()) / "w.png"
    image("#1F3A5F", ("#E8742A", (0, 0, 700, 1080))).scaled(1920, 1080).save(str(wall))
    os.environ["ROZNEGAR_WALLPAPER"] = str(wall)
    ctrl = Controller(app)
    w, ss = ctrl.widget, ctrl.ss.data
    ss.theme, ss.theme_mode, ss.accent_follow = "minimal", "dark", True
    ctrl._settings_changed()
    w.grab()
    app.processEvents()
    acc = w._accent()
    assert acc.name().upper() != "#F5B700" and 0.03 < hls(acc.name())[0] < 0.12, acc.name()   # orange hue
    from app import style
    assert themes.effective_accent(ss, True).upper() in style.build_qss(True, themes.effective_accent(ss, True), False).upper()
    assert themes.accent_from_wallpaper(ss)
    dlg = SettingsDialog(ctrl)
    dlg.changed.connect(ctrl._settings_changed)
    assert dlg.cb_accent_wall.isChecked() and not dlg.b_accent.isEnabled()
    dlg.cb_accent_wall.setChecked(False)
    assert ss.accent_follow is False and dlg.b_accent.isEnabled()
    own = "#%02X%02X%02X" % themes.resolve("minimal", "dark").accent[:3]
    assert w._accent().name().upper() == own         # the theme's own accent
    dlg.cb_accent_wall.setChecked(True)
    assert ss.accent_follow is True and w._accent().name().upper() != own
    dlg.close()
    if outdir:
        out = Path(outdir)
        out.mkdir(parents=True, exist_ok=True)
        os.environ["ROZNEGAR_WALLPAPER"] = str(wall)
        ss.accent_follow = True
        ctrl._settings_changed()
        w._tile_pos = None
        w.grab().save(str(out / "accent_wall.png"))
        ss.accent_follow = False
        ctrl._settings_changed()
        w.grab().save(str(out / "accent_fixed.png"))
    print("accent test OK")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
