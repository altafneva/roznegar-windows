"""Islamic (Hijri lunar) dates.

Iran's official lunar dates depend on moon sighting.  From Shaban 1447 through the Iranian year 1406
(2026-03-21 .. 2028-03-19) the month starts below were cross-checked against the
published official calendars.  Outside that range an arithmetic calendar is used,
shifted so that it agrees with the table where the table ends.  Use the
"adjust" setting to move all lunar dates by -2..+2 days if needed.
"""
from bisect import bisect_right
from datetime import date, timedelta

# (Gregorian date of the 1st of the lunar month, hijri year, hijri month)
TABLE = [
    # Shaban and Ramadan 1447 (end of Iranian year 1404): without them the arithmetic calendar,
    # which runs a day early here, showed 1 Shawwal twice (20 and 21 March 2026).
    (date(2026, 1, 20), 1447, 8),    # Shaban
    (date(2026, 2, 19), 1447, 9),    # Ramadan
    (date(2026, 3, 21), 1447, 10),   # Shawwal
    (date(2026, 4, 19), 1447, 11),   # Dhu al-Qa'dah
    (date(2026, 5, 18), 1447, 12),   # Dhu al-Hijjah
    (date(2026, 6, 16), 1448, 1),    # Muharram
    (date(2026, 7, 16), 1448, 2),    # Safar
    (date(2026, 8, 14), 1448, 3),    # Rabi I
    (date(2026, 9, 13), 1448, 4),    # Rabi II
    (date(2026, 10, 12), 1448, 5),   # Jumada I
    (date(2026, 11, 11), 1448, 6),   # Jumada II
    (date(2026, 12, 11), 1448, 7),   # Rajab
    (date(2027, 1, 10), 1448, 8),    # Shaban
    (date(2027, 2, 8), 1448, 9),     # Ramadan
    (date(2027, 3, 10), 1448, 10),   # Shawwal
    # Iranian year 1406 (2027-03-21 .. 2028-03-19), from the official calendar of the University of Tehran
    # Calendar Center (published autumn 2026): every month start below matches its holidays and day grid.
    (date(2027, 4, 8), 1448, 11),    # Dhu al-Qa'dah
    (date(2027, 5, 8), 1448, 12),    # Dhu al-Hijjah  (Eid al-Adha = 27 Ordibehesht 1406)
    (date(2027, 6, 6), 1449, 1),     # Muharram       (Ashura = 25 Khordad)
    (date(2027, 7, 6), 1449, 2),     # Safar          (Arbaeen = 3 Mordad)
    (date(2027, 8, 4), 1449, 3),     # Rabi I         (Safar has 29 days: Imam Reza = 12 Mordad)
    (date(2027, 9, 2), 1449, 4),     # Rabi II
    (date(2027, 10, 2), 1449, 5),    # Jumada I
    (date(2027, 10, 31), 1449, 6),   # Jumada II      (Fatima = 11 Aban)
    (date(2027, 11, 30), 1449, 7),   # Rajab          (Imam Ali = 21 Azar, Mabath = 5 Dey)
    (date(2027, 12, 30), 1449, 8),   # Shaban         (Mid-Shaban = 23 Dey)
    (date(2028, 1, 28), 1449, 9),    # Ramadan        (Imam Ali martyrdom = 28 Bahman)
    (date(2028, 2, 27), 1449, 10),   # Shawwal        (Eid al-Fitr = 8 Esfand 1406)
]
_STARTS = [t[0] for t in TABLE]
# Day 29 of the last month is certain; after that the arithmetic calendar takes over.
TABLE_FIRST = TABLE[0][0]
TABLE_LAST = TABLE[-1][0] + timedelta(days=28)


def _tabular(d: date):
    """Arithmetic (civil) Islamic calendar -> (year, month, day)."""
    jd = d.toordinal() + 1721425
    l = jd - 1948440 + 10632
    n = (l - 1) // 10631
    l = l - 10631 * n + 354
    j = ((10985 - l) // 5316) * ((50 * l) // 17719) + (l // 5670) * ((43 * l) // 15238)
    l = (l - ((30 - j) // 15) * ((17719 * j) // 50)
         - (j // 16) * ((15238 * j) // 43) + 29)
    m = (24 * l) // 709
    day = l - (709 * m) // 24
    y = 30 * n + j - 30
    return y, m, day


def _calibration() -> int:
    ref_date, ref_y, ref_m = TABLE[-1]
    for k in (0, 1, -1, 2, -2, 3, -3):
        if _tabular(ref_date + timedelta(days=k)) == (ref_y, ref_m, 1):
            return k
    return 0


_K = _calibration()


def _lookup(d: date):
    if TABLE_FIRST <= d <= TABLE_LAST:
        i = bisect_right(_STARTS, d) - 1
        start, y, m = TABLE[i]
        return y, m, (d - start).days + 1
    return _tabular(d + timedelta(days=_K))


def hijri_for(d: date, adjust: int = 0):
    """Return (year, month, day) of the lunar date for Gregorian date d."""
    return _lookup(d + timedelta(days=adjust))


def hijri_to_date(y: int, m: int, d: int, adjust: int = 0):
    """Inverse of hijri_for: Gregorian date of a lunar date, or None if it does not exist."""
    est = date(622, 7, 19) + timedelta(days=round((y - 1) * 354.3667 + (m - 1) * 29.5306 + (d - 1)))
    for k in sorted(range(-45, 46), key=abs):
        c = est + timedelta(days=k)
        if hijri_for(c, adjust) == (y, m, d):
            return c
    return None
