"""Headless preview: renders the widget to PNG files (used for checking the look without Windows).

Usage: python tests/render_preview.py <wallpaper.jpg> <output_dir>
"""
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
tmp = tempfile.mkdtemp()
os.environ["ROZNEGAR_DATA"] = tmp
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtGui import QFont, QFontDatabase  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import i18n  # noqa: E402
from app.notes import NoteStore  # noqa: E402
from app.repeat import make_rule  # noqa: E402
from app.settings import SettingsStore  # noqa: E402
from app.util import resource_path  # noqa: E402
from app.widget import CalendarWidget  # noqa: E402


class PreviewWidget(CalendarWidget):
    def _wallpaper_path(self):
        return WALL

    def _screen_rect(self):
        return QRect(0, 0, 1920, 1200)


WALL = ""


def main(wall, out):
    global WALL
    WALL = wall
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv)
    for n in ("Regular", "Medium", "SemiBold", "Bold"):
        QFontDatabase.addApplicationFont(str(resource_path(f"fonts/Vazirmatn-{n}.ttf")))
    app.setFont(QFont("Vazirmatn", 10))

    ss = SettingsStore(Path(tmp) / "settings.json")
    ss.data.wallpaper_path = wall
    store = NoteStore(Path(tmp) / "notes.json")
    store.add(date(2026, 11, 3), "جلسه‌ی ساعت ۹ صبح", color="#E5484D", highlight="full")
    n = store.add(date(2026, 11, 12), "تولد دوست", make_rule("years", date(2026, 11, 12), origin=1996), color="#46B96B")
    store.add(date(2026, 11, 12), "یادآوری دوم همین روز", items=["خرید کیک", "کادو"], highlight="dot")
    d = store.add(date(2026, 11, 5), "قرص (هر روز)", make_rule("days", date(2026, 11, 5), n=1), color="#4C8DF6", highlight="none")
    store.set_done(d, date(2026, 11, 5), True)
    store.add(date(2026, 11, 28), "سالگرد قمری", "hijri", highlight="dot")
    store.add(date(2026, 11, 7), "یادداشت امروز با متن خیلی طولانی که باید در انتهای خط کوتاه شود و ادامه پیدا نکند", "hijri",
              color="#8E6BE8")
    store.add(date(2026, 11, 20), "جلسه (اولین جمعه)", make_rule("nth_weekday", date(2026, 11, 6), nth=3, wd=6))

    w = PreviewWidget(ss, store)
    w.show()
    w.move(1920 - w.width() - 44, 34)
    app.processEvents()
    for theme in ("mawaqit", "dark_glass", "light_glass", "dark_solid", "light_solid"):
        ss.data.theme = theme
        w.apply_settings()
        app.processEvents()
        w.grab().save(str(out / f"widget_{theme}.png"))

    # composite on the full wallpaper to see the real look
    from PySide6.QtGui import QImage, QPainter
    ss.data.theme = "dark_glass"
    w.apply_settings()
    app.processEvents()
    bg = QImage(wall).scaled(1920, 1200, aspectMode=__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.AspectRatioMode.KeepAspectRatioByExpanding)
    bg = bg.copy((bg.width() - 1920) // 2, (bg.height() - 1200) // 2, 1920, 1200)
    p = QPainter(bg)
    p.drawPixmap(w.x(), w.y(), w.grab())
    p.end()
    bg.save(str(out / "desktop_preview.png"))

    # other states: scaled down, no today card, next month
    for lang, cal in (("fa", "gregorian"), ("fa", "hijri"), ("en", "solar"), ("en", "gregorian")):
        ss.data.scale = 100
        ss.data.show_today_card = True
        ss.data.language, ss.data.primary_cal = lang, cal
        i18n.set_lang(lang)
        w.apply_settings()
        w.go_today()
        app.processEvents()
        w.grab().save(str(out / f"widget_{lang}_{cal}.png"))
    ss.data.show_prayer = True
    for lang in ("fa", "en"):
        i18n.set_lang(lang)
        ss.data.language = lang
        w.apply_settings()
        w.go_today()
        app.processEvents()
        w.grab().save(str(out / f"widget_prayer_{lang}.png"))
    ss.data.show_prayer = False
    ss.data.language, ss.data.primary_cal = "fa", "solar"
    i18n.set_lang("fa")
    w.apply_settings()
    w.go_today()
    ss.data.scale = 85
    ss.data.show_today_card = False
    w.apply_settings()
    w.shift_month(1)
    app.processEvents()
    w.grab().save(str(out / "widget_compact_next_month.png"))
    print("ok", tmp)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
