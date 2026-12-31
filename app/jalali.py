"""Gregorian <-> Jalali (Solar Hijri) conversion (port of the jalaali algorithm)."""
import math
from datetime import date
from functools import lru_cache

_BREAKS = [-61, 9, 38, 199, 426, 686, 756, 818, 1111, 1181, 1210, 1635, 2060,
           2097, 2192, 2262, 2324, 2394, 2456, 3178]


def _jdn(d: date) -> int:
    return d.toordinal() + 1721425


def _from_jdn(jdn: int) -> date:
    return date.fromordinal(jdn - 1721425)


@lru_cache(maxsize=512)
def _jal_cal(jy: int):
    gy = jy + 621
    leap_j = -14
    jp = _BREAKS[0]
    jump = 0
    for jm in _BREAKS[1:]:
        jump = jm - jp
        if jy < jm:
            break
        leap_j += jump // 33 * 8 + (jump % 33) // 4
        jp = jm
    n = jy - jp
    leap_j += n // 33 * 8 + ((n % 33) + 3) // 4
    if jump % 33 == 4 and jump - n == 4:
        leap_j += 1
    leap_g = gy // 4 - (gy // 100 + 1) * 3 // 4 - 150
    march = 20 + leap_j - leap_g
    if jump - n < 6:
        n = n - jump + (jump + 4) // 33 * 33
    leap = int(math.fmod(((n + 1) % 33) - 1, 4))
    if leap == -1:
        leap = 4
    return leap, gy, march


@lru_cache(maxsize=4096)            # (a month with many repeating notes asks for the same days thousands of times)
def to_jalali(d: date):
    """Return (year, month, day) in the Jalali calendar."""
    jy = d.year - 621
    leap, gy, march = _jal_cal(jy)
    k = _jdn(d) - _jdn(date(gy, 3, march))
    if k >= 0:
        if k <= 185:
            return jy, 1 + k // 31, k % 31 + 1
        k -= 186
    else:
        jy -= 1
        k += 179
        if leap == 1:
            k += 1
    return jy, 7 + k // 30, k % 30 + 1


def from_jalali(jy: int, jm: int, jd: int) -> date:
    _leap, gy, march = _jal_cal(jy)
    jdn = _jdn(date(gy, 3, march)) + (jm - 1) * 31 - jm // 7 * (jm - 7) + jd - 1
    return _from_jdn(jdn)


def month_length(jy: int, jm: int) -> int:
    if jm <= 6:
        return 31
    if jm <= 11:
        return 30
    return (from_jalali(jy + 1, 1, 1) - from_jalali(jy, 12, 1)).days


def add_months(jy: int, jm: int, delta: int):
    idx = jy * 12 + (jm - 1) + delta
    return idx // 12, idx % 12 + 1
