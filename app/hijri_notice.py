"""Offline reminders about the built-in official Islamic (Hijri) table.

1. Table running out: about 30 days before the last month of the official table, and again once it has ended,
   the app says Islamic dates may be off by a day (adjust by hand, or ask for an update).
   Buttons: Adjust now / Remind me in a week / Not this year.
2. Every autumn, from 1 Aban: next year's official calendar is usually published by now, ask for an update.
   Buttons: Remind me in a week / Done for this year. Skipped when the table already covers next year.

Everything here is plain logic on dates and a small state dict kept in the settings, so it is easy to test.
The app never goes online.
"""
from __future__ import annotations

from datetime import date, timedelta

from . import hijri, jalali

WARN_DAYS = 30


def table_end() -> date:
    """Last day covered by the official table."""
    return hijri.TABLE_LAST


def runout_phase(today: date):
    """None, 'soon' (last 30 days of the table) or 'ended'."""
    end = table_end()
    if today > end:
        return "ended"
    if today >= end - timedelta(days=WARN_DAYS):
        return "soon"
    return None


def _d(s):
    try:
        return date.fromisoformat(s) if s else None
    except (TypeError, ValueError):
        return None


def due_runout(st: dict, today: date):
    """The phase to show now ('soon' / 'ended'), or None."""
    phase = runout_phase(today)
    if phase is None:
        return None
    key = f"{table_end().isoformat()}:{phase}"
    if st.get("runout_seen") == key:
        return None
    snooze = _d(st.get("runout_snooze"))
    if snooze and today < snooze:
        return None
    if st.get("runout_skip_year") == jalali.to_jalali(today)[0]:
        return None
    return phase


def runout_answer(st: dict, today: date, answer: str):
    """answer: 'adjust' | 'week' | 'year' | 'close'."""
    phase = runout_phase(today)
    if answer == "week":
        st["runout_snooze"] = (today + timedelta(days=7)).isoformat()
    elif answer == "year":
        st["runout_skip_year"] = jalali.to_jalali(today)[0]
    elif phase:
        st["runout_seen"] = f"{table_end().isoformat()}:{phase}"


def _solar_year_end(jy: int) -> date:
    return jalali.from_jalali(jy + 1, 1, 1) - timedelta(days=1)


def due_autumn(st: dict, today: date) -> bool:
    """Show the yearly 'new official calendar is out' reminder now?"""
    jy, jm, _jd = jalali.to_jalali(today)
    if jm < 8:                                   # from 1 Aban to the end of the solar year
        return False
    if table_end() >= _solar_year_end(jy + 1):   # the table already covers next year
        return False
    if st.get("autumn_done_year") == jy:
        return False
    snooze = _d(st.get("autumn_snooze"))
    return not (snooze and today < snooze)


def autumn_answer(st: dict, today: date, answer: str):
    """answer: 'week' | 'done' | 'close' (closing the window counts as done for this year)."""
    if answer == "week":
        st["autumn_snooze"] = (today + timedelta(days=7)).isoformat()
    else:
        st["autumn_done_year"] = jalali.to_jalali(today)[0]
