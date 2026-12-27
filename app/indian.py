"""Indian holidays and festivals (Altaf 2026-12-22), offline; OFF by default (Settings > show_indian).

Fixed-date days repeat every year; the moving Hindu, Sikh, Jain, Buddhist, Christian and Indian-dated Islamic days come
from the Government of India (DoP&T) gazetted and restricted holiday lists for 2026 and 2027. Add the next year's list
every year (same data in the Android app: core/IndianFestivals.kt).
"""
from __future__ import annotations

from datetime import date

from .i18n import tr

LAST_YEAR = 2027

_FIXED = """
01-26|روز جمهوری هند|Republic Day (India)
08-15|روز استقلال هند|Independence Day (India)
10-02|زادروز مهاتما گاندی|Gandhi Jayanti
12-25|کریسمس|Christmas
"""

_DATED = """
2026-01-14|مکر سنکرانتی / پونگال|Makar Sankranti / Pongal
2026-01-23|بسنت پنچمی|Basant Panchami
2026-02-15|مها شیوراتری|Maha Shivratri
2026-03-03|هولیکا دهن|Holika Dahan
2026-03-04|هولی|Holi
2026-03-19|اوگادی / گودی پادوا|Ugadi / Gudi Padwa
2026-03-21|عید فطر (هند)|Id-ul-Fitr (India)
2026-03-26|رام نومی|Ram Navami
2026-03-31|مهاویر جینتی|Mahavir Jayanti
2026-04-03|جمعه‌ی نیک|Good Friday
2026-04-14|ویساکی|Vaisakhi
2026-05-01|بودا پورنیما|Buddha Purnima
2026-05-27|عید قربان (هند)|Id-ul-Zuha (India)
2026-06-26|محرم (عاشورا، هند)|Muharram (India)
2026-07-16|رات یاترا|Rath Yatra
2026-08-26|میلاد النبی (هند) / اونام|Id-e-Milad (India) / Onam
2026-08-28|رکشا بندن|Raksha Bandhan
2026-09-04|جنم اشتمی|Janmashtami
2026-09-14|گنش چتورتی|Ganesh Chaturthi
2026-10-18|درگا پوجا (سپتمی)|Durga Puja (Saptami)
2026-10-19|درگا پوجا (مها اشتمی)|Durga Puja (Mahashtami)
2026-10-20|دسهره|Dussehra
2026-10-29|کروا چوت|Karwa Chauth
2026-11-08|دیوالی|Diwali
2026-11-09|گووردهن پوجا|Govardhan Puja
2026-11-11|بهای دوج|Bhai Dooj
2026-11-15|چهت پوجا|Chhath Puja
2026-11-24|زادروز گورو نانک|Guru Nanak Jayanti
2027-01-14|مکر سنکرانتی|Makar Sankranti
2027-01-15|پونگال|Pongal
2027-02-11|بسنت پنچمی|Basant Panchami
2027-03-06|مها شیوراتری|Maha Shivratri
2027-03-10|عید فطر (هند)|Id-ul-Fitr (India)
2027-03-22|هولیکا دهن|Holika Dahan
2027-03-23|هولی|Holi
2027-03-26|جمعه‌ی نیک|Good Friday
2027-04-07|اوگادی / گودی پادوا|Ugadi / Gudi Padwa
2027-04-14|ویساکی|Vaisakhi
2027-04-15|رام نومی|Ram Navami
2027-04-19|مهاویر جینتی|Mahavir Jayanti
2027-05-17|عید قربان (هند)|Id-ul-Zuha (India)
2027-05-20|بودا پورنیما|Buddha Purnima
2027-06-16|محرم (عاشورا، هند)|Muharram (India)
2027-07-05|رات یاترا|Rath Yatra
2027-08-15|میلاد النبی (هند)|Id-e-Milad (India)
2027-08-17|رکشا بندن|Raksha Bandhan
2027-08-25|جنم اشتمی|Janmashtami
2027-09-04|گنش چتورتی|Ganesh Chaturthi
2027-09-12|اونام|Onam
2027-10-06|درگا پوجا (سپتمی)|Durga Puja (Saptami)
2027-10-07|درگا پوجا (مها اشتمی)|Durga Puja (Mahashtami)
2027-10-09|دسهره|Dussehra
2027-10-18|کروا چوت|Karwa Chauth
2027-10-29|دیوالی|Diwali
2027-10-30|گووردهن پوجا|Govardhan Puja
2027-10-31|بهای دوج|Bhai Dooj
2027-11-04|چهت پوجا|Chhath Puja
2027-11-14|زادروز گورو نانک|Guru Nanak Jayanti
"""

_by_key = {}
for _line in (_DATED + _FIXED).splitlines():
    if _line.strip():
        _k, _fa, _en = _line.split("|")
        _by_key.setdefault(_k, []).append((_fa, _en))


def festivals_for(d: date, adjust: int = 0) -> list:
    """Names of the Indian festivals on date d (in the interface language)."""
    a = _by_key.get(d.isoformat(), []) + _by_key.get(f"{d.month:02d}-{d.day:02d}", [])
    return [tr(fa_, en) for fa_, en in a]
