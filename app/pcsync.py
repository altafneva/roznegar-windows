"""1.5 (Altaf 2026-12-22): sync between any number of devices. This PC can also be a CLIENT of other Mawaqit PCs.

Same wire protocol as the phone (sync/PROTOCOL.md, version 1, section 5 "Many devices"): this PC pairs with another PC's
code like a phone does, sending its own pc_id as phone_id and its PC name as phone_name. Each paired PC keeps its own key
and its own last_sync (Settings.sync_pcs). One round = sync with every paired PC that answers; with two or more, a second
pass gives the earlier ones what came from the later ones. Phones keep syncing with this PC's server as before.
"""
from __future__ import annotations

import base64
import hashlib
import http.client
import json
import secrets
import socket
import threading
import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal, Slot

from .aesgcm import AESGCM
from .phonesync import BEACON_PORT, MAGIC, PORT, now_ms, pc_name


class SyncFail(Exception):
    def __init__(self, kind: str, msg: str = "", left: int = 0, pc_time: int = 0):
        super().__init__(msg or kind)
        self.kind, self.left, self.pc_time = kind, left, pc_time


# ---------------------------------------------------------------- wire (no Qt; also used by the tests)
def _http(host, port, method, path, body=None, headers=None, timeout=15.0):
    try:
        c = http.client.HTTPConnection(host.strip("[]"), port, timeout=timeout)
        data = body.encode("utf-8") if isinstance(body, str) else body
        hd = dict(headers or {})
        if data is not None:
            hd["Content-Type"] = "application/json; charset=utf-8"
        c.request(method, path, body=data, headers=hd)
        r = c.getresponse()
        text = r.read().decode("utf-8", "replace")
        c.close()
        return r.status, text
    except OSError as e:
        raise SyncFail("network", str(e)) from e


def _obj(text):
    try:
        j = json.loads(text)
        return j if isinstance(j, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def hello(host: str, port: int = PORT, timeout: float = 4.0):
    """{'name','pc_id','time','pairing','host','port'} of a Mawaqit PC, or None."""
    try:
        code, text = _http(host, port, "GET", "/hello", timeout=timeout)
    except SyncFail:
        return None
    j = _obj(text)
    if code != 200 or j.get("app") != MAGIC:
        return None
    return {"name": str(j.get("name") or host), "pc_id": str(j.get("pc_id") or ""), "time": int(j.get("time") or 0),
            "pairing": j.get("pairing") is True, "host": host, "port": port}


def discover(wait: float = 6.0, own_id: str = "") -> list:
    """Mawaqit PCs heard on this network's beacons (UDP 47332) within `wait` seconds (this PC left out)."""
    found = {}
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("", BEACON_PORT))
        end = time.monotonic() + wait
        while time.monotonic() < end:
            s.settimeout(max(0.05, end - time.monotonic()))
            try:
                data, addr = s.recvfrom(2048)
            except (socket.timeout, OSError):
                break
            parts = data.decode("utf-8", "replace").split("|")
            if len(parts) >= 4 and parts[0] == MAGIC and parts[3] != own_id:
                try:
                    port = int(parts[1])
                except ValueError:
                    continue
                found.setdefault(parts[3] or f"{addr[0]}:{port}",
                                 {"name": parts[2], "host": addr[0], "port": port, "pc_id": parts[3]})
    except OSError:
        pass
    finally:
        s.close()
    return list(found.values())


def pair(host: str, port: int, code: str, my_id: str, my_name: str) -> bytes:
    body = json.dumps({"code": code.strip(), "phone_id": my_id, "phone_name": my_name}, ensure_ascii=False)
    st, text = _http(host, port, "POST", "/pair", body)
    j = _obj(text)
    if st == 200:
        key = base64.b64decode(str(j.get("key") or ""))
        if len(key) != 32:
            raise SyncFail("server", "bad key")
        return key
    if st == 403:
        raise SyncFail("wrong_code", "wrong code", left=int(j.get("left") or 0))
    if st == 409:
        raise SyncFail("not_pairing", "pairing is not open")
    raise SyncFail("server", f"answered {st}")


def _seal(key: bytes, aad: str, plain: str) -> str:
    nonce = secrets.token_bytes(12)
    ct = AESGCM(key).encrypt(nonce, plain.encode("utf-8"), aad.encode("utf-8"))
    return json.dumps({"n": base64.b64encode(nonce).decode(), "c": base64.b64encode(ct).decode()})


def _open(key: bytes, aad: str, env: str) -> str:
    j = _obj(env)
    return AESGCM(key).decrypt(base64.b64decode(j.get("n", "")), base64.b64decode(j.get("c", "")),
                               aad.encode("utf-8")).decode("utf-8")


def sync(host: str, port: int, my_id: str, key: bytes, notes: dict, last_sync: int, my_name: str,
         offset: int = 0) -> dict:
    """One /sync call. Returns {'notes','time','summary'} from the other PC."""
    for attempt in range(2):
        t = str(now_ms() + offset)
        plain = json.dumps({"notes": notes, "last_sync": last_sync, "phone_name": my_name}, ensure_ascii=False,
                           separators=(",", ":"))
        st, text = _http(host, port, "POST", "/sync", _seal(key, f"req|{my_id}|{t}", plain),
                         {"X-Phone": my_id, "X-Time": t}, timeout=30)
        if st == 200:
            try:
                p = _obj(_open(key, f"resp|{my_id}|{t}", text))
            except Exception as e:  # noqa: BLE001
                raise SyncFail("bad_key", "cannot read the answer") from e
            if not isinstance(p.get("notes"), dict):
                raise SyncFail("server", "no notes in the answer")
            return p
        j = _obj(text)
        if st in (401, 403):
            raise SyncFail("bad_key" if j.get("error") == "bad_key" else "unknown_phone", str(j.get("error")))
        if st == 409 and j.get("error") == "clock" and attempt == 0 and int(j.get("time") or 0) > 0:
            offset = int(j["time"]) - now_ms()
            continue
        raise SyncFail("clock" if st == 409 else "server", f"answered {st}")
    raise SyncFail("clock")


def doc_hash(doc: dict) -> str:
    return hashlib.sha1(json.dumps(doc, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- the client inside the app
class PcClient(QObject):
    """Keeps this PC in sync with the other PCs it is paired with (Settings.sync_pcs)."""
    notesChanged = Signal()
    statusChanged = Signal()
    _mainCall = Signal(object)

    def __init__(self, ss, store, parent=None):
        super().__init__(parent)
        self.ss, self.store = ss, store
        self._busy = False
        self._last_hash = ""
        self._lock = threading.Lock()
        self._mainCall.connect(self._run_main, Qt.ConnectionType.BlockingQueuedConnection)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(15_000)
        self._round_at = 0.0

    # ---- stored pairings
    @property
    def peers(self) -> list:
        v = getattr(self.ss.data, "sync_pcs", None)
        return v if isinstance(v, list) else []

    def _update(self, pc_id, **kw):
        for p in self.peers:
            if p.get("pc_id") == pc_id:
                p.update(kw)
        self.ss.save()

    def my_id(self) -> str:
        s = self.ss.data
        if not s.sync_pc_id:
            s.sync_pc_id = secrets.token_hex(8)
            self.ss.save()
        return s.sync_pc_id

    def add(self, host: str, port: int, code: str):
        """Pairs with another PC (raises SyncFail). Runs in the caller's thread (a worker)."""
        key = pair(host, port, code, self.my_id(), pc_name())
        h = hello(host, port) or {}
        pid = h.get("pc_id") or f"{host}:{port}"
        peer = {"pc_id": pid, "name": h.get("name") or host, "host": host, "port": port,
                "key": base64.b64encode(key).decode(), "last_sync": 0, "last_ok": 0, "summary": "", "problem": ""}
        self._on_main(lambda: self._store_peer(peer))
        return peer

    def _store_peer(self, peer):
        self.ss.data.sync_pcs = [p for p in self.peers if p.get("pc_id") != peer["pc_id"]] + [peer]
        self.ss.save()
        self.statusChanged.emit()

    def remove(self, pc_id: str):
        self.ss.data.sync_pcs = [p for p in self.peers if p.get("pc_id") != pc_id]
        self.ss.save()
        self.statusChanged.emit()

    # ---- main-thread helpers
    @Slot(object)
    def _run_main(self, job):
        try:
            job["r"] = job["fn"]()
        except Exception as e:  # noqa: BLE001
            job["e"] = e

    def _on_main(self, fn):
        if threading.current_thread() is threading.main_thread():
            return fn()
        job = {"fn": fn}
        self._mainCall.emit(job)
        if "e" in job:
            raise job["e"]
        return job.get("r")

    # ---- rounds
    def _tick(self):
        """Every 15 s: a round after a local change (or a phone's), and every 10 minutes anyway."""
        if not self.peers or self._busy:
            return
        changed = doc_hash(self.store.document()) != self._last_hash
        if changed or time.monotonic() - self._round_at > 600:
            self.sync_async()

    def sync_async(self):
        if self._busy or not self.peers:
            return
        self._busy = True
        self.statusChanged.emit()
        threading.Thread(target=self._round_thread, daemon=True).start()

    def _round_thread(self):
        try:
            self.sync_round()
        finally:
            self._busy = False
            self._round_at = time.monotonic()
            try:
                self._on_main(lambda: self.statusChanged.emit())
            except Exception:  # noqa: BLE001
                pass

    @property
    def busy(self) -> bool:
        return self._busy

    def sync_round(self) -> int:
        """Sync with every paired PC that answers (call from a worker thread). Returns how many answered."""
        heard = None
        ok = []

        def find(peer):
            nonlocal heard
            if peer.get("host"):
                h = hello(peer["host"], int(peer.get("port") or PORT), 3.0)
                if h and h["pc_id"] in (peer.get("pc_id"), ""):
                    return h
            if heard is None:
                heard = discover(6.0, self.my_id())
            for f in heard:
                if f["pc_id"] == peer.get("pc_id"):
                    h = hello(f["host"], f["port"], 3.0)
                    if h:
                        self._on_main(lambda: self._update(peer["pc_id"], host=f["host"], port=f["port"]))
                        return h
            return None

        def one(peer) -> bool:
            pid = peer.get("pc_id", "")
            h = find(peer)
            if h is None:
                self._on_main(lambda: self._update(pid, problem="not_found"))
                return False
            try:
                key = base64.b64decode(peer.get("key", ""))
                doc = self._on_main(lambda: json.loads(json.dumps(self.store.document())))
                rep = sync(h["host"], h["port"], self.my_id(), key, doc, int(peer.get("last_sync") or 0), pc_name(),
                           int(h["time"]) - now_ms() if h.get("time") else 0)
            except SyncFail as e:
                self._on_main(lambda: self._update(pid, problem=e.kind))
                return False
            summary = rep.get("summary") if isinstance(rep.get("summary"), dict) else {}

            def merge_back():
                st = self.store
                st.check_external()
                if st.merge_doc(rep["notes"]):
                    st.save()
                    self.notesChanged.emit()
                self._update(pid, last_sync=int(rep.get("time") or 0), last_ok=now_ms(), problem="",
                             summary=json.dumps(summary))
            self._on_main(merge_back)
            return True

        for peer in list(self.peers):
            if peer.get("pc_id") == self.my_id():
                continue
            if one(peer):
                ok.append(peer["pc_id"])
        if len(ok) > 1:                                   # earlier PCs get what came from the later ones
            for pid in ok[:-1]:
                for peer in list(self.peers):
                    if peer.get("pc_id") == pid:
                        one(peer)
        self._last_hash = self._on_main(lambda: doc_hash(self.store.document()))
        return len(ok)
