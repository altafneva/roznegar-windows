"""Wi-Fi sync with the Roznegar phone app (protocol: PROTOCOL.md, version 1).

The PC is the server: a small HTTP server on port 47331 (only answers addresses on the local network) and a UDP
beacon every 2 seconds so the phone can find the PC. Everything stays on the local Wi-Fi; nothing goes to the internet.

Threads: the HTTP server and the beacon run in background threads. Anything that touches the notes or the settings
runs on the main (GUI) thread through a blocking queued call, so the widget never sees half-merged data.
Encryption/decryption happen in the server thread, so the widget stays smooth while a phone syncs.
"""
from __future__ import annotations

import base64
import ipaddress
import json
import os
import secrets
import socket
import sys
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal, Slot

from .aesgcm import AESGCM, InvalidTag
from .syncmerge import merge

MAGIC = "MAWAQIT-SYNC-1"
PROTO = 1
PORT = 47331
BEACON_PORT = 47332
PAIR_SECONDS = 180
PAIR_TRIES = 5
CLOCK_SLACK_MS = 120_000
MAX_BODY = 20 * 1024 * 1024
KEEP_SAFETY = 20


def now_ms() -> int:
    return int(time.time() * 1000)


def pc_name() -> str:
    try:
        name = socket.gethostname() or "PC"
    except Exception:  # noqa: BLE001
        name = "PC"
    return name.replace("|", "-")[:60]


def local_ipv4() -> list:
    """[(address, broadcast)] of this PC's local IPv4 networks (Wi-Fi / Ethernet), best first."""
    out = []
    try:
        from PySide6.QtNetwork import QAbstractSocket, QNetworkInterface
        for iface in QNetworkInterface.allInterfaces():
            fl = iface.flags()
            if not (fl & QNetworkInterface.InterfaceFlag.IsUp) or (fl & QNetworkInterface.InterfaceFlag.IsLoopBack):
                continue
            name = (iface.humanReadableName() or "").lower()
            if any(w in name for w in ("vmware", "virtualbox", "vethernet", "hyper-v", "wsl", "docker", "tap", "vpn")):
                continue
            for e in iface.addressEntries():
                ip = e.ip()
                if ip.protocol() != QAbstractSocket.NetworkLayerProtocol.IPv4Protocol:
                    continue
                a = ip.toString()
                try:
                    if not ipaddress.ip_address(a).is_private:
                        continue
                except ValueError:
                    continue
                bc = e.broadcast().toString() if not e.broadcast().isNull() else ""
                wifi = "wi-fi" in name or "wlan" in name or "wireless" in name
                out.append((0 if wifi else 1, a, bc))
    except Exception:  # noqa: BLE001
        pass
    if not out:
        try:
            for a in socket.gethostbyname_ex(socket.gethostname())[2]:
                if not a.startswith("127."):
                    out.append((1, a, a.rsplit(".", 1)[0] + ".255"))
        except Exception:  # noqa: BLE001
            pass
    out.sort()
    seen, res = set(), []
    for _, a, bc in out:
        if a not in seen:
            seen.add(a)
            res.append((a, bc))
    return res


def pair_uri(addrs, port: int, code: str, pc_id: str, name: str = "") -> str:
    """The text of the pairing QR code (PROTOCOL.md, "QR code")."""
    from urllib.parse import quote
    out = f"mawaqit://pair?v=1&h={','.join(list(addrs)[:4])}&p={int(port)}&c={quote(code, safe='')}&i={quote(pc_id, safe='')}"
    return out + (f"&n={quote(name, safe='')}" if name else "")


def allowed_client(addr: str) -> bool:
    try:
        ip = ipaddress.ip_address(addr)
        if ip.version == 6 and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        return ip.is_loopback or ip.is_link_local or ip.is_private
    except ValueError:
        return False


def summarize(before: dict, merged: dict) -> dict:
    """What changed on the PC: notes added, changed, deleted, conflict copies made."""
    bids = {n["id"]: n for n in before.get("notes", []) if isinstance(n, dict) and isinstance(n.get("id"), str)}
    mids = {n["id"]: n for n in merged.get("notes", [])}
    norm = {n["id"]: n for n in merge(before, {}, now=now_ms())["notes"]}
    canon = lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False)  # noqa: E731
    return {
        "added": sum(1 for i, n in mids.items() if i not in bids and not n.get("conflict")),
        "changed": sum(1 for i, n in mids.items() if i in norm and canon(norm[i]) != canon(n)),
        "deleted": sum(1 for i in bids if i not in mids),
        "conflicts": sum(1 for i, n in mids.items() if i not in bids and n.get("conflict")),
    }


class _Job:
    __slots__ = ("fn", "result", "error")

    def __init__(self, fn):
        self.fn, self.result, self.error = fn, None, None


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"   # on Windows SO_REUSEADDR would let two programs share the port silently
    request_queue_size = 8

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            try:
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            except OSError:
                pass
        super().server_bind()


class PhoneSync(QObject):
    """Owns the server, the beacon, pairing and the list of paired phones (kept in settings.json)."""

    statusChanged = Signal()
    paired = Signal(str)               # phone name
    synced = Signal(str, dict)         # phone name, summary
    notesChanged = Signal()            # the notes were changed by a phone: redraw, reschedule reminders
    _call = Signal(object)

    def __init__(self, ss, store, port: int = PORT, beacon: bool = True, parent=None):
        super().__init__(parent)
        self.ss = ss
        self.store = store
        self.port = port
        self.beacon_on = beacon
        self.name = pc_name()
        self._lock = threading.Lock()
        self._pair_code = ""
        self._pair_until = 0.0
        self._pair_left = 0
        self._srv = None
        self._srv_thread = None
        self._stop = threading.Event()
        self._beacon_thread = None
        self.error = ""
        self.last_event = ""             # short text for the settings window
        self._call.connect(self._run_job, Qt.ConnectionType.BlockingQueuedConnection)
        d = self.ss.data
        if not d.sync_pc_id:
            d.sync_pc_id = secrets.token_hex(8)
            self.ss.save()
        self.pc_id = d.sync_pc_id
        self._phones = self._load_phones()
        self._pair_timer = QTimer(self)
        self._pair_timer.setSingleShot(True)
        self._pair_timer.timeout.connect(self._pair_expired)

    # ---------------------------------------------------------------- phones (settings)
    def _load_phones(self) -> dict:
        out = {}
        for p in self.ss.data.sync_phones or []:
            try:
                key = base64.b64decode(p["key"])
                if len(key) == 32 and p.get("id"):
                    out[str(p["id"])] = {"name": str(p.get("name", "")), "key": key, "last": int(p.get("last") or 0)}
            except Exception:  # noqa: BLE001
                continue
        return out

    def _save_phones(self):
        self.ss.data.sync_phones = [{"id": k, "name": v["name"], "key": base64.b64encode(v["key"]).decode(),
                                     "last": v["last"]} for k, v in self._phones.items()]
        self.ss.save()

    def phones(self) -> list:
        """[(id, name, last_sync_ms)] for the settings window."""
        with self._lock:
            return [(k, v["name"], v["last"]) for k, v in self._phones.items()]

    def remove_phone(self, phone_id: str):
        with self._lock:
            self._phones.pop(phone_id, None)
        self._save_phones()
        self.statusChanged.emit()

    # ---------------------------------------------------------------- start / stop
    @property
    def running(self) -> bool:
        return self._srv is not None

    def apply(self):
        """Start or stop according to the setting."""
        if self.ss.data.sync_enabled and not self.running:
            self.start()
        elif not self.ss.data.sync_enabled and self.running:
            self.stop()

    def start(self) -> bool:
        if self.running:
            return True
        try:
            srv = _Server(("0.0.0.0", self.port), self._handler_class())
        except OSError as ex:
            self.error = f"port {self.port}: {ex.strerror or ex}"
            self.statusChanged.emit()
            return False
        srv.timeout = 2
        self.error = ""
        self._srv = srv
        self._stop.clear()
        self._srv_thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 1.0},
                                            name="mawaqit-sync", daemon=True)
        self._srv_thread.start()
        if self.beacon_on:
            self._beacon_thread = threading.Thread(target=self._beacon_loop, name="mawaqit-beacon", daemon=True)
            self._beacon_thread.start()
        self.statusChanged.emit()
        return True

    def stop(self):
        srv, self._srv = self._srv, None
        self._stop.set()
        self.close_pairing()
        if srv is not None:
            # shutdown() waits for serve_forever to notice (at most poll_interval); do it off the GUI thread
            def _down():
                try:
                    srv.shutdown()
                    srv.server_close()
                except Exception:  # noqa: BLE001
                    pass
            threading.Thread(target=_down, daemon=True).start()
        self.statusChanged.emit()

    # ---------------------------------------------------------------- pairing
    def open_pairing(self) -> str:
        with self._lock:
            self._pair_code = f"{secrets.randbelow(10000):04d}"
            self._pair_until = time.monotonic() + PAIR_SECONDS
            self._pair_left = PAIR_TRIES
            code = self._pair_code
        self._pair_timer.start(PAIR_SECONDS * 1000)
        self.statusChanged.emit()
        return code

    def close_pairing(self):
        with self._lock:
            self._pair_code, self._pair_until, self._pair_left = "", 0.0, 0
        self._pair_timer.stop()

    def pairing_seconds_left(self) -> int:
        with self._lock:
            if not self._pairing_open():
                return 0
            return max(0, int(self._pair_until - time.monotonic() + 0.999))

    def _pairing_open(self) -> bool:      # call with the lock held
        return bool(self._pair_code) and self._pair_left > 0 and time.monotonic() < self._pair_until

    def _pair_expired(self):
        self.close_pairing()
        self.statusChanged.emit()

    # ---------------------------------------------------------------- main-thread work
    @Slot(object)
    def _run_job(self, job):
        try:
            job.result = job.fn()
        except Exception as ex:  # noqa: BLE001
            job.error = ex

    def _on_main(self, fn):
        """Run fn on the GUI thread and wait for its result (called from the server thread)."""
        if threading.current_thread() is threading.main_thread():
            return fn()
        job = _Job(fn)
        self._call.emit(job)
        if job.error is not None:
            raise job.error
        return job.result

    def _add_phone(self, phone_id: str, name: str, key: bytes):
        with self._lock:
            self._phones[phone_id] = {"name": name, "key": key, "last": 0}
        self._save_phones()
        self._pair_timer.stop()
        self.last_event = name
        self.paired.emit(name)
        self.statusChanged.emit()

    def _safety_copy(self):
        path = self.store.path
        if not path.exists():
            return
        bdir = path.parent / "sync-backups"
        try:
            bdir.mkdir(exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:-3]
            (bdir / f"notes-{stamp}.json").write_bytes(path.read_bytes())
            old = sorted(bdir.glob("notes-*.json"))
            for p in old[:-KEEP_SAFETY]:
                try:
                    p.unlink()
                except OSError:
                    pass
        except OSError:
            pass

    def _merge_from_phone(self, phone_id: str, phone_doc: dict, last_sync: int):
        st = self.store
        if st.check_external():               # a synced data folder may have changed first
            self.notesChanged.emit()
        before = st.document()
        if st.merge_doc(phone_doc, last_sync=last_sync, make_conflicts=True):
            self._safety_copy()                # copy of the PC's notes as they were before this sync
            st.save()
            summary = summarize(before, st.document())
            self.notesChanged.emit()
        else:
            summary = {"added": 0, "changed": 0, "deleted": 0, "conflicts": 0}
        t = now_ms()
        with self._lock:
            ph = self._phones.get(phone_id)
            if ph is not None:
                ph["last"] = t
                name = ph["name"]
            else:
                name = ""
        self._save_phones()
        self.last_event = name
        self.synced.emit(name, summary)
        self.statusChanged.emit()
        return st.document(), t, summary

    # ---------------------------------------------------------------- beacon
    def _beacon_loop(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        msg = f"{MAGIC}|{self.port}|{self.name}|{self.pc_id}".encode("utf-8")
        targets, next_scan = [], 0.0
        try:
            while not self._stop.is_set():
                if time.monotonic() >= next_scan:
                    targets = ["255.255.255.255"] + [bc for _, bc in local_ipv4() if bc]
                    targets = list(dict.fromkeys(targets))
                    next_scan = time.monotonic() + 30
                for t in targets:
                    try:
                        s.sendto(msg, (t, BEACON_PORT))
                    except OSError:
                        pass
                self._stop.wait(2.0)
        finally:
            s.close()

    # ---------------------------------------------------------------- HTTP
    def _handler_class(self):
        svc = self

        class Handler(BaseHTTPRequestHandler):
            server_version = "Roznegar"
            sys_version = ""
            timeout = 20
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def _send(self, code: int, obj):
                body = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(body)
                self.close_connection = True

            def _body(self):
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    n = -1
                if n < 0 or n > MAX_BODY:
                    return None
                return self.rfile.read(n) if n else b""

            def do_GET(self):
                if not allowed_client(self.client_address[0]):
                    return self._send(403, {"error": "not_local"})
                if self.path.split("?")[0] == "/hello":
                    with svc._lock:
                        pairing = svc._pairing_open()
                    return self._send(200, {"app": MAGIC, "proto": PROTO, "name": svc.name, "pc_id": svc.pc_id,
                                            "time": now_ms(), "pairing": pairing})
                self._send(404, {"error": "not_found"})

            def do_POST(self):
                if not allowed_client(self.client_address[0]):
                    return self._send(403, {"error": "not_local"})
                path = self.path.split("?")[0]
                if path == "/pair":
                    return self._pair()
                if path == "/sync":
                    return self._sync()
                self._send(404, {"error": "not_found"})

            def _pair(self):
                body = self._body()
                if body is None:
                    return self._send(413, {"error": "too_big"})
                try:
                    j = json.loads(body or b"{}")
                    if not isinstance(j, dict):
                        raise ValueError
                except Exception:  # noqa: BLE001
                    return self._send(400, {"error": "bad_json"})
                phone_id = str(j.get("phone_id") or "").strip()[:64]
                phone_name = str(j.get("phone_name") or "").strip()[:60] or "Phone"
                with svc._lock:
                    if not svc._pairing_open():
                        return self._send(409, {"error": "not_pairing"})
                    if not phone_id:
                        return self._send(400, {"error": "bad_json"})
                    if not secrets.compare_digest(str(j.get("code", "")).strip(), svc._pair_code):
                        svc._pair_left -= 1
                        if svc._pair_left <= 0:
                            svc._pair_code = ""
                            return self._send(409, {"error": "not_pairing"})
                        return self._send(403, {"error": "wrong_code", "left": svc._pair_left})
                    svc._pair_code, svc._pair_left = "", 0      # one phone per pairing window
                key = secrets.token_bytes(32)
                try:
                    svc._on_main(lambda: svc._add_phone(phone_id, phone_name, key))
                except Exception:  # noqa: BLE001
                    return self._send(500, {"error": "server"})
                self._send(200, {"key": base64.b64encode(key).decode(), "pc_id": svc.pc_id, "name": svc.name})

            def _sync(self):
                pid = self.headers.get("X-Phone", "")
                t = self.headers.get("X-Time", "")
                body = self._body()
                if body is None:
                    return self._send(413, {"error": "too_big"})
                with svc._lock:
                    ph = svc._phones.get(pid)
                    key = ph["key"] if ph else None
                if key is None:
                    return self._send(403, {"error": "unknown_phone"})
                try:
                    tv = int(t)
                except ValueError:
                    tv = 0
                if abs(tv - now_ms()) > CLOCK_SLACK_MS:
                    return self._send(409, {"error": "clock", "time": now_ms()})
                try:
                    env = json.loads(body)
                    plain = AESGCM(key).decrypt(base64.b64decode(env["n"]), base64.b64decode(env["c"]),
                                                f"req|{pid}|{t}".encode("utf-8"))
                    req = json.loads(plain.decode("utf-8"))
                    if not isinstance(req, dict):
                        raise ValueError
                except (InvalidTag, Exception):  # noqa: BLE001
                    return self._send(403, {"error": "bad_key"})
                notes = req.get("notes")
                if not isinstance(notes, dict):
                    notes = {}
                try:
                    last_sync = int(req.get("last_sync") or 0)
                except (TypeError, ValueError):
                    last_sync = 0
                pname = str(req.get("phone_name") or "").strip()[:60]
                if pname:
                    with svc._lock:
                        if pid in svc._phones:
                            svc._phones[pid]["name"] = pname
                try:
                    doc, tm, summary = svc._on_main(lambda: svc._merge_from_phone(pid, notes, last_sync))
                except Exception:  # noqa: BLE001
                    return self._send(500, {"error": "server"})
                resp = json.dumps({"notes": doc, "time": tm, "summary": summary}, ensure_ascii=False,
                                  separators=(",", ":")).encode("utf-8")
                nonce = secrets.token_bytes(12)
                ct = AESGCM(key).encrypt(nonce, resp, f"resp|{pid}|{t}".encode("utf-8"))
                self._send(200, {"n": base64.b64encode(nonce).decode(), "c": base64.b64encode(ct).decode()})

        return Handler


# ---------------------------------------------------------------- headless test server
def _headless(argv=None) -> int:
    """python -m app.phonesync --data DIR [--code 1234] [--port 47331] [--no-beacon]

    Runs the real Windows sync code without the widget, for testing the phone app end to end.
    The pairing window is open for 180 s from the start; the code is printed (or the one given)."""
    import argparse
    from PySide6.QtCore import QCoreApplication

    from .notes import NoteStore
    from .settings import SettingsStore

    ap = argparse.ArgumentParser(prog="python -m app.phonesync")
    ap.add_argument("--data", required=True, help="folder for notes.json and settings.json")
    ap.add_argument("--code", default="", help="fixed pairing code (default: random)")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--no-beacon", action="store_true")
    a = ap.parse_args(argv)
    app = QCoreApplication.instance() or QCoreApplication(sys.argv[:1])
    d = Path(a.data)
    d.mkdir(parents=True, exist_ok=True)
    ss = SettingsStore(d / "settings.json")
    store = NoteStore(d / "notes.json")
    svc = PhoneSync(ss, store, port=a.port, beacon=not a.no_beacon)
    if not svc.start():
        print(f"error {svc.error}", flush=True)
        return 1
    code = svc.open_pairing()
    if a.code:
        with svc._lock:
            svc._pair_code = a.code
        code = a.code
    svc.synced.connect(lambda name, s: print(f"synced {name} {json.dumps(s)}", flush=True))
    svc.paired.connect(lambda name: print(f"paired {name}", flush=True))
    print(f"ready {a.port} {svc.pc_id} code {code}", flush=True)
    return app.exec()


if __name__ == "__main__":
    sys.exit(_headless())
