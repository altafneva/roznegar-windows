"""Official Iranian holidays (fixed solar dates + lunar dates)."""
from datetime import date, timedelta

from .hijri import hijri_for
from .jalali import to_jalali

# (solar month, solar day) -> name
SOLAR = {
    (1, 1): "عید نوروز",
    (1, 2): "عید نوروز",
    (1, 3): "عید نوروز",
    (1, 4): "عید نوروز",
    (1, 12): "روز جمهوری اسلامی ایران",
    (1, 13): "روز طبیعت",
    (3, 14): "رحلت امام خمینی (ره)",
    (3, 15): "قیام ۱۵ خرداد",
    (11, 22): "پیروزی انقلاب اسلامی",
    (12, 29): "روز ملی شدن صنعت نفت ایران",
}

# (lunar month, lunar day) -> name
LUNAR = {
    (1, 9): "تاسوعای حسینی",
    (1, 10): "عاشورای حسینی",
    (2, 20): "اربعین حسینی",
    (2, 28): "رحلت رسول اکرم (ص) و شهادت امام حسن مجتبی (ع)",
    (2, 30): "شهادت امام رضا (ع)",
    (3, 8): "شهادت امام حسن عسکری (ع)",
    (3, 17): "ولادت رسول اکرم (ص) و امام جعفر صادق (ع)",
    (6, 3): "شهادت حضرت فاطمه زهرا (س)",
    (7, 13): "ولادت امام علی (ع) و روز پدر",
    (7, 27): "مبعث رسول اکرم (ص)",
    (8, 15): "ولادت حضرت قائم (عج) و جشن نیمه شعبان",
    (9, 21): "شهادت حضرت علی (ع)",
    (10, 1): "عید سعید فطر",
    (10, 2): "تعطیل به مناسبت عید سعید فطر",
    (10, 25): "شهادت امام جعفر صادق (ع)",
    (12, 10): "عید سعید قربان",
    (12, 18): "عید سعید غدیر خم",
}


EN = {
    "عید نوروز": "Nowruz (Persian New Year)",
    "روز جمهوری اسلامی ایران": "Islamic Republic Day",
    "روز طبیعت": "Nature Day (Sizdah Bedar)",
    "رحلت امام خمینی (ره)": "Demise of Imam Khomeini",
    "قیام ۱۵ خرداد": "15 Khordad Uprising",
    "پیروزی انقلاب اسلامی": "Victory of the Islamic Revolution",
    "روز ملی شدن صنعت نفت ایران": "Oil Nationalization Day",
    "تاسوعای حسینی": "Tasua",
    "عاشورای حسینی": "Ashura",
    "اربعین حسینی": "Arbaeen",
    "رحلت رسول اکرم (ص) و شهادت امام حسن مجتبی (ع)": "Demise of the Prophet and Martyrdom of Imam Hasan",
    "شهادت امام رضا (ع)": "Martyrdom of Imam Reza",
    "شهادت امام حسن عسکری (ع)": "Martyrdom of Imam Hasan al-Askari",
    "ولادت رسول اکرم (ص) و امام جعفر صادق (ع)": "Birth of the Prophet and Imam Jafar al-Sadiq",
    "شهادت حضرت فاطمه زهرا (س)": "Martyrdom of Fatima al-Zahra",
    "ولادت امام علی (ع) و روز پدر": "Birth of Imam Ali (Father's Day)",
    "مبعث رسول اکرم (ص)": "Mabath (the Prophet's mission)",
    "ولادت حضرت قائم (عج) و جشن نیمه شعبان": "Birth of Imam Mahdi (Mid-Shaban)",
    "شهادت حضرت علی (ع)": "Martyrdom of Imam Ali",
    "عید سعید فطر": "Eid al-Fitr",
    "تعطیل به مناسبت عید سعید فطر": "Eid al-Fitr holiday",
    "شهادت امام جعفر صادق (ع)": "Martyrdom of Imam Jafar al-Sadiq",
    "عید سعید قربان": "Eid al-Adha",
    "عید سعید غدیر خم": "Eid al-Ghadir",
}


def holidays_for(d: date, adjust: int = 0):
    """Names of official holidays on Gregorian date d (empty list if none)."""
    names = []
    _jy, jm, jd = to_jalali(d)
    if (jm, jd) in SOLAR:
        names.append(SOLAR[(jm, jd)])
    _hy, hm, hd = hijri_for(d, adjust)
    name = LUNAR.get((hm, hd)) if _hy >= 1 else None
    if name:
        names.append(name)
    elif hd == 29:
        # a lunar month with only 29 days: the "30th" occasion is observed on the 29th
        nxt = hijri_for(d + timedelta(days=1), adjust)
        if nxt[2] == 1 and (hm, 30) in LUNAR:
            names.append(LUNAR[(hm, 30)])
    from . import i18n
    return names if i18n.is_fa() else [EN.get(x, x) for x in names]
