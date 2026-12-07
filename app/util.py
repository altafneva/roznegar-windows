import os
import sys
from datetime import date
from pathlib import Path

_FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def fa(x) -> str:
    """Persian digits when the interface is Persian, plain digits in English."""
    from . import i18n
    return str(x).translate(_FA) if i18n.is_fa() else str(x)


SOLAR_MONTHS = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
                "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
HIJRI_MONTHS = ["محرم", "صفر", "ربیع‌الاول", "ربیع‌الثانی", "جمادی‌الاول", "جمادی‌الثانی",
                "رجب", "شعبان", "رمضان", "شوال", "ذی‌القعده", "ذی‌الحجه"]
GREG_MONTHS = ["January", "February", "March", "April", "May", "June", "July",
               "August", "September", "October", "November", "December"]
# index 0 = Saturday
WEEKDAYS_FULL = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]
WEEKDAYS_SHORT = ["ش", "ی", "د", "س", "چ", "پ", "ج"]
WEEKDAYS_EN = ["Saturday", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]


SOLAR_MONTHS_EN = ["Farvardin", "Ordibehesht", "Khordad", "Tir", "Mordad", "Shahrivar",
                   "Mehr", "Aban", "Azar", "Dey", "Bahman", "Esfand"]
HIJRI_MONTHS_EN = ["Muharram", "Safar", "Rabi I", "Rabi II", "Jumada I", "Jumada II",
                   "Rajab", "Shaban", "Ramadan", "Shawwal", "Dhu al-Qadah", "Dhu al-Hijjah"]
WEEKDAYS_SHORT_EN = ["Sa", "Su", "Mo", "Tu", "We", "Th", "Fr"]


def solar_month(m: int) -> str:
    from . import i18n
    return (SOLAR_MONTHS if i18n.is_fa() else SOLAR_MONTHS_EN)[m - 1]


def hijri_month(m: int) -> str:
    from . import i18n
    return (HIJRI_MONTHS if i18n.is_fa() else HIJRI_MONTHS_EN)[m - 1]


def weekday_full(i: int) -> str:
    """i: 0 = Saturday ... 6 = Friday"""
    from . import i18n
    return (WEEKDAYS_FULL if i18n.is_fa() else WEEKDAYS_EN)[i]


def weekday_short(i: int) -> str:
    from . import i18n
    return (WEEKDAYS_SHORT if i18n.is_fa() else WEEKDAYS_SHORT_EN)[i]


def week_col(cal: str, d: date) -> int:
    """Column of d in the week: Gregorian weeks start on Monday, the others on Saturday."""
    return d.weekday() if cal == "gregorian" else (d.weekday() + 2) % 7


def week_head(cal: str, c: int, full: bool = False) -> str:
    """Weekday heading of column c (Gregorian: English initials / names, Monday first)."""
    if cal == "gregorian":
        if full:
            return ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"][c]
        return "MTWTFSS"[c]
    return weekday_full(c) if full else weekday_short(c)


def sat_index(d: date) -> int:
    """0 = Saturday ... 6 = Friday."""
    return (d.weekday() + 2) % 7


def resource_path(rel: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / rel


def data_dir() -> Path:
    env = os.environ.get("ROZNEGAR_DATA") or os.environ.get("IRACAL_DATA")
    if env:
        p = Path(env)
    elif os.name == "nt":
        p = Path(os.environ.get("APPDATA", str(Path.home()))) / "Roznegar"
    else:
        p = Path.home() / ".roznegar"
    if not p.exists():
        old = p.with_name("IranCalendarWidget") if os.name == "nt" else p.with_name(".iran_calendar_widget")
        if not env and old.exists():        # keep notes and settings made before the app was renamed
            import shutil
            shutil.copytree(old, p, ignore=shutil.ignore_patterns("app.lock"))
    p.mkdir(parents=True, exist_ok=True)
    return p
