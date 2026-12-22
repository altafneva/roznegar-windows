"""Headless renders of the main dialogs (to check the look): python tests/render_dialogs.py OUTDIR [fa|en] [theme]"""
import os
import sys
import tempfile
from datetime import date, datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ROZNEGAR_DATA"] = tempfile.mkdtemp()
os.environ["MAWAQIT_NO_FIRSTRUN"] = "1"           # (the 1.5 first-run questions have their own test)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtGui import QFont, QFontDatabase  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.util import resource_path  # noqa: E402

out = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/dlg")
lang = sys.argv[2] if len(sys.argv) > 2 else "fa"
theme = sys.argv[3] if len(sys.argv) > 3 else "dark_glass"
out.mkdir(parents=True, exist_ok=True)
app = QApplication(sys.argv[:1])
for n in ("Regular", "Medium", "SemiBold", "Bold"):
    QFontDatabase.addApplicationFont(str(resource_path(f"fonts/Vazirmatn-{n}.ttf")))
app.setFont(QFont("Vazirmatn", 10))
from app.controller import Controller  # noqa: E402
from app.dialogs import NoteDialog, NotesManager, SettingsDialog  # noqa: E402
from app.repeat import make_rule  # noqa: E402
from app.review import ReviewDialog  # noqa: E402
from app.tools import DateToolsDialog  # noqa: E402
from app.reminder import ReminderPopup  # noqa: E402
from app.export import ExportDialog  # noqa: E402

ctrl = Controller(app)
ctrl.ss.data.language = lang
ctrl.ss.data.theme = theme
ctrl.ss.data.ui_theme = sys.argv[4] if len(sys.argv) > 4 else "light"
from app import style as _st; _st.apply(ctrl.app, ctrl.ss)
ctrl._settings_changed()
T = date(2026, 11, 7)
ctrl.store.add(T, "جلسه با تیم", color="#4C8DF6", rtime="09:30")
n = ctrl.store.add(T, "خرید", items=["نان", "شیر"], color="#46B96B")
ctrl.store.add(date(2026, 11, 9), "قرص", rule=make_rule("days", date(2026, 11, 9), n=1), color="#E5484D")
dialogs = {
    "settings": SettingsDialog(ctrl), "note": NoteDialog(T, ctrl.store, ctrl.ss), "manager": NotesManager(ctrl.store, ctrl.ss),
    "review": ReviewDialog(ctrl.store, ctrl.ss), "tools": DateToolsDialog(ctrl.ss, 0),
    "reminder": ReminderPopup(n, T, datetime(2026, 11, 7, 9, 0)), "export": ExportDialog(ctrl.store, ctrl.ss, (1405, 8)),
}
for k, d in dialogs.items():
    d.show()
    app.processEvents()
    d.grab().save(str(out / f"{k}_{lang}.png"))
os._exit(0)
