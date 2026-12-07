"""Export notes for other apps: an .ics calendar file (Google / Outlook / Apple / TickTick calendars) and CSV files
for to-do apps (Todoist, TickTick). Repeating notes are written as one entry per occurrence in the chosen range,
because Roznegar's solar / Islamic repeat rules have no equivalent in other apps."""
from __future__ import annotations

import csv
from datetime import date, datetime, timedelta, timezone

from . import holidays


def occurrences(store, adj: int, start: date, end: date, include_done: bool = True):
    """[(date, Note, done)] of live notes between start and end (inclusive), oldest first."""
    out = []
    d = start
    while d <= end:
        for n in store.notes_for(d, adj):
            done = store.is_done(n, d)
            if include_done or not done:
                out.append((d, n, done))
        d += timedelta(days=1)
    return out


def _title(n):
    first = n.text.strip().splitlines()[0] if n.text.strip() else "Note"
    return first


def _desc(n, d, store):
    lines = n.text.strip().splitlines()[1:]
    ticked = set(n.ticks.get(d.isoformat(), []))
    lines += [("[x] " if i in ticked else "[ ] ") + it for i, it in enumerate(n.items)]
    return "\n".join(lines)


def _local_offset(dt: datetime) -> str:
    off = dt.astimezone().utcoffset() or timedelta(0)
    mins = int(off.total_seconds() // 60)
    sign = "+" if mins >= 0 else "-"
    mins = abs(mins)
    return f"{sign}{mins // 60:02d}{mins % 60:02d}"


# ------------------------------------------------------------------ .ics
def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")


def _fold(line: str) -> str:
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line
    out, cur, size = [], "", 0
    for ch in line:
        b = len(ch.encode("utf-8"))
        if size + b > (75 if not out else 74):
            out.append(cur)
            cur, size = "", 0
        cur += ch
        size += b
    out.append(cur)
    return "\r\n ".join(out)


def build_ics(store, adj: int, start: date, end: date, with_holidays: bool = False) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Roznegar//Calendar//EN", "CALSCALE:GREGORIAN",
         "X-WR-CALNAME:Roznegar"]
    for d, n, done in occurrences(store, adj, start, end):
        L += ["BEGIN:VEVENT", f"UID:{n.id}-{d.isoformat()}@roznegar", f"DTSTAMP:{stamp}"]
        if n.rtime:
            hh, mm = (int(x) for x in n.rtime.split(":"))
            s = datetime(d.year, d.month, d.day, hh, mm)
            e = s + timedelta(minutes=30)
            L += [f"DTSTART:{s:%Y%m%dT%H%M%S}", f"DTEND:{e:%Y%m%dT%H%M%S}"]
        else:
            L += [f"DTSTART;VALUE=DATE:{d:%Y%m%d}", f"DTEND;VALUE=DATE:{d + timedelta(days=1):%Y%m%d}"]
        L.append("SUMMARY:" + _esc(("✓ " if done else "") + _title(n)))
        desc = _desc(n, d, store)
        if desc:
            L.append("DESCRIPTION:" + _esc(desc))
        if done:
            L.append("STATUS:CONFIRMED")
        if n.rtime:
            L += ["BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:" + _esc(_title(n)), "TRIGGER:PT0M", "END:VALARM"]
        L.append("END:VEVENT")
    if with_holidays:
        d = start
        while d <= end:
            for i, name in enumerate(holidays.holidays_for(d, adj)):
                L += ["BEGIN:VEVENT", f"UID:holiday-{d.isoformat()}-{i}@roznegar", f"DTSTAMP:{stamp}",
                      f"DTSTART;VALUE=DATE:{d:%Y%m%d}", f"DTEND;VALUE=DATE:{d + timedelta(days=1):%Y%m%d}",
                      "SUMMARY:" + _esc(name), "TRANSP:TRANSPARENT", "END:VEVENT"]
            d += timedelta(days=1)
    L.append("END:VCALENDAR")
    return "\r\n".join(_fold(x) for x in L) + "\r\n"


def export_ics(path, store, adj, start, end, with_holidays=False):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(build_ics(store, adj, start, end, with_holidays))


# ------------------------------------------------------------------ Todoist CSV
TODOIST_HEADER = ["TYPE", "CONTENT", "DESCRIPTION", "PRIORITY", "INDENT", "AUTHOR", "RESPONSIBLE", "DATE",
                  "DATE_LANG", "TIMEZONE"]


def _todoist_date(d: date, rtime: str) -> str:
    s = f"{d.day} {d:%b} {d.year}"
    return f"{s} {rtime}" if rtime else s


def export_todoist(path, store, adj, start, end):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(TODOIST_HEADER)
        for d, n, done in occurrences(store, adj, start, end, include_done=False):
            desc = "\n".join(n.text.strip().splitlines()[1:])
            w.writerow(["task", _title(n), desc, 4, 1, "", "", _todoist_date(d, n.rtime), "en", ""])
            ticked = set(n.ticks.get(d.isoformat(), []))
            for i, it in enumerate(n.items):
                if i not in ticked:
                    w.writerow(["task", it, "", 4, 2, "", "", "", "", ""])


# ------------------------------------------------------------------ TickTick CSV
TICK_HEADER = ["Folder Name", "List Name", "Title", "Kind", "Tags", "Content", "Is Check list", "Start Date",
               "Due Date", "Reminder", "Repeat", "Priority", "Status", "Created Time", "Completed Time", "Order",
               "Timezone", "Is All Day", "Is Floating", "Column Name", "Column Order", "View Mode", "taskId",
               "parentId"]


def export_ticktick(path, store, adj, start, end):
    now = datetime.now()
    tz = now.astimezone().tzname() or "UTC"
    off = _local_offset(now)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        f.write(f"Date: {now:%Y-%m-%d}{off}\nVersion: 7.1\nStatus: \n0 Normal\n1 Completed\n2 Archived\n")
        w = csv.writer(f)
        w.writerow(TICK_HEADER)
        order = 1
        for d, n, done in occurrences(store, adj, start, end, include_done=False):
            if n.rtime:
                hh, mm = n.rtime.split(":")
                due = f"{d:%Y-%m-%d}T{hh}:{mm}:00{off}"
                allday, rem = "false", "TRIGGER:PT0S"
            else:
                due = f"{d:%Y-%m-%d}T00:00:00{off}"
                allday, rem = "true", ""
            content = "\n".join(n.text.strip().splitlines()[1:])
            if n.items:
                ticked = set(n.ticks.get(d.isoformat(), []))
                content += ("\n" if content else "") + "\n".join(
                    ("▪" if i in ticked else "▫") + " " + it for i, it in enumerate(n.items))
            w.writerow(["", "Roznegar", _title(n), "TEXT", "", content, "N", due, due, rem, "", 0, 0,
                        f"{now:%Y-%m-%d}T{now:%H:%M:%S}{off}", "", order * 1024, tz, allday, "false", "", "", "list",
                        f"{n.id}-{d:%Y%m%d}", ""])
            order += 1
