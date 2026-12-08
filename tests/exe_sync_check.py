"""Checks the BUILT Roznegar.exe's phone sync (used by the Windows CI):
  python tests/exe_sync_check.py prepare <data_dir>   -> settings.json with sync on and a known test phone
  python tests/exe_sync_check.py check <data_dir>     -> syncs a note to the running exe and checks notes.json"""
import base64
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

KEY = bytes(range(32))
PID = "00c1test0phone01"


def prepare(d: Path):
    d.mkdir(parents=True, exist_ok=True)
    (d / "settings.json").write_text(json.dumps({
        "sync_enabled": True, "sync_pc_id": "0123456789abcdef",
        "sync_phones": [{"id": PID, "name": "CI phone", "key": base64.b64encode(KEY).decode(), "last": 0}],
    }), encoding="utf-8")


def check(d: Path):
    from app.syncmerge import stamp_now
    from test_phonesync import Phone, http, note
    base = "http://127.0.0.1:47331"
    for _ in range(30):
        try:
            st, hello = http("GET", base + "/hello")
            break
        except Exception:  # noqa: BLE001
            time.sleep(1)
    else:
        raise SystemExit("the exe's sync server did not answer")
    assert hello["pc_id"] == "0123456789abcdef", hello
    ph = Phone(base, pid=PID, name="CI phone")
    ph.key = KEY
    ph.notes["notes"].append(note("ci1", "from the CI phone", updated=stamp_now()))
    st, r = ph.sync()
    assert st == 200 and r["summary"]["added"] == 1, (st, r)
    time.sleep(0.5)
    pc = json.loads((d / "notes.json").read_text(encoding="utf-8"))
    assert [n["text"] for n in pc["notes"]] == ["from the CI phone"], pc
    print("exe sync check OK:", hello["name"], r["summary"])


if __name__ == "__main__":
    {"prepare": prepare, "check": check}[sys.argv[1]](Path(sys.argv[2]))
