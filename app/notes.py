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

NONE_RULE = {"kind": "none", "n": 1, "end": "never"}
KEEP_BACKUPS = 10


def _now() -> str:
    return datetime.now().isoformat()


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
    updated: str = ""

    @property
    def start(self) -> date:
        return date.fromisoformat(self.greg)

    @property
    def repeating(self) -> bool:
        return is_repeating(self.rule)


def _note_from_dict(item: dict) -> Note:
    names = {f.name for f in fields(Note)}
    data = {k: v for k, v in item.items() if k in names}
    start = date.fromisoformat(data["greg"])
    if "rule" not in data:                       # first-version notes
        data["rule"] = rule_from_legacy(item.get("repeat", "none"), start, item.get("hm"), item.get("hd"))
    data.setdefault("updated", data.get("created", ""))
    return Note(**data)


def merge_notes(local: dict, ltomb: dict, remote: dict, rtomb: dict):
    """Merge two {id: Note} sets with tombstones; newest `updated` wins, deletions win over older edits."""
    tomb = dict(ltomb)
    for k, v in rtomb.items():
        if k not in tomb or v > tomb[k]:
            tomb[k] = v
    out = {}
    for nid in set(local) | set(remote):
        cands = [x for x in (local.get(nid), remote.get(nid)) if x is not None]
        best = cands[0]
        for c in cands[1:]:
            if c.updated > best.updated:
                best = c
        if nid in tomb and tomb[nid] >= best.updated:
            continue
        out[nid] = best
    return out, tomb


class NoteStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.notes: List[Note] = []
        self.deleted: dict = {}
        self._mtime = 0.0
        self.rev = 0          # goes up whenever the notes may have changed (the calendar caches per month by it)
        self.load()

    # ---------- persistence ----------
    def _read(self, path: Path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        notes = {}
        for item in data.get("notes", []):
            try:
                n = _note_from_dict(item)
                notes[n.id] = n
            except Exception:  # noqa: BLE001 - skip a damaged entry, keep the rest
                continue
        return notes, dict(data.get("deleted", {}))

    def _stat(self) -> float:
        try:
            return self.path.stat().st_mtime
        except OSError:
            return 0.0

    def load(self):
        self.rev += 1
        self.notes, self.deleted = [], {}
        try:
            notes, tomb = self._read(self.path)
            self.notes, self.deleted = list(notes.values()), tomb
        except FileNotFoundError:
            pass
        except Exception:  # noqa: BLE001
            try:
                self.path.rename(self.path.with_suffix(".broken.json"))
            except OSError:
                pass
        self._mtime = self._stat()

    def _payload(self) -> dict:
        return {"version": 2, "notes": [asdict(n) for n in self.notes], "deleted": self.deleted}

    def merge_disk(self) -> bool:
        """Merge what is on disk into memory. True if anything changed in memory."""
        if not self.path.exists():
            return False
        try:
            rn, rt = self._read(self.path)
        except Exception:  # noqa: BLE001
            return False
        local = {n.id: n for n in self.notes}
        merged, tomb = merge_notes(local, self.deleted, rn, rt)
        self.rev += 1
        before = json.dumps(self._payload(), sort_keys=True)
        self.notes = sorted(merged.values(), key=lambda n: (n.greg, n.created))
        self.deleted = tomb
        return json.dumps(self._payload(), sort_keys=True) != before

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

    def add(self, d: date, text: str, rule=None, adjust: int = 0, **extra) -> Note:
        if rule is None or rule == "none":
            rule = dict(NONE_RULE)
        elif isinstance(rule, str):             # "gregorian" / "hijri" yearly (first-version style)
            rule = rule_from_legacy(rule, d, adj=adjust)
        now = _now()
        note = Note(id=uuid.uuid4().hex, text=text.strip(), greg=d.isoformat(), rule=rule,
                    created=now, updated=now, **extra)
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
        n.updated = _now()
        self.save()
        return n

    def delete(self, nid: str):
        self.notes = [n for n in self.notes if n.id != nid]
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
        key = d.isoformat()
        if n.items:
            n.ticks[key] = list(range(len(n.items))) if value else []
        else:
            if value and key not in n.done_dates:
                n.done_dates.append(key)
            if not value and key in n.done_dates:
                n.done_dates.remove(key)
        n.updated = _now()
        self.save()

    def set_item(self, n: Note, d: date, index: int, value: bool):
        key = d.isoformat()
        cur = set(n.ticks.get(key, []))
        (cur.add if value else cur.discard)(index)
        n.ticks[key] = sorted(cur)
        n.updated = _now()
        self.save()

    def skip_occurrence(self, n: Note, d: date):
        if d.isoformat() not in n.skipped:
            n.skipped.append(d.isoformat())
        n.updated = _now()
        self.save()

    def drop(self, n: Note):
        n.dropped = True
        n.updated = _now()
        self.save()

    def restore(self, n: Note):
        n.dropped = False
        n.updated = _now()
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
        n.rstate[d.isoformat()] = until.isoformat(timespec="seconds")
        n.updated = _now()
        self.save()

    def ack(self, n: Note, d: date):
        n.rstate[d.isoformat()] = "ack"
        n.updated = _now()
        self.save()

    # ---------- manual backup files ----------
    def export_to(self, path: Path):
        Path(path).write_text(json.dumps(self._payload(), ensure_ascii=False, indent=2), encoding="utf-8")

    def import_from(self, path: Path) -> int:
        rn, rt = self._read(path)
        have = {n.id for n in self.notes}
        added = sum(1 for k in rn if k not in have)
        local = {n.id: n for n in self.notes}
        merged, tomb = merge_notes(local, self.deleted, rn, rt)
        self.notes = sorted(merged.values(), key=lambda n: (n.greg, n.created))
        self.deleted = tomb
        self.rev += 1
        if added:
            self.save()
        return added
