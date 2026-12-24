"""Repeat rules for notes.

A rule is a plain dict (stored in JSON):

    kind     none | days | weeks | months | years | nth_weekday
    n        every N units (>= 1)
    cal      solar | gregorian | hijri       (months / years / nth_weekday)
    weekdays [0..6]  Saturday = 0 ... Friday = 6   (weeks; default = weekday of the start day)
    nth      1..4 or -1 (last)               (nth_weekday)
    wd       weekday index                   (nth_weekday)
    ay,am,ad anchor year/month/day in `cal`  (filled in by make_rule)
    end      never | date | count
    end_date ISO date, end_count int
    origin   optional year (in `cal`) used to show "turns N" for yearly notes

If a month is too short for the anchor day (31st, Esfand 30, ...), the last day of that month is used.
"""
from __future__ import annotations

import calendar
import json
from datetime import date, timedelta

from . import jalali
from .hijri import hijri_for
from .i18n import tr
from .util import fa, sat_index, weekday_full

KINDS = ("none", "days", "weeks", "months", "years", "nth_weekday")
CALS = ("solar", "gregorian", "hijri")
def cal_label(c: str) -> str:
    return {"solar": tr("شمسی", "Solar"), "gregorian": tr("میلادی", "Gregorian"), "hijri": tr("قمری", "Islamic")}.get(c, "")


def nth_label(n: int) -> str:
    return {1: tr("اول", "first"), 2: tr("دوم", "second"), 3: tr("سوم", "third"),
            4: tr("چهارم", "fourth"), -1: tr("آخر", "last")}.get(n, "")

_SCAN_LIMIT = 366 * 80


def cal_ymd(cal: str, d: date, adj: int = 0):
    if cal == "solar":
        return jalali.to_jalali(d)
    if cal == "hijri":
        return hijri_for(d, adj)
    return d.year, d.month, d.day


def _mlen(cal: str, y: int, m: int, d: date, day: int, adj: int) -> int:
    """Length of the month (in `cal`) that contains date d, which is day `day` of that month."""
    if cal == "solar":
        return jalali.month_length(y, m)
    if cal == "gregorian":
        return calendar.monthrange(y, m)[1]
    # lunar months have 29 or 30 days
    d30 = d + timedelta(days=30 - day)
    return 30 if hijri_for(d30, adj) == (y, m, 30) else 29


def make_rule(kind: str, start: date, adj: int = 0, **kw) -> dict:
    rule = {"kind": kind, "n": 1, "cal": "gregorian", "end": "never"}
    rule.update(kw)
    if kind in ("months", "years", "nth_weekday"):
        if rule["cal"] == "hijri" and kind == "nth_weekday":
            rule["cal"] = "gregorian"
        # "months" may bring its own day: the 30th stays the 30th when the first month has only 29 days
        own = int(rule.get("ad") or 0) if kind == "months" else 0
        rule["ay"], rule["am"], rule["ad"] = cal_ymd(rule["cal"], start, adj)
        if own > 0:
            rule["ad"] = own
    if kind == "weeks" and not rule.get("weekdays"):
        rule["weekdays"] = [sat_index(start)]
    if kind == "nth_weekday":
        rule.setdefault("wd", sat_index(start))
        rule.setdefault("nth", min(4, (start.day - 1) // 7 + 1))
    return rule


def max_day(cal: str) -> int:
    """The most days a month of `cal` can have."""
    return 30 if cal == "hijri" else 31


def first_on_day(cal: str, day: int, start: date, adj: int = 0) -> date:
    """First date on or after `start` that is day `day` of a month of `cal` (its last day, when the month is shorter)."""
    d = start
    for _ in range(63):
        y, m, dd = cal_ymd(cal, d, adj)
        if dd == min(day, _mlen(cal, y, m, d, dd, adj)):
            return d
        d += timedelta(days=1)
    return start


def rule_from_legacy(repeat: str, start: date, hm=None, hd=None, adj: int = 0) -> dict:
    """Notes saved by the first version only knew 'none' / 'gregorian' / 'hijri' (yearly)."""
    if repeat == "gregorian":
        return make_rule("years", start, adj, cal="gregorian")
    if repeat == "hijri":
        r = make_rule("years", start, adj, cal="hijri")
        if hm and hd:
            r["am"], r["ad"] = hm, hd
        return r
    return {"kind": "none", "n": 1, "end": "never"}


def _raw(rule: dict, start: date, d: date, adj: int) -> bool:
    kind = rule.get("kind", "none")
    if d < start:
        return False
    if kind == "none":
        return d == start
    n = max(1, int(rule.get("n", 1) or 1))
    if kind == "days":
        return (d - start).days % n == 0
    if kind == "weeks":
        wds = rule.get("weekdays") or [sat_index(start)]
        if sat_index(d) not in wds:
            return False
        w0 = start - timedelta(days=sat_index(start))
        w1 = d - timedelta(days=sat_index(d))
        return ((w1 - w0).days // 7) % n == 0
    cal = rule.get("cal", "gregorian")
    y, m, day = cal_ymd(cal, d, adj)
    ay, am, ad = rule["ay"], rule["am"], rule["ad"]
    diff = (y * 12 + m) - (ay * 12 + am)
    if diff < 0:
        return False
    if kind == "months":
        if diff % n:
            return False
    elif kind == "years":
        if diff % (12 * n):
            return False
    elif kind == "nth_weekday":
        if cal == "hijri" or diff % n or sat_index(d) != rule.get("wd", 0):
            return False
        nth = rule.get("nth", 1)
        if nth == -1:
            return day + 7 > _mlen(cal, y, m, d, day, adj)
        return (day - 1) // 7 + 1 == nth
    else:
        return False
    return day == min(ad, _mlen(cal, y, m, d, day, adj))


_last_cache: dict = {}


def _last_occurrence(rule: dict, start: date, adj: int):
    """Date of the end_count-th occurrence (for 'after N times'), or None if not found."""
    key = (json.dumps(rule, sort_keys=True), start.isoformat(), adj)
    if key in _last_cache:
        return _last_cache[key]
    want = max(1, int(rule.get("end_count", 1) or 1))
    seen, d, last = 0, start, None
    for _ in range(_SCAN_LIMIT):
        if _raw(rule, start, d, adj):
            seen += 1
            if seen == want:
                last = d
                break
        d += timedelta(days=1)
    if len(_last_cache) > 500:
        _last_cache.clear()
    _last_cache[key] = last
    return last


def matches(rule: dict, start: date, d: date, adj: int = 0) -> bool:
    if not _raw(rule, start, d, adj):
        return False
    end = rule.get("end", "never")
    if end == "date" and rule.get("end_date"):
        try:
            return d <= date.fromisoformat(rule["end_date"])
        except ValueError:
            return True
    if end == "count":
        last = _last_occurrence(rule, start, adj)
        return last is None or d <= last
    return True


def is_repeating(rule: dict) -> bool:
    return rule.get("kind", "none") != "none"


def age_on(rule: dict, d: date, adj: int = 0):
    """'Turns N' for yearly notes that have an origin year, else None."""
    if rule.get("kind") != "years" or not rule.get("origin"):
        return None
    y = cal_ymd(rule.get("cal", "gregorian"), d, adj)[0]
    age = y - int(rule["origin"])
    return age if age > 0 else None


def _ordinal(n: int) -> str:
    return f"{n}" + ("th" if 11 <= n <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))


def describe(rule: dict, start: date | None = None) -> str:
    kind = rule.get("kind", "none")
    if kind == "none":
        return tr("بدون تکرار", "Does not repeat")
    n = max(1, int(rule.get("n", 1) or 1))
    cal = cal_label(rule.get("cal", "gregorian"))

    def every(fa_unit, en_unit):
        if n == 1:
            return tr(f"هر {fa_unit}", f"Every {en_unit}")
        return tr(f"هر {fa(n)} {fa_unit}", f"Every {n} {en_unit}s")

    if kind == "days":
        s = every("روز", "day")
    elif kind == "weeks":
        wds = rule.get("weekdays") or ([sat_index(start)] if start else [])
        s = every("هفته", "week") + (" (" + tr("، ", ", ").join(weekday_full(i) for i in sorted(wds)) + ")" if wds else "")
    elif kind == "months":
        ad = int(rule.get("ad") or 0)
        if ad < 1:
            s = every("ماه", "month") + f" ({cal})"
        elif n == 1:
            s = tr(f"روز {fa(ad)} هر ماه ({cal})", f"The {_ordinal(ad)} of every month ({cal})")
        else:
            s = tr(f"روز {fa(ad)}، هر {fa(n)} ماه ({cal})", f"The {_ordinal(ad)}, every {n} months ({cal})")
    elif kind == "years":
        s = every("سال", "year") + f" ({cal})"
    elif kind == "nth_weekday":
        per = tr("هر ماه", "every month") if n == 1 else tr(f"هر {fa(n)} ماه", f"every {n} months")
        s = tr(f"{weekday_full(rule.get('wd', 0))} {nth_label(rule.get('nth', 1))} {per} ({cal})",
               f"The {nth_label(rule.get('nth', 1))} {weekday_full(rule.get('wd', 0))}, {per} ({cal})")
    else:
        s = "?"
    end = rule.get("end", "never")
    if end == "count":
        s += tr(f" — {fa(rule.get('end_count', 1))} بار", f" — {rule.get('end_count', 1)} times")
    elif end == "date" and rule.get("end_date"):
        try:
            jy, jm, jd = jalali.to_jalali(date.fromisoformat(rule["end_date"]))
            s += tr(f" — تا {fa(jd)}/{fa(jm)}/{fa(jy)}", f" — until {rule['end_date']}")
        except ValueError:
            pass
    return s
