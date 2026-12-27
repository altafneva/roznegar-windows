"""Quitting the app the way the real program does (main.py): the event loop ends and Python exits normally.
Must exit with code 0 (no crash on the way out), with phone sync on or off.
Usage: python tests/test_quit.py [sync]"""
import os
import sys
import tempfile
from pathlib import Path

os.environ["ROZNEGAR_DATA"] = tempfile.mkdtemp()
os.environ["MAWAQIT_NO_FIRSTRUN"] = "1"           # (the 1.5 first-run questions have their own test)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
if sys.platform != "win32":
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import main as app_main  # noqa: E402
from PySide6.QtCore import QTimer  # noqa: E402

if len(sys.argv) > 1 and sys.argv[1] == "sync":
    (Path(os.environ["ROZNEGAR_DATA"]) / "settings.json").write_text('{"sync_enabled": true}', encoding="utf-8")


_orig = app_main.Controller


class _C(_orig):
    def __init__(self, app):
        super().__init__(app)
        print("  started; sync running:", self.phonesync.running, flush=True)
        QTimer.singleShot(2500, self.quit)


app_main.Controller = _C
code = app_main.main()
print("quit test OK, exit code", code, flush=True)
sys.exit(code)
