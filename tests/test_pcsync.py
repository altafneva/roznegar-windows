"""1.5 many-device sync: real servers (PhoneSync) on two PCs, a third PC as a client of both, and a PC that is a client of
another PC. Notes made anywhere end up on every device (PROTOCOL.md section 5).
Run:  python tests/test_pcsync.py"""
import os
import sys
import tempfile
import threading
import time
from datetime import date
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QCoreApplication  # noqa: E402

from app.notes import NoteStore  # noqa: E402
from app.pcsync import PcClient, SyncFail, hello  # noqa: E402
from app.phonesync import PhoneSync  # noqa: E402
from app.settings import SettingsStore  # noqa: E402


class Device:
    def __init__(self, name, port=None):
        d = Path(tempfile.mkdtemp())
        self.ss = SettingsStore(d / "settings.json")
        self.ss.data.sync_enabled = port is not None
        self.store = NoteStore(d / "notes.json")
        self.server = None
        if port is not None:
            self.server = PhoneSync(self.ss, self.store, port=port, beacon=False)
            self.server.name = name
            assert self.server.start(), "server did not start"
        self.client = PcClient(self.ss, self.store)
        self.client._timer.stop()
        self.port = port

    def texts(self):
        return sorted(n.text for n in self.store.notes if not n.dropped)


def run(fn):
    """Runs fn in a worker thread while the Qt event loop serves the blocking main-thread calls."""
    out = {}

    def w():
        try:
            out["r"] = fn()
        except Exception as e:  # noqa: BLE001
            out["e"] = e
    t = threading.Thread(target=w)
    t.start()
    while t.is_alive():
        QCoreApplication.processEvents()
        time.sleep(0.01)
    QCoreApplication.processEvents()
    if "e" in out:
        raise out["e"]
    return out.get("r")


def main():
    app = QCoreApplication(sys.argv)  # noqa: F841
    a, b, c = Device("PC-A", 47441), Device("PC-B", 47442), Device("PC-C")
    a.store.add(date(2026, 12, 22), "note made on A")
    a.store.save()
    b.store.add(date(2026, 12, 23), "note made on B")
    b.store.save()
    c.store.add(date(2026, 12, 24), "note made on C")
    c.store.save()

    # wrong code, then the right one; C pairs with A and with B
    code = a.server.open_pairing()
    try:
        run(lambda: c.client.add("127.0.0.1", a.port, "0000" if code != "0000" else "1111"))
        raise AssertionError("a wrong code was accepted")
    except SyncFail as e:
        assert e.kind == "wrong_code", e.kind
    run(lambda: c.client.add("127.0.0.1", a.port, code))
    code = b.server.open_pairing()
    run(lambda: c.client.add("127.0.0.1", b.port, code))
    assert [p["name"] for p in c.client.peers] == ["PC-A", "PC-B"], c.client.peers
    assert len(a.server.phones()) == 1 and a.server.phones()[0][1]            # C is listed on A like a phone

    # one round on C: two passes, so A also gets B's note
    n = run(c.client.sync_round)
    assert n == 2, n
    want = ["note made on A", "note made on B", "note made on C"]
    for dev in (a, b, c):
        assert dev.texts() == want, (dev.ss.data.sync_pcs, dev.texts())
    assert all(p["last_sync"] and p["last_ok"] and not p["problem"] for p in c.client.peers)
    assert c.client.peers[0]["last_sync"] != 0

    # a PC as a client of another PC (A -> B); a delete on A reaches B and C
    code = b.server.open_pairing()
    run(lambda: a.client.add("127.0.0.1", b.port, code))
    a.store.delete(next(x.id for x in a.store.notes if x.text == "note made on C"))
    a.store.add(date(2026, 12, 25), "second note on A")
    a.store.save()
    run(a.client.sync_round)
    assert b.texts() == ["note made on A", "note made on B", "second note on A"], b.texts()
    run(c.client.sync_round)
    for dev in (a, b, c):
        assert dev.texts() == ["note made on A", "note made on B", "second note on A"], dev.texts()

    # a PC that is not running is reported, the others still sync
    b.server.stop()
    time.sleep(0.3)
    c.store.add(date(2026, 12, 26), "while B is off")
    c.store.save()
    c.client.ss.data.sync_pcs[1]["host"] = "127.0.0.1"
    n = run(c.client.sync_round)
    assert n == 1 and c.client.peers[1]["problem"] == "not_found", c.client.peers
    assert "while B is off" in a.texts()
    assert hello("127.0.0.1", a.port)["name"] == "PC-A"
    # removing one PC keeps the other
    c.client.remove(c.client.peers[1]["pc_id"])
    assert [p["name"] for p in c.client.peers] == ["PC-A"]
    a.server.stop()
    print("pc sync test OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
