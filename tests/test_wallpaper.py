"""Wallpaper-colour theme: a wallpaper file that is still being written is read again shortly (the theme used to keep
the old colours until the next change), and the fallback check runs every 3 seconds.
Usage: python tests/test_wallpaper.py"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ROZNEGAR_DATA"] = tempfile.mkdtemp()
os.environ["MAWAQIT_NO_FIRSTRUN"] = "1"           # (the 1.5 first-run questions have their own test)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app import themes  # noqa: E402


def wait(s):
    end = time.monotonic() + s
    while time.monotonic() < end:
        QApplication.processEvents()
        QTest.qWait(5)


def solid(path, color):
    img = QImage(320, 200, QImage.Format.Format_RGB32)
    img.fill(QColor(color))
    img.save(str(path))


def main():
    tmp = Path(tempfile.mkdtemp())
    wp = tmp / "wall.png"
    solid(wp, "#1565C0")
    os.environ["ROZNEGAR_WALLPAPER"] = str(wp)
    app = QApplication(sys.argv)
    from app.controller import Controller
    ctrl = Controller(app)
    w = ctrl.widget
    s = ctrl.ss.data
    s.theme, s.accent_follow = "minimal", True          # 1.5: only the accent can follow the wallpaper
    ctrl._settings_changed()
    w.grab()
    blue = themes._wall_rgb
    assert blue and blue[2] > blue[0], blue
    assert w._wall_poll.interval() == 3000

    # the wallpaper app starts writing a new file: unreadable for a moment
    wp.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 20)
    os.utime(wp, (time.time() + 2, time.time() + 2))
    w._wall_dirty = True
    w.grab()
    assert themes._wall_rgb == blue, "an unreadable file must not wipe the colours"
    # ...and finishes a moment later
    wait(0.3)
    solid(wp, "#C62828")
    os.utime(wp, (time.time() + 4, time.time() + 4))
    wait(1.5)
    w.grab()
    red = themes._wall_rgb
    assert red and red[0] > red[2], f"did not pick up the finished wallpaper: {red}"
    print("wallpaper test OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
