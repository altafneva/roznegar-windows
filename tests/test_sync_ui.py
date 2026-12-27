"""The phone sync inside the running app: Settings switch, Pair-a-phone window, a phone syncing while the widget is
open (no freeze, the calendar redraws, reminders see the change), per-day edits from the PC, removing a phone.
Usage: python tests/test_sync_ui.py [output_dir_for_screenshots]"""
import os
import socket
import sys
import tempfile
import threading
import time
from datetime import date
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["ROZNEGAR_DATA"] = tempfile.mkdtemp()
os.environ["MAWAQIT_NO_FIRSTRUN"] = "1"           # (the 1.5 first-run questions have their own test)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtGui import QFont, QFontDatabase  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from app import phonesync  # noqa: E402
from app.syncmerge import instant, stamp_now  # noqa: E402
from app.util import resource_path  # noqa: E402
from test_phonesync import Phone, note  # noqa: E402


def wait(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QApplication.processEvents()
        QTest.qWait(5)


def in_thread(fn):
    """Run a phone request in a thread while the GUI keeps running (as on a real PC)."""
    box = {}

    def run():
        try:
            box["r"] = fn()
        except Exception as ex:  # noqa: BLE001
            box["e"] = ex
    t = threading.Thread(target=run, daemon=True)
    t.start()
    end = time.monotonic() + 20
    longest = 0.0
    while t.is_alive() and time.monotonic() < end:
        a = time.perf_counter()
        QApplication.processEvents()
        longest = max(longest, time.perf_counter() - a)
        QTest.qWait(2)
    assert not t.is_alive(), "phone request did not finish (deadlock?)"
    if "e" in box:
        raise box["e"]
    return box["r"], longest


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main(outdir=None):
    phonesync.PORT = free_port()
    app = QApplication(sys.argv)
    for n in ("Regular", "Medium", "SemiBold", "Bold"):
        QFontDatabase.addApplicationFont(str(resource_path(f"fonts/Vazirmatn-{n}.ttf")))
    app.setFont(QFont("Vazirmatn", 10))
    # message boxes must not block the test
    QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)

    from app.controller import Controller
    from app.dialogs import PairDialog, SettingsDialog
    ctrl = Controller(app)
    ctrl.phonesync.port = phonesync.PORT
    sync = ctrl.phonesync
    assert not sync.running, "sync must be off until switched on"

    # --- switch it on in Settings
    dlg = SettingsDialog(ctrl)
    dlg.show()
    dlg.cb_sync.setChecked(True)
    wait(0.2)
    assert sync.running and ctrl.ss.data.sync_enabled
    assert dlg.b_pair.isEnabled()
    if outdir:
        from PySide6.QtWidgets import QScrollArea
        sa = dlg.findChild(QScrollArea)
        sa.ensureWidgetVisible(dlg.b_fw)
        wait(0.1)
        dlg.grab().save(str(Path(outdir) / "settings_sync.png"))

    base = f"http://127.0.0.1:{phonesync.PORT}"
    phone = Phone(base, name="Galaxy A54")

    # --- Pair-a-phone window: shows the code, closes itself when the phone pairs
    pair = PairDialog(sync, dlg)
    pair.show()
    wait(0.1)
    code = sync._pair_code
    assert len(code) == 4 and code.isdigit()
    if outdir:
        pair.grab().save(str(Path(outdir) / "pair_dialog.png"))
    (st, j), _ = in_thread(lambda: phone.pair(code))
    assert st == 200, (st, j)
    wait(0.2)
    assert not pair.isVisible(), "pair window should close after pairing"
    assert sync.pairing_seconds_left() == 0
    assert [p[1] for p in sync.phones()] == ["Galaxy A54"]
    dlg._sync_status()
    assert dlg.phone_list.count() == 1
    if outdir:
        wait(0.1)
        dlg.grab().save(str(Path(outdir) / "settings_paired.png"))

    # --- a note added on the phone shows up in the calendar while it is open
    w = ctrl.widget
    today = date.today()
    phone.notes["notes"].append(note("ph1", "dentist (from phone)", greg=today.isoformat(), updated=stamp_now()))
    rev = ctrl.store.rev
    (st, r), longest = in_thread(phone.sync)
    assert st == 200 and r["summary"]["added"] == 1, r
    wait(0.2)
    assert ctrl.store.rev > rev
    assert [n.text for n in ctrl.store.notes_for(today)] == ["dentist (from phone)"]
    assert longest < 0.5, f"GUI blocked {longest:.3f}s during a sync"
    print(f"  longest GUI pause during a sync: {longest * 1000:.1f} ms")

    # --- ticking on the PC is a per-day change: 'updated' stays, day_updated is set
    n = ctrl.store.notes[0]
    before = n.updated
    ctrl.store.set_done(n, today, True)
    n = ctrl.store.notes[0]
    assert n.updated == before and today.isoformat() in n.day_updated
    # ...and a text edit on the phone at the same time keeps the PC's tick
    phone.notes["notes"][0]["text"] = "dentist 10:30"
    phone.notes["notes"][0]["updated"] = stamp_now()
    (st, r), _ = in_thread(phone.sync)
    wait(0.1)
    n = ctrl.store.notes[0]
    assert n.text == "dentist 10:30" and ctrl.store.is_done(n, today), (n.text, n.done_dates)
    assert today.isoformat() in phone.notes["notes"][0]["done_dates"]

    # --- a stale Note object (as an open dialog may hold) still edits the live note
    stale = n
    phone.notes["notes"][0]["text"] = "dentist 11:00"
    phone.notes["notes"][0]["updated"] = stamp_now()
    in_thread(phone.sync)
    wait(0.1)
    assert stale is not ctrl.store.notes[0]
    ctrl.store.set_done(stale, today, False)
    assert not ctrl.store.is_done(ctrl.store.notes[0], today)
    assert ctrl.store.notes[0].text == "dentist 11:00"

    # --- reminder set on the phone pops up on the PC
    shown = []
    ctrl._popup = lambda n, d, at: shown.append(n.id)
    phone.notes["notes"][0]["rtime"] = "00:00"
    phone.notes["notes"][0]["done_dates"] = []
    phone.notes["notes"][0]["day_updated"][today.isoformat()] = stamp_now()
    phone.notes["notes"][0]["updated"] = stamp_now()
    in_thread(phone.sync)
    wait(0.6)
    assert shown == ["ph1"], shown

    # --- removing the phone: it gets 'unknown_phone'
    dlg._remove_phone(phone.pid, "Galaxy A54")
    (st, j), _ = in_thread(phone.sync)
    assert (st, j.get("error")) == (403, "unknown_phone"), (st, j)

    # --- switching off stops the server; on again works
    dlg.cb_sync.setChecked(False)
    wait(1.5)
    assert not sync.running
    dlg.cb_sync.setChecked(True)
    wait(0.3)
    assert sync.running, sync.error

    # --- quitting with sync on does not hang
    dlg.close()
    a = time.perf_counter()
    sync.stop()
    assert time.perf_counter() - a < 0.2
    print("sync UI test OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else None))
