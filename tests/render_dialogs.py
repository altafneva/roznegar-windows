"""Headless renders of the main dialogs (to check the look): python tests/render_dialogs.py OUTDIR [fa|en] [theme] [light|dark]   (ONLY="note menu" picks windows)"""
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
theme = sys.argv[3] if len(sys.argv) > 3 else "yaqut"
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
ctrl.ss.data.theme_mode = sys.argv[4] if len(sys.argv) > 4 else "light"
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
from app.dialogs import AboutDialog, PairDialog, PcPairDialog  # noqa: E402
from app.firstrun import FirstRunDialog  # noqa: E402
from app.tools import YearViewDialog  # noqa: E402
dialogs |= {"year": YearViewDialog(ctrl.ss, ctrl.store), "pair": PairDialog(ctrl.phonesync),
            "pcpair": PcPairDialog(ctrl.pcsync), "about": AboutDialog(ctrl.about_text(), "."),
            "first": FirstRunDialog(ctrl.ss), "menu": ctrl.widget.build_menu()}
for pg in dialogs["settings"]._pages:
    d = dialogs["set-" + pg] = SettingsDialog(ctrl)
    d.show_page(pg)
wide = {"settings-wide": SettingsDialog(ctrl), "note-wide": NoteDialog(T, ctrl.store, ctrl.ss)}
for d in wide.values():
    d.resize(1280, 760)
dialogs |= wide
dialogs["note"].list.setCurrentRow(0)
only = os.environ.get("ONLY", "").split()
for k, d in dialogs.items():
    if only and k not in only:
        continue
    d.popup(d.pos()) if k == "menu" else d.show()
    for _ in range(4):
        app.processEvents()
    d.grab().save(str(out / f"{k}_{lang}.png"))
os._exit(0)
