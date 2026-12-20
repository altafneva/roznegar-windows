"""Checks the built installer on real Windows (used by the CI):

1. fresh install over an old Roznegar: the old notes and settings are moved over, the old start-up entry goes away
2. the installed Mawaqit.exe starts and keeps running
3. installing the same setup again while the app runs (an upgrade): the app is closed, upgraded, the notes are kept
4. uninstalling removes the program but never the notes

usage: python tests/installer_check.py dist-installer\\Mawaqit-Setup-1.4.2.exe
"""
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.notes import NoteStore  # noqa: E402

SETUP = Path(sys.argv[1]).resolve()
APPDATA = Path(os.environ["APPDATA"])
LOCAL = Path(os.environ["LOCALAPPDATA"])
OLD = APPDATA / "Roznegar"
NEW = APPDATA / "Mawaqit"
APP_DIR = LOCAL / "Programs" / "Mawaqit"
EXE = APP_DIR / "Mawaqit.exe"
LNK = APPDATA / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Mawaqit.lnk"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def step(msg):
    print("==", msg, flush=True)


def fail(msg):
    print("FAILED:", msg, flush=True)
    subprocess.run(["taskkill", "/F", "/IM", "Mawaqit.exe"], capture_output=True)
    sys.exit(1)


def run_setup():
    r = subprocess.run([str(SETUP), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"], timeout=300)
    if r.returncode != 0:
        fail(f"setup returned {r.returncode}")


def running() -> bool:
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Mawaqit.exe"], capture_output=True, text=True).stdout
    return "Mawaqit.exe" in out


def texts(folder: Path):
    return sorted(n.text for n in NoteStore(folder / "notes.json").notes)


def run_value(name):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            return winreg.QueryValueEx(k, name)[0]
    except FileNotFoundError:
        return None


def main():
    import winreg
    step("prepare an old Roznegar install (notes, settings, start-with-Windows entry)")
    for p in (NEW, OLD, APP_DIR):
        shutil.rmtree(p, ignore_errors=True)
    OLD.mkdir(parents=True)
    st = NoteStore(OLD / "notes.json")
    st.add(date(2026, 12, 20), "note from Roznegar")
    (OLD / "settings.json").write_text(json.dumps({"theme": "rose_glass", "language": "en", "autostart": True}),
                                       encoding="utf-8")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, "Roznegar", 0, winreg.REG_SZ, r'"C:\old\Roznegar\Roznegar.exe"')

    step("fresh install")
    run_setup()
    if not EXE.exists():
        fail(f"{EXE} missing after install")
    if not LNK.exists():
        fail("no Start menu shortcut")
    if run_value("Roznegar") is not None:
        fail("the old Roznegar start-up entry is still there")

    step("first start: the notes and settings move over")
    subprocess.Popen([str(EXE)])
    time.sleep(12)
    if not running():
        fail("Mawaqit.exe is not running after the first start")
    if texts(NEW) != ["note from Roznegar"]:
        fail(f"notes not moved over: {texts(NEW)}")
    s = json.loads((NEW / "settings.json").read_text(encoding="utf-8"))
    # settings from before 1.4 switch once to the gold design (royal_wall); everything else is kept
    if s.get("theme") != "royal_wall" or s.get("language") != "en" or s.get("autostart") is not True:
        fail(f"settings not kept: {s}")
    v = run_value("Mawaqit") or ""
    if "Mawaqit.exe" not in v:
        fail(f"start with Windows not moved to Mawaqit.exe: {v!r}")

    step("upgrade while the app runs (a note added in between must survive)")
    subprocess.run(["taskkill", "/F", "/IM", "Mawaqit.exe"], capture_output=True)
    time.sleep(1)
    st = NoteStore(NEW / "notes.json")
    st.add(date(2026, 12, 21), "note added in Mawaqit")
    s["theme"] = "rose_glass"                     # a theme chosen in 1.4 must survive the upgrade
    (NEW / "settings.json").write_text(json.dumps(s), encoding="utf-8")
    subprocess.Popen([str(EXE)])
    time.sleep(8)
    if not running():
        fail("Mawaqit.exe did not start again")
    run_setup()
    time.sleep(2)
    if not EXE.exists():
        fail("exe missing after the upgrade")
    if texts(NEW) != ["note added in Mawaqit", "note from Roznegar"]:
        fail(f"notes changed by the upgrade: {texts(NEW)}")
    subprocess.Popen([str(EXE)])
    time.sleep(8)
    if not running():
        fail("Mawaqit.exe does not run after the upgrade")
    if texts(NEW) != ["note added in Mawaqit", "note from Roznegar"]:
        fail(f"notes changed after the upgraded app started: {texts(NEW)}")
    s = json.loads((NEW / "settings.json").read_text(encoding="utf-8"))
    if s.get("theme") != "rose_glass":
        fail(f"the chosen theme was not kept by the upgrade: {s.get('theme')}")

    step("uninstall keeps the notes")
    unins = sorted(APP_DIR.glob("unins*.exe"))
    if not unins:
        fail("no uninstaller")
    subprocess.run([str(unins[-1]), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], timeout=300)
    for _ in range(30):
        if not EXE.exists():
            break
        time.sleep(1)
    if EXE.exists():
        fail("exe still there after uninstall")
    if texts(NEW) != ["note added in Mawaqit", "note from Roznegar"]:
        fail("uninstall touched the notes")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        try:
            winreg.DeleteValue(k, "Mawaqit")
        except FileNotFoundError:
            pass
    print("installer test OK", flush=True)


if __name__ == "__main__":
    main()
