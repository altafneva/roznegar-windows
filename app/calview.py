"""Helpers for showing the month grid in any of the three calendars (solar / gregorian / hijri)."""
from __future__ import annotations

import calendar
from datetime import date, timedelta

from . import jalali
from .hijri import hijri_for, hijri_to_date
from .i18n import tr
from .util import GREG_MONTHS, hijri_month, solar_month, fa

CALS = ("solar", "gregorian", "hijri")
def cal_name(cal: str) -> str:
    return {"solar": tr("شمسی", "Solar"), "gregorian": tr("میلادی", "Gregorian"), "hijri": tr("قمری", "Islamic")}[cal]



def others(cal: str):
    """The two small calendars shown next to the main one: (left, right)."""
    return {"solar": ("gregorian", "hijri"),
            "gregorian": ("solar", "hijri"),
            "hijri": ("solar", "gregorian")}.get(cal, ("gregorian", "hijri"))


# The span the app shows: from 1 Muharram 1 AH (16 July 622 in the Julian calendar of the time,
# 19 July 622 in today's Gregorian) up to the end of 3600 AD.  Before 1 AH there is no Islamic date.
MIN_DATE = date(622, 7, 19)
MAX_DATE = date(3600, 12, 31)


def has_date(cal: str, d: date) -> bool:
    """False for an Islamic date before 1 AH (nothing to show there)."""
    return cal != "hijri" or d >= MIN_DATE


def month_limits(cal: str):
    """(first, last) viewable (year, month) of calendar cal."""
    return ymd(cal, MIN_DATE)[:2], ymd(cal, MAX_DATE)[:2]


def clamp_month(cal: str, y: int, m: int):
    lo, hi = month_limits(cal)
    return min(max((y, m), lo), hi)


def ymd(cal: str, d: date, adj: int = 0):
    if cal == "solar":
        return jalali.to_jalali(d)
    if cal == "hijri":
        return hijri_for(d, adj)
    return d.year, d.month, d.day


def num(cal: str, n) -> str:
    """Digits as written in that calendar: English for Gregorian, Persian otherwise."""
    return str(n) if cal == "gregorian" else fa(n)


def month_name(cal: str, m: int) -> str:
    if cal == "solar":
        return solar_month(m)
    if cal == "hijri":
        return hijri_month(m)
    return GREG_MONTHS[m - 1]


def add_months(cal: str, y: int, m: int, delta: int):
    idx = y * 12 + (m - 1) + delta
    return idx // 12, idx % 12 + 1


def first_of_month(cal: str, y: int, m: int, adj: int = 0) -> date:
    y, m = clamp_month(cal, y, m)
    if cal == "solar":
        return jalali.from_jalali(y, m, 1)
    if cal == "hijri":
        return hijri_to_date(y, m, 1, adj) or date.today()
    return date(y, m, 1)


def month_days(cal: str, y: int, m: int, adj: int = 0):
    y, m = clamp_month(cal, y, m)
    first = first_of_month(cal, y, m, adj)
    if cal == "solar":
        n = jalali.month_length(y, m)
    elif cal == "gregorian":
        n = calendar.monthrange(y, m)[1]
    else:
        n = 30 if hijri_for(first + timedelta(days=29), adj)[:2] == (y, m) else 29
    return [first + timedelta(days=i) for i in range(n)]


def title(cal: str, y: int, m: int) -> str:
    return f"{month_name(cal, m)} {num(cal, y)}"


def range_label(cal: str, days, adj: int = 0) -> str:
    """Name of the month(s) of `cal` that the shown days fall in, e.g. 'January – February 2027'."""
    days = [d for d in days if has_date(cal, d)] or [MIN_DATE]
    a, b = ymd(cal, days[0], adj), ymd(cal, days[-1], adj)
    if (a[0], a[1]) == (b[0], b[1]):
        return f"{month_name(cal, a[1])} {num(cal, a[0])}"
    if a[0] == b[0]:
        return f"{month_name(cal, a[1])} – {month_name(cal, b[1])} {num(cal, a[0])}"
    return f"{month_name(cal, a[1])} {num(cal, a[0])} – {month_name(cal, b[1])} {num(cal, b[0])}"
