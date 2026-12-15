import sys

from PySide6.QtCore import QLockFile
from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from app import APP_NAME_EN, APP_NAME_FA
from app.controller import Controller
from app.util import data_dir, resource_path


def load_fonts():
    for name in ("Regular", "Medium", "SemiBold", "Bold"):
        QFontDatabase.addApplicationFont(str(resource_path(f"fonts/Vazirmatn-{name}.ttf")))


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName(APP_NAME_EN)
    app.setWindowIcon(QIcon(str(resource_path("assets/icon.png"))))
    load_fonts()
    app.setFont(QFont("Vazirmatn", 10))

    lock = QLockFile(str(data_dir() / "app.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(200):
        from app import i18n
        from app.settings import SettingsStore
        i18n.set_lang(SettingsStore(data_dir() / "settings.json").data.language)
        QMessageBox.information(None, i18n.tr(APP_NAME_FA, APP_NAME_EN),
                                i18n.tr("برنامه از قبل در حال اجراست (آیکن کنار ساعت را ببینید).",
                                        "The app is already running (look for its icon near the clock)."))
        return 0

    ctrl = Controller(app)  # noqa: F841 - keep a reference
    code = app.exec()
    lock.unlock()
    return code


if __name__ == "__main__":
    sys.exit(main())
