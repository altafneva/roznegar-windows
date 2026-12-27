"""End-to-end test of the Wi-Fi phone sync: runs the real server (python -m app.phonesync) and talks to it like the
phone app does (PROTOCOL.md). Also checks the shared merge vectors and the built-in AES-GCM.
Run:  python tests\\test_phonesync.py"""
import base64
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.aesgcm import AESGCM, _PureGCM  # noqa: E402
from app.syncmerge import instant, merge, stamp_now  # noqa: E402

VECTORS = ROOT / "tests" / "sync_vectors"


def http(method, url, body=None, headers=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def note(nid, text, greg="2026-12-07", updated="2026-12-01T10:00:00.000Z", **kw):
    n = {"id": nid, "text": text, "greg": greg, "rule": {"kind": "none", "n": 1, "end": "never"}, "color": "",
         "highlight": "dot", "items": [], "ticks": {}, "done_dates": [], "skipped": [], "dropped": False, "rtime": "",
         "rstate": {}, "created": "2026-11-01T08:00:00.000Z", "updated": updated}
    n.update(kw)
    return n


class Phone:
    def __init__(self, base, pid=None, name="Test phone"):
        self.base, self.pid, self.name = base, pid or secrets.token_hex(8), name
        self.key = None
        self.notes = {"version": 3, "notes": [], "deleted": {}}
        self.last_sync = 0

    def pair(self, code):
        st, j = http("POST", self.base + "/pair", {"code": code, "phone_id": self.pid, "phone_name": self.name})
        if st == 200:
            self.key = base64.b64decode(j["key"])
        return st, j

    def sync(self, t=None, key=None, pure=False):
        _, hello = http("GET", self.base + "/hello")
        t = str(hello["time"] if t is None else t)
        key = key or self.key
        plain = json.dumps({"notes": self.notes, "last_sync": self.last_sync, "phone_name": self.name}).encode()
        nonce = secrets.token_bytes(12)
        ct = AESGCM(key, pure=pure).encrypt(nonce, plain, f"req|{self.pid}|{t}".encode())
        st, j = http("POST", self.base + "/sync", {"n": base64.b64encode(nonce).decode(), "c": base64.b64encode(ct).decode()},
                     {"X-Phone": self.pid, "X-Time": t, "Content-Type": "application/json"})
        if st != 200:
            return st, j
        resp = json.loads(AESGCM(key).decrypt(base64.b64decode(j["n"]), base64.b64decode(j["c"]),
                                              f"resp|{self.pid}|{t}".encode()))
        self.notes = merge(self.notes, resp["notes"])
        self.last_sync = resp["time"]
        return st, resp


class CryptoAndVectors(unittest.TestCase):
    def test_pure_gcm_matches_library(self):
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM as Lib
        except ImportError:
            self.skipTest("cryptography not installed")
        for n in (0, 1, 15, 16, 17, 33, 1000, 5000):
            k, nonce, p, a = os.urandom(32), os.urandom(12), os.urandom(n), os.urandom(n % 29)
            c = Lib(k).encrypt(nonce, p, a)
            self.assertEqual(_PureGCM(k).encrypt(nonce, p, a), c)
            self.assertEqual(_PureGCM(k).decrypt(nonce, c, a), p)

    def test_pure_gcm_known_answer(self):
        # NIST GCM test case 14 (AES-256, zero key/iv, one zero block)
        k, iv, p = bytes(32), bytes(12), bytes(16)
        c = _PureGCM(k).encrypt(iv, p, b"")
        self.assertEqual(c.hex(), "cea7403d4d606b6e074ec5d3baf39d18" "d0d1c8a799996bf0265b98b5d48ab919")

    def test_tamper_rejected(self):
        k, iv = os.urandom(32), os.urandom(12)
        c = bytearray(_PureGCM(k).encrypt(iv, b"hello world", b"aad"))
        c[0] ^= 1
        with self.assertRaises(Exception):
            AESGCM(k, pure=True).decrypt(iv, bytes(c), b"aad")

    def test_shared_vectors(self):
        files = sorted(VECTORS.glob("*.json"))
        self.assertGreaterEqual(len(files), 19)
        for f in files:
            v = json.loads(f.read_text(encoding="utf-8"))
            r = merge(v["a"], v["b"], v["last_sync"], v["make_conflicts"], v["now"])
            self.assertEqual(r, v["expected"], f.name)
            self.assertEqual(merge(r, v["b"], 0, False, v["now"])["notes"], r["notes"], f.name + " idempotent")

    def test_stamps(self):
        s = stamp_now(1796644800123)
        self.assertEqual(s, "2026-12-07T12:00:00.123Z")
        self.assertEqual(instant(s), 1796644800123)
        self.assertEqual(instant("2026-12-07T15:30:00.123+03:30"), 1796644800123)


class ServerEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        import socket
        with socket.socket() as s:            # a free port, so a stuck earlier run cannot get in the way
            s.bind(("127.0.0.1", 0))
            cls.port = s.getsockname()[1]
        cls.data = Path(cls.tmp.name)
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
        cls.proc = subprocess.Popen([sys.executable, "-m", "app.phonesync", "--data", str(cls.data), "--code", "4831",
                                     "--port", str(cls.port), "--no-beacon"], cwd=str(ROOT), env=env,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        line = cls.proc.stdout.readline()
        assert line.startswith("ready"), line
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.proc.kill()
        cls.proc.wait()
        cls.tmp.cleanup()

    def pc_notes(self):
        return json.loads((self.data / "notes.json").read_text(encoding="utf-8"))

    def write_pc(self, doc):
        # the server picks this up itself before merging (as with a synced data folder)
        p = self.data / "notes.json"
        p.write_text(json.dumps(doc), encoding="utf-8")
        os.utime(p, (time.time() + 5, time.time() + 5))

    def test_all(self):
        st, hello = http("GET", self.base + "/hello")
        self.assertEqual(st, 200)
        self.assertEqual(hello["app"], "MAWAQIT-SYNC-1")
        self.assertTrue(hello["pairing"])

        ph = Phone(self.base)
        # wrong codes count down
        st, j = ph.pair("0000")
        self.assertEqual((st, j), (403, {"error": "wrong_code", "left": 4}))
        # right code
        st, j = ph.pair("4831")
        self.assertEqual(st, 200)
        self.assertEqual(len(ph.key), 32)
        self.assertEqual(j["pc_id"], hello["pc_id"])
        # window closes after a pairing
        self.assertEqual(Phone(self.base).pair("4831")[0], 409)
        self.assertFalse(http("GET", self.base + "/hello")[1]["pairing"])

        # phone -> PC
        ph.notes["notes"].append(note("p1", "from phone", updated=stamp_now()))
        st, r = ph.sync()
        self.assertEqual(st, 200)
        self.assertEqual(r["summary"], {"added": 1, "changed": 0, "deleted": 0, "conflicts": 0})
        self.assertEqual([n["text"] for n in self.pc_notes()["notes"]], ["from phone"])
        self.assertEqual(self.pc_notes()["version"], 3)

        # PC edits text, phone ticks a day: both survive
        doc = self.pc_notes()
        doc["notes"][0]["text"] = "edited on PC"
        doc["notes"][0]["items"] = ["milk", "bread"]
        doc["notes"][0]["updated"] = stamp_now()
        self.write_pc(doc)
        time.sleep(0.01)
        pn = ph.notes["notes"][0]
        pn["ticks"] = {"2026-12-07": [1]}
        pn["day_updated"] = {"2026-12-07": stamp_now()}
        st, r = ph.sync()
        self.assertEqual(st, 200)
        n = self.pc_notes()["notes"][0]
        self.assertEqual(n["text"], "edited on PC")
        self.assertEqual(n["ticks"], {"2026-12-07": [1]})
        self.assertEqual(ph.notes["notes"][0]["text"], "edited on PC")

        # both change the text after the last sync -> conflict copy
        doc = self.pc_notes()
        doc["notes"][0]["text"] = "PC wins?"
        doc["notes"][0]["updated"] = stamp_now()
        self.write_pc(doc)
        time.sleep(0.01)
        ph.notes["notes"][0]["text"] = "phone wins?"
        ph.notes["notes"][0]["updated"] = stamp_now()
        st, r = ph.sync()
        self.assertEqual(r["summary"]["conflicts"], 1)
        texts = sorted(x["text"] for x in self.pc_notes()["notes"])
        self.assertEqual(texts, ["PC wins?", "phone wins?"])
        self.assertTrue(any(x.get("conflict") for x in self.pc_notes()["notes"]))
        self.assertEqual(sorted(x["text"] for x in ph.notes["notes"]), texts)

        # delete on the phone
        for x in list(ph.notes["notes"]):
            ph.notes["deleted"][x["id"]] = stamp_now()
        ph.notes["notes"] = []
        st, r = ph.sync()
        self.assertEqual(r["summary"]["deleted"], 2)
        self.assertEqual(self.pc_notes()["notes"], [])

        # unknown keys kept on the PC
        ph.notes["notes"].append(note("p2", "x", updated=stamp_now(), future_key={"a": 1}))
        ph.notes["future_top"] = 7
        ph.sync()
        pc = self.pc_notes()
        self.assertEqual(pc["notes"][0]["future_key"], {"a": 1})

        # safety copies exist
        self.assertTrue(list((self.data / "sync-backups").glob("notes-*.json")))

        # errors
        st, j = ph.sync(t=int(time.time() * 1000) - 10 * 60_000)
        self.assertEqual((st, j["error"]), (409, "clock"))
        self.assertEqual(ph.sync(key=os.urandom(32))[1], {"error": "bad_key"})
        self.assertEqual(Phone(self.base).sync(key=os.urandom(32))[1], {"error": "unknown_phone"})
        st, j = http("POST", self.base + "/sync", None, {"X-Phone": ph.pid, "X-Time": "x"})
        self.assertIn(st, (403, 409))
        self.assertEqual(http("GET", self.base + "/nope")[0], 404)

        # the pure-Python cipher on the phone side is accepted too
        self.assertEqual(ph.sync(pure=True)[0], 200)

        # the phone stays paired after a server restart (key kept in settings.json)
        settings = json.loads((self.data / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(settings["sync_phones"][0]["id"], ph.pid)
        self.assertGreater(settings["sync_phones"][0]["last"], 0)

    def test_pairing_qr_text(self):
        """The text of the pairing QR code reads back as the same values (PROTOCOL.md, "QR code")."""
        from urllib.parse import parse_qs, urlsplit
        from app.phonesync import pair_uri
        u = urlsplit(pair_uri(["192.168.1.20", "10.0.0.5", "1", "2", "5"], 47331, "0831", "ab-12", "رایانه‌ی A&B + 1"))
        self.assertEqual((u.scheme, u.netloc), ("mawaqit", "pair"))
        q = {k: v[0] for k, v in parse_qs(u.query, strict_parsing=True).items()}
        self.assertEqual(q, {"v": "1", "h": "192.168.1.20,10.0.0.5,1,2", "p": "47331", "c": "0831", "i": "ab-12",
                             "n": "رایانه‌ی A&B + 1"})
        self.assertNotIn("+", u.query)


if __name__ == "__main__":
    unittest.main(verbosity=1)
