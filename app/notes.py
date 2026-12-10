"""Notes: flexible repeat rules, done / not-interested states, checklists, colors, reminders,
and a merge-based sync file (so a synced folder can be shared between computers)."""
from __future__ import annotations

import json
import os
import shutil
import uuid
from dataclasses import asdict, dataclass, field, fields
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import List, Optional

from . import repeat
from .repeat import is_repeating, make_rule, rule_from_legacy
from .syncmerge import instant, merge, stamp_now

NONE_RULE = {"kind": "none", "n": 1, "end": "never"}
KEEP_BACKUPS = 10


_last_ms = 0


def _now() -> str:
    """Edit stamps are UTC with milliseconds (2026-12-07T15:40:12.123Z) so the phone and the PC compare them as instants.
    Two edits made by this app never get the same stamp (a quick second edit still counts as newer)."""
    global _last_ms
    import time as _t
    ms = max(int(_t.time() * 1000), _last_ms + 1)
    _last_ms = ms
    return stamp_now(ms)


@dataclass
class Note:
    id: str
    text: str
    greg: str                                  # ISO date: the day the note was created for (rule anchor)
    rule: dict = field(default_factory=lambda: dict(NONE_RULE))
    color: str = ""                            # "" = default note color
    highlight: str = "full"                    # how its day is marked in the grid: none | dot | full
    items: list = field(default_factory=list)  # checklist item texts
    ticks: dict = field(default_factory=dict)  # occurrence ISO -> [ticked item indexes]
    done_dates: list = field(default_factory=list)   # occurrences marked done (notes without checklist)
    skipped: list = field(default_factory=list)      # occurrences marked "not interested" (only this one)
    dropped: bool = False                      # "not interested anymore" (whole note)
    rtime: str = ""                            # reminder time "HH:MM" ("" = none)
    roffset: int = 0                           # the reminder comes this many days BEFORE the occurrence (negative = after)
    rstate: dict = field(default_factory=dict) # occurrence ISO -> "ack" | ISO datetime it is snoozed until
    created: str = ""
    updated: str = ""                          # time of the last CONTENT change (per-day changes use day_updated)
    updated_by: str = ""                       # "pc" | "phone"
    day_updated: dict = field(default_factory=dict)  # occurrence ISO -> stamp of its last per-day change
    conflict: bool = False                     # a copy kept because the phone and the PC both changed this note
    conflict_of: str = ""
    extra: dict = field(default_factory=dict)  # keys this version does not know (kept untouched for the phone)

    @property
    def start(self) -> date:
        return date.fromisoformat(self.greg)

    @property
    def repeating(self) -> bool:
        return is_repeating(self.rule)


_NAMES = None
_DEFAULTS = {}


def _clean(data: dict):
    """Make the known keys the right type, so a damaged or odd note from another device cannot crash the drawing."""
    for k, kind in (("text", str), ("color", str), ("highlight", str), ("rtime", str), ("created", str),
                    ("updated", str), ("updated_by", str), ("conflict_of", str)):
        if k in data and not isinstance(data[k], kind):
            data[k] = "" if data[k] is None else str(data[k])
    for k in ("ticks", "rstate", "day_updated"):
        if k in data and not isinstance(data[k], dict):
            data[k] = {}
    if "ticks" in data:
        data["ticks"] = {str(d): [int(i) for i in v if isinstance(i, (int, float)) and not isinstance(i, bool)]
                         for d, v in data["ticks"].items() if isinstance(v, list)}
    for k in ("items", "done_dates", "skipped"):
        if k in data and not isinstance(data[k], list):
            data[k] = []
    if "items" in data:
        data["items"] = [str(i) for i in data["items"]]
    for k in ("dropped", "conflict"):
        if k in data:
            data[k] = bool(data[k])
    if "roffset" in data:
        try:
            data["roffset"] = int(data["roffset"] or 0)
        except (TypeError, ValueError):
            data["roffset"] = 0
    if "rule" in data and not isinstance(data["rule"], dict):
        del data["rule"]
    if data.get("highlight") not in (None, "none", "dot", "full"):
        data["highlight"] = "full"


def _note_from_dict(item: dict) -> Note:
    global _NAMES
    if _NAMES is None:
        _NAMES = {f.name for f in fields(Note)} - {"extra"}
    data = {k: v for k, v in item.items() if k in _NAMES}
    extra = {k: v for k, v in item.items() if k not in _NAMES}
    if not isinstance(data.get("id"), str) or not data["id"]:
        raise ValueError("note without id")
    _clean(data)
    start = date.fromisoformat(data["greg"])
    if "rule" not in data:                       # first-version notes
        data["rule"] = rule_from_legacy(item.get("repeat", "none"), start, item.get("hm"), item.get("hd"))
        for k in ("repeat", "hm", "hd"):
            extra.pop(k, None)
    data.setdefault("text", "")
    data.setdefault("updated", data.get("created", ""))
    n = Note(**data)
    n.extra = extra
    return n


def note_to_dict(n: Note) -> dict:
    d = dict(n.extra)
    d.update(asdict(n))
    del d["extra"]
    if not n.conflict:
        del d["conflict"]
    if not n.conflict_of:
        del d["conflict_of"]
    if not n.updated_by:
        del d["updated_by"]
    return d


def merge_notes(local: dict, ltomb: dict, remote: dict, rtomb: dict):
    """Merge two {id: Note} sets with tombstones; newest `updated` wins, deletions win over older edits."""
    tomb = dict(ltomb)
    for k, v in rtomb.items():
        if k not in tomb or instant(v) > instant(tomb[k]):
            tomb[k] = v
    out = {}
    for nid in set(local) | set(remote):
        cands = [x for x in (local.get(nid), remote.get(nid)) if x is not None]
        best = cands[0]
        for c in cands[1:]:
            if instant(c.updated) > instant(best.updated):
                best = c
        if nid in tomb and instant(tomb[nid]) >= instant(best.updated):
            continue
        out[nid] = best
    return out, tomb


def _now_ms() -> int:
    return instant(stamp_now())


def _canon(doc) -> str:
    return json.dumps(doc, sort_keys=True, ensure_ascii=False)


class NoteStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.notes: List[Note] = []
        self.deleted: dict = {}
        self._top: dict = {}      # unknown top-level keys of notes.json (kept)
        self._raw: list = []      # notes this version cannot read (kept untouched, e.g. made by a newer phone app)
        self._mtime = 0.0
        self.rev = 0          # goes up whenever the notes may have changed (the calendar caches per month by it)
        self.load()

    # ---------- persistence ----------
    @staticmethod
    def _read_doc(path: Path) -> dict:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("notes file is not an object")
        return data

    def _set_doc(self, doc: dict):
        notes, raw = {}, []
        items = doc.get("notes")
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            try:
                n = _note_from_dict(item)
                notes[n.id] = n
            except Exception:  # noqa: BLE001 - keep a note we cannot read as it is
                if isinstance(item.get("id"), str) and item["id"]:
                    raw.append(item)
        dl = doc.get("deleted")
        self.notes = list(notes.values())
        self._raw = raw
        self.deleted = {str(k): v for k, v in dl.items()} if isinstance(dl, dict) else {}
        self._top = {k: v for k, v in doc.items() if k not in ("version", "notes", "deleted")}

    def _read(self, path: Path):
        """({id: Note}, tombstones) of a notes file (any version)."""
        tmp = NoteStore.__new__(NoteStore)
        tmp._set_doc(self._read_doc(path))
        return {n.id: n for n in tmp.notes}, tmp.deleted

    def _stat(self):
        """The file's exact change time and size: a change by a sync service inside the same clock tick (the
        size differs) is not missed."""
        try:
            st = self.path.stat()
            return (st.st_mtime_ns, st.st_size)
        except OSError:
            return 0.0

    def load(self):
        self.rev += 1
        self.notes, self.deleted, self._raw, self._top = [], {}, [], {}
        try:
            self._set_doc(self._read_doc(self.path))
        except FileNotFoundError:
            pass
        except Exception:  # noqa: BLE001
            try:
                os.replace(self.path, self.path.with_suffix(".broken.json"))
            except OSError:
                pass
        self._mtime = self._stat()

    def _payload(self) -> dict:
        doc = dict(self._top)
        doc.update({"version": 3, "notes": [note_to_dict(n) for n in self.notes] + [dict(r) for r in self._raw],
                    "deleted": self.deleted})
        return doc

    def document(self) -> dict:
        """The whole notes.json content (what the phone receives)."""
        return self._payload()

    def merge_doc(self, other: dict, last_sync: int = 0, make_conflicts: bool = False) -> bool:
        """Merge another device's notes.json content into memory (no save). True if anything changed."""
        before = self._payload()
        merged = merge(before, other, last_sync=last_sync, make_conflicts=make_conflicts, now=_now_ms())
        self.rev += 1
        changed = _canon(merged) != _canon(before)
        self._set_doc(merged)
        return changed

    def merge_disk(self) -> bool:
        """Merge what is on disk into memory. True if anything changed in memory."""
        if not self.path.exists():
            return False
        try:
            disk = self._read_doc(self.path)
        except Exception:  # noqa: BLE001
            return False
        return self.merge_doc(disk)

    def save(self):
        self.rev += 1
        if self._stat() != self._mtime:          # another computer changed the file: merge first
            self.merge_disk()
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._payload(), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)
        self._mtime = self._stat()

    def check_external(self) -> bool:
        """Call periodically: picks up changes made by a sync service. True if notes changed."""
        if self._stat() == self._mtime:
            return False
        changed = self.merge_disk()
        self._mtime = self._stat()
        return changed

    def set_path(self, new_path: Path):
        """Move to another file (e.g. a synced folder), merging whatever is already there."""
        new_path = Path(new_path)
        if new_path.resolve() == self.path.resolve():
            return
        self.path = new_path
        self._mtime = 0.0
        self.merge_disk()
        self.save()

    # ---------- backups ----------
    def backup(self, keep: int = KEEP_BACKUPS) -> Optional[Path]:
        """At most one dated backup per day, keeping the newest `keep` files."""
        if not self.path.exists():
            return None
        bdir = self.path.parent / "backups"
        bdir.mkdir(exist_ok=True)
        today = date.today().strftime("%Y%m%d")
        existing = sorted(bdir.glob("notes-*.json"))
        made = None
        if not any(p.name.startswith(f"notes-{today}") for p in existing):
            made = bdir / f"notes-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
            shutil.copy2(self.path, made)
            existing = sorted(bdir.glob("notes-*.json"))
        for old in existing[:-keep] if len(existing) > keep else []:
            try:
                old.unlink()
            except OSError:
                pass
        return made

    # ---------- editing ----------
    def _find(self, nid: str) -> Optional[Note]:
        return next((n for n in self.notes if n.id == nid), None)

    def _live(self, n: Note) -> Note:
        """The store's current object for a note (after a sync, a dialog may still hold an older copy)."""
        return self._find(n.id) or n

    @staticmethod
    def _touch(n: Note):
        """A content change (text, items, rule, colour, reminder time...)."""
        n.updated = _now()
        n.updated_by = "pc"
        if n.conflict:                 # editing a conflict copy means the user is keeping it
            n.conflict, n.conflict_of = False, ""

    @staticmethod
    def _touch_day(n: Note, key: str):
        """A change to one day only (tick, done, skip, snooze, dismiss): it must not count as a content change."""
        n.day_updated[key] = _now()

    def add(self, d: date, text: str, rule=None, adjust: int = 0, **extra) -> Note:
        if rule is None or rule == "none":
            rule = dict(NONE_RULE)
        elif isinstance(rule, str):             # "gregorian" / "hijri" yearly (first-version style)
            rule = rule_from_legacy(rule, d, adj=adjust)
        now = _now()
        note = Note(id=uuid.uuid4().hex, text=text.strip(), greg=d.isoformat(), rule=rule,
                    created=now, updated=now, updated_by="pc", **extra)
        self.notes.append(note)
        self.save()
        return note

    def update(self, nid: str, **fields_) -> Optional[Note]:
        n = self._find(nid)
        if not n:
            return None
        for k, v in fields_.items():
            if k == "text":
                v = v.strip()
            setattr(n, k, v)
        self._touch(n)
        self.save()
        return n

    def delete(self, nid: str):
        self.notes = [n for n in self.notes if n.id != nid]
        self._raw = [r for r in self._raw if r.get("id") != nid]
        self.deleted[nid] = _now()
        self.save()

    # ---------- occurrences ----------
    def matches(self, n: Note, d: date, adj: int = 0) -> bool:
        if n.dropped or d.isoformat() in n.skipped:
            return False
        try:
            return repeat.matches(n.rule, n.start, d, adj)
        except (KeyError, ValueError):
            return False

    def notes_for(self, d: date, adj: int = 0) -> List[Note]:
        return [n for n in self.notes if self.matches(n, d, adj)]

    def search(self, query: str) -> List[Note]:
        q = query.strip().lower()
        if not q:
            return list(self.notes)
        return [n for n in self.notes if q in n.text.lower() or any(q in i.lower() for i in n.items)]

    # ---------- done / checklist / not interested ----------
    def is_done(self, n: Note, d: date) -> bool:
        key = d.isoformat()
        if n.items:
            return len(set(n.ticks.get(key, [])) & set(range(len(n.items)))) == len(n.items)
        return key in n.done_dates

    def set_done(self, n: Note, d: date, value: bool):
        n = self._live(n)
        key = d.isoformat()
        if n.items:
            n.ticks[key] = list(range(len(n.items))) if value else []
        else:
            if value and key not in n.done_dates:
                n.done_dates.append(key)
            if not value and key in n.done_dates:
                n.done_dates.remove(key)
        self._touch_day(n, key)
        self.save()

    def set_item(self, n: Note, d: date, index: int, value: bool):
        n = self._live(n)
        key = d.isoformat()
        cur = set(n.ticks.get(key, []))
        (cur.add if value else cur.discard)(index)
        n.ticks[key] = sorted(cur)
        self._touch_day(n, key)
        self.save()

    def skip_occurrence(self, n: Note, d: date):
        n = self._live(n)
        if d.isoformat() not in n.skipped:
            n.skipped.append(d.isoformat())
        self._touch_day(n, d.isoformat())
        self.save()

    def drop(self, n: Note):
        n = self._live(n)
        n.dropped = True
        self._touch(n)
        self.save()

    def restore(self, n: Note):
        n = self._live(n)
        n.dropped = False
        self._touch(n)
        self.save()

    # ---------- reminders ----------
    def due_reminders(self, now: datetime, adj: int = 0, lookback_days: int = 7):
        """[(note, occurrence_date, due_datetime)] that should pop up now (also missed ones)."""
        out = []
        for n in self.notes:
            if not n.rtime or n.dropped:
                continue
            try:
                hh, mm = (int(x) for x in n.rtime.split(":"))
            except ValueError:
                continue
            try:
                off = int(n.roffset or 0)
            except (TypeError, ValueError):
                off = 0
            cands = {now.date() - timedelta(days=k) + timedelta(days=off) for k in range(lookback_days + 1)}
            for key, st in n.rstate.items():
                if st != "ack":
                    try:
                        cands.add(date.fromisoformat(key))
                    except ValueError:
                        pass
            for d in cands:
                if d - timedelta(days=off) > now.date() or not self.matches(n, d, adj) or self.is_done(n, d):
                    continue
                st = n.rstate.get(d.isoformat())
                if st == "ack":
                    continue
                at = datetime.combine(d - timedelta(days=off), time(hh, mm))
                if st:
                    try:
                        at = datetime.fromisoformat(st)
                    except ValueError:
                        pass
                if at <= now:
                    out.append((n, d, at))
        out.sort(key=lambda t: t[2])
        return out

    def snooze(self, n: Note, d: date, until: datetime):
        n = self._live(n)
        n.rstate[d.isoformat()] = until.isoformat(timespec="seconds")
        self._touch_day(n, d.isoformat())
        self.save()

    def ack(self, n: Note, d: date):
        n = self._live(n)
        n.rstate[d.isoformat()] = "ack"
        self._touch_day(n, d.isoformat())
        self.save()

    # ---------- manual backup files ----------
    def export_to(self, path: Path):
        Path(path).write_text(json.dumps(self._payload(), ensure_ascii=False, indent=2), encoding="utf-8")

    def import_from(self, path: Path) -> int:
        doc = self._read_doc(path)
        have = {n.id for n in self.notes}
        tmp = NoteStore.__new__(NoteStore)
        tmp._set_doc(doc)
        added = sum(1 for n in tmp.notes if n.id not in have)
        if self.merge_doc(doc) or added:
            self.save()
        return added
