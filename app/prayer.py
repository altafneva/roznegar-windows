"""Prayer times, offline astronomical calculation with selectable methods (Tehran University, Qom Leva, MWL...).

Pure astronomical calculation (no internet). Method: Fajr 17.7 deg, sunrise / sunset 0.833 deg,
Maghrib 4.5 deg below the horizon, Dhuhr at solar noon. Iran uses a fixed UTC+3:30 (no daylight saving since 2022).
Official local calendars can differ by a minute or two.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from math import acos, asin, atan, atan2, cos, degrees, floor, radians, sin, tan

from .i18n import tr

# name_fa, name_en, latitude, longitude, UTC offset (hours; none of these use daylight saving)
CITIES = [
    ("تهران", "Tehran", 35.6892, 51.3890, 3.5), ("مشهد", "Mashhad", 36.2605, 59.6168, 3.5),
    ("اصفهان", "Isfahan", 32.6546, 51.6680, 3.5), ("شیراز", "Shiraz", 29.5918, 52.5837, 3.5),
    ("تبریز", "Tabriz", 38.0800, 46.2919, 3.5), ("قم", "Qom", 34.6416, 50.8746, 3.5),
    ("کرج", "Karaj", 35.8400, 50.9391, 3.5), ("اهواز", "Ahvaz", 31.3183, 48.6706, 3.5),
    ("کرمانشاه", "Kermanshah", 34.3277, 47.0778, 3.5), ("ارومیه", "Urmia", 37.5527, 45.0761, 3.5),
    ("رشت", "Rasht", 37.2808, 49.5832, 3.5), ("زاهدان", "Zahedan", 29.4963, 60.8629, 3.5),
    ("کرمان", "Kerman", 30.2839, 57.0834, 3.5), ("همدان", "Hamedan", 34.7983, 48.5148, 3.5),
    ("یزد", "Yazd", 31.8974, 54.3569, 3.5), ("اردبیل", "Ardabil", 38.2498, 48.2933, 3.5),
    ("بندرعباس", "Bandar Abbas", 27.1865, 56.2808, 3.5), ("اراک", "Arak", 34.0917, 49.6892, 3.5),
    ("زنجان", "Zanjan", 36.6736, 48.4787, 3.5), ("سنندج", "Sanandaj", 35.3219, 46.9862, 3.5),
    ("قزوین", "Qazvin", 36.2797, 50.0049, 3.5), ("خرم‌آباد", "Khorramabad", 33.4878, 48.3558, 3.5),
    ("گرگان", "Gorgan", 36.8427, 54.4353, 3.5), ("ساری", "Sari", 36.5633, 53.0601, 3.5),
    ("بوشهر", "Bushehr", 28.9234, 50.8203, 3.5), ("بیرجند", "Birjand", 32.8649, 59.2262, 3.5),
    ("سمنان", "Semnan", 35.5769, 53.3920, 3.5), ("ایلام", "Ilam", 33.6374, 46.4227, 3.5),
    ("یاسوج", "Yasuj", 30.6682, 51.5880, 3.5), ("شهرکرد", "Shahrekord", 32.3256, 50.8644, 3.5),
    ("بجنورد", "Bojnord", 37.4747, 57.3290, 3.5), ("کیش", "Kish", 26.5579, 54.0194, 3.5),
    # ---- India (UTC+5:30)
    ("دهلی", "Delhi", 28.6139, 77.209, 5.5),
    ("ممبئی", "Mumbai", 19.076, 72.8777, 5.5),
    ("کلکته", "Kolkata", 22.5726, 88.3639, 5.5),
    ("چنای", "Chennai", 13.0827, 80.2707, 5.5),
    ("حیدرآباد", "Hyderabad", 17.385, 78.4867, 5.5),
    ("بنگلور", "Bengaluru", 12.9716, 77.5946, 5.5),
    ("لکهنو", "Lucknow", 26.8467, 80.9462, 5.5),
    ("احمدآباد", "Ahmedabad", 23.0225, 72.5714, 5.5),
    ("پونه", "Pune", 18.5204, 73.8567, 5.5),
    ("جیپور", "Jaipur", 26.9124, 75.7873, 5.5),
    ("سرینگر", "Srinagar", 34.0837, 74.7973, 5.5),
    ("بوپال", "Bhopal", 23.2599, 77.4126, 5.5),
    ("پتنا", "Patna", 25.5941, 85.1376, 5.5),
    ("کانپور", "Kanpur", 26.4499, 80.3319, 5.5),
    ("ناگپور", "Nagpur", 21.1458, 79.0882, 5.5),
    ("سورت", "Surat", 21.1702, 72.8311, 5.5),
    ("کوچی", "Kochi", 9.9312, 76.2673, 5.5),
    ("ترووانانتاپورام", "Thiruvananthapuram", 8.5241, 76.9366, 5.5),
    ("کوزیکود", "Kozhikode", 11.2588, 75.7804, 5.5),
    ("میسور", "Mysuru", 12.2958, 76.6394, 5.5),
    ("علیگره", "Aligarh", 27.8974, 78.088, 5.5),
    ("وارانسی", "Varanasi", 25.3176, 82.9739, 5.5),
    ("پریاگراج", "Prayagraj", 25.4358, 81.8463, 5.5),
    ("آگره", "Agra", 27.1767, 78.0081, 5.5),
    ("ایندور", "Indore", 22.7196, 75.8577, 5.5),
    ("وادودارا", "Vadodara", 22.3072, 73.1812, 5.5),
    ("کویمباتور", "Coimbatore", 11.0168, 76.9558, 5.5),
    ("ویشاکاپاتنام", "Visakhapatnam", 17.6868, 83.2185, 5.5),
    ("بوبانشوار", "Bhubaneswar", 20.2961, 85.8245, 5.5),
    ("گواهاتی", "Guwahati", 26.1445, 91.7362, 5.5),
    ("رانچی", "Ranchi", 23.3441, 85.3096, 5.5),
    ("چندیگر", "Chandigarh", 30.7333, 76.7794, 5.5),
    ("امریتسار", "Amritsar", 31.634, 74.8723, 5.5),
    ("دهرادون", "Dehradun", 30.3165, 78.0322, 5.5),
    ("رایپور", "Raipur", 21.2514, 81.6296, 5.5),
    ("میرات", "Meerut", 28.9845, 77.7064, 5.5),
    ("منگلور", "Mangaluru", 12.9141, 74.856, 5.5),
    ("مالاپورام", "Malappuram", 11.051, 76.0711, 5.5),
    ("لیه", "Leh", 34.1526, 77.5771, 5.5),
    ("جامو", "Jammu", 32.7266, 74.857, 5.5),
    ("جودپور", "Jodhpur", 26.2389, 73.0243, 5.5),
    ("لودیانه", "Ludhiana", 30.901, 75.8573, 5.5),
    ("کارگیل", "Kargil", 34.5539, 76.1349, 5.5),
    ("هوبلی", "Hubballi", 15.3647, 75.124, 5.5),
    ("مدوره", "Madurai", 9.9252, 78.1198, 5.5),
    ("اورنگ‌آباد", "Aurangabad", 19.8762, 75.3433, 5.5),
    ("بریلی", "Bareilly", 28.367, 79.4304, 5.5),
    ("مرادآباد", "Moradabad", 28.8386, 78.7733, 5.5),
    ("سهارنپور", "Saharanpur", 29.968, 77.551, 5.5),
    ("رامپور", "Rampur", 28.8152, 79.025, 5.5),
    ("مالرکوتلا", "Malerkotla", 30.5309, 75.88, 5.5),
    # ---- other places without daylight saving
    ("مکه", "Mecca", 21.3891, 39.8579, 3),
    ("مدینه", "Medina", 24.5247, 39.5692, 3),
    ("کربلا", "Karbala", 32.616, 44.0249, 3),
    ("نجف", "Najaf", 32.0, 44.335, 3),
    ("بغداد", "Baghdad", 33.3152, 44.3661, 3),
    ("ریاض", "Riyadh", 24.7136, 46.6753, 3),
    ("دوحه", "Doha", 25.2854, 51.531, 3),
    ("کویت", "Kuwait City", 29.3759, 47.9774, 3),
    ("استانبول", "Istanbul", 41.0082, 28.9784, 3),
    ("دبی", "Dubai", 25.2048, 55.2708, 4),
    ("مسقط", "Muscat", 23.588, 58.3829, 4),
    ("باکو", "Baku", 40.4093, 49.8671, 4),
    ("کابل", "Kabul", 34.5553, 69.2075, 4.5),
    ("کراچی", "Karachi", 24.8607, 67.0011, 5),
    ("لاهور", "Lahore", 31.5204, 74.3587, 5),
    ("اسلام‌آباد", "Islamabad", 33.6844, 73.0479, 5),
    ("داکا", "Dhaka", 23.8103, 90.4125, 6),
]
IRAN_UTC_OFFSET = 3.5

# key: (name_fa, name_en, Fajr angle, Maghrib angle or None = at sunset, Isha angle or ('min', minutes after sunset))
METHODS = {
    "tehran": ("مؤسسه ژئوفیزیک دانشگاه تهران", "University of Tehran (Institute of Geophysics)", 17.7, 4.5, 14.0),
    "qom": ("مؤسسه تحقیقات و فرهنگ لوا، قم", "Leva Research Institute, Qom", 16.0, 4.0, 14.0),
    "mwl": ("رابطه جهان اسلام (MWL)", "Muslim World League", 18.0, None, 17.0),
    "karachi": ("دانشگاه علوم اسلامی کراچی", "Univ. of Islamic Sciences, Karachi", 18.0, None, 18.0),
    "isna": ("ISNA (آمریکای شمالی)", "ISNA (North America)", 15.0, None, 15.0),
    "makkah": ("ام‌القری (مکه)", "Umm al-Qura (Makkah)", 18.5, None, ("min", 90)),
    "egypt": ("هیئت سنجش مصر", "Egyptian General Authority", 19.5, None, 17.5),
}
DEFAULT_METHOD = "qom"            # 1.5 (Altaf): Leva Research Institute, Qom

KEYS = ("fajr", "sunrise", "dhuhr", "asr", "sunset", "maghrib", "isha", "midnight")      # order of the strip
# 1.5 (Altaf 2026-12-22): Subh, Tulu, Zohr, Ghurub, Maghrib, Nime-shab shown by default; the others off
DEFAULT_SHOWN = ("fajr", "sunrise", "dhuhr", "sunset", "maghrib", "midnight")
NAMES = {
    "fajr": ("اذان صبح", "Fajr"), "sunrise": ("طلوع", "Sunrise"), "dhuhr": ("اذان ظهر", "Dhuhr"),
    "asr": ("عصر", "Asr"), "sunset": ("غروب", "Sunset"), "maghrib": ("اذان مغرب", "Maghrib"),
    "isha": ("عشاء", "Isha"), "midnight": ("نیمه‌شب شرعی", "Midnight"),
}


def name(key: str) -> str:
    fa_, en = NAMES[key]
    return tr(fa_, en)


def method_name(key: str) -> str:
    m = METHODS.get(key) or METHODS[DEFAULT_METHOD]
    return tr(m[0], m[1])


def city_name(i: int) -> str:
    c = CITIES[max(0, min(i, len(CITIES) - 1))]
    return tr(c[0], c[1])


def location(i: int, custom=None):
    """(name, lat, lng, utc offset) of city index i; i < 0 = custom (name, lat, lng, tz) tuple."""
    if i < 0 and custom:
        return custom
    c = CITIES[max(0, min(i, len(CITIES) - 1))]
    return tr(c[0], c[1]), c[2], c[3], c[4]


def _julian(y, m, d):
    if m <= 2:
        y -= 1
        m += 12
    a = floor(y / 100)
    b = 2 - a + floor(a / 4)
    return floor(365.25 * (y + 4716)) + floor(30.6001 * (m + 1)) + d + b - 1524.5


def _fix(x, n):
    x = x - n * floor(x / n)
    return x


def _sun(jd):
    d = jd - 2451545.0
    g = radians(_fix(357.529 + 0.98560028 * d, 360))
    q = _fix(280.459 + 0.98564736 * d, 360)
    L = radians(_fix(q + 1.915 * sin(g) + 0.020 * sin(2 * g), 360))
    e = radians(23.439 - 0.00000036 * d)
    ra = _fix(degrees(atan2(cos(e) * sin(L), cos(L))) / 15.0, 24)
    eqt = q / 15.0 - ra
    decl = asin(sin(e) * sin(L))
    return decl, eqt


def _noon(jd, t):
    _, eqt = _sun(jd + t)
    return _fix(12 - eqt, 24)


def _angle_time(jd, lat, angle, t, ccw=False):
    decl, _ = _sun(jd + t)
    noon = _noon(jd, t)
    x = (-sin(radians(angle)) - sin(decl) * sin(radians(lat))) / (cos(decl) * cos(radians(lat)))
    if abs(x) > 1:
        return None                       # sun never reaches that angle (polar regions; not relevant in Iran)
    dt = degrees(acos(x)) / 15.0
    return noon - dt if ccw else noon + dt


def _asr_time(jd, lat, t, factor):
    decl, _ = _sun(jd + t)
    alt = degrees(atan(1.0 / (factor + tan(radians(abs(lat - degrees(decl)))))))
    return _angle_time(jd, lat, -alt, t)


def times_for(d: date, lat: float, lng: float, tz: float = IRAN_UTC_OFFSET, method: str = DEFAULT_METHOD,
              hanafi: bool = False) -> dict:
    """The day's times plus "midnight" (Islamic midnight, as on the phone: half way from sunset to the next Fajr for
    the Tehran and Qom methods, else to the next sunrise)."""
    t = _base_times(d, lat, lng, tz, method, hanafi)
    if not t:
        return t
    nxt = _base_times(d + timedelta(days=1), lat, lng, tz, method, hanafi)
    end = nxt.get("fajr" if method in ("tehran", "qom") else "sunrise")
    if end is not None:
        half = int((end - t["sunset"]).total_seconds() // 2)
        t["midnight"] = t["sunset"] + timedelta(seconds=(half // 60) * 60)
    return t


def _base_times(d: date, lat: float, lng: float, tz: float = IRAN_UTC_OFFSET, method: str = DEFAULT_METHOD,
              hanafi: bool = False) -> dict:
    """{'fajr','sunrise','dhuhr','asr','sunset','maghrib','isha': datetime} for local date d.
    Asr: shadow = object length (Shafii / Jafari) or twice that (Hanafi)."""
    m = METHODS.get(method) or METHODS[DEFAULT_METHOD]
    fajr_ang, mag_ang, isha_def = m[2], m[3], m[4]
    jd = _julian(d.year, d.month, d.day) - lng / (15 * 24.0)
    t = {"fajr": 5 / 24, "sunrise": 6 / 24, "dhuhr": 12 / 24, "asr": 15.5 / 24, "sunset": 18 / 24,
         "maghrib": 18 / 24, "isha": 19.5 / 24}
    for _ in range(2):                    # refine the sun position at the found times
        n = {
            "fajr": _angle_time(jd, lat, fajr_ang, t["fajr"], True),
            "sunrise": _angle_time(jd, lat, 0.833, t["sunrise"], True),
            "dhuhr": _noon(jd, t["dhuhr"]),
            "asr": _asr_time(jd, lat, t["asr"], 2 if hanafi else 1),
            "sunset": _angle_time(jd, lat, 0.833, t["sunset"]),
            "maghrib": _angle_time(jd, lat, mag_ang if mag_ang is not None else 0.833, t["maghrib"]),
        }
        if isinstance(isha_def, tuple):
            n["isha"] = None if n["sunset"] is None else n["sunset"] + isha_def[1] / 60.0
        else:
            n["isha"] = _angle_time(jd, lat, isha_def, t["isha"])
        if any(v is None for v in n.values()):
            return {}
        t = {k: v / 24.0 for k, v in n.items()}
    out = {}
    adj = tz - lng / 15.0
    for k, v in t.items():
        hours = v * 24 + adj
        out[k] = datetime.combine(d, time()) + timedelta(seconds=round(hours * 3600 / 60) * 60)
    return out


def next_key(times: dict, now: datetime, keys=KEYS):
    for k in keys:
        if k in times and times[k] > now:
            return k
    return None
