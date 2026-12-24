from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    key: str
    label: str
    label_en: str
    glass: bool
    dark: bool
    base: tuple          # RGB used as glass tint / solid background
    text: tuple          # RGBA
    sub: tuple           # RGBA
    holiday: tuple       # RGBA
    line: tuple          # RGBA separators
    card: tuple          # RGBA today-card fill
    border: tuple        # RGBA panel border
    ornate: bool = False                   # the gold 1.4 design (medallion, lattice, gold frames)
    gold: tuple = (214, 186, 120, 255)     # ornaments (ornate themes)
    teal: tuple = (43, 168, 156, 255)      # second colour: next prayer, Islamic small dates (ornate themes)
    accent: tuple = (214, 186, 120)        # the theme's own accent colour (used while Settings has no own accent)


# 1.5 (Altaf 2026-12-22): exactly three themes, each with a light and a dark version (same colours as the phone):
# Yaqut (rose / navy), Firouzeh (teal / gold, the 1.4 gold design, the DEFAULT) and Minimal. Every other key from an
# older settings file becomes the default (migrate()). Light or dark: automatic by the city's sunrise / sunset, or fixed.
# 1.6 (Altaf 2026-12-23): five themes. The two wallpaper-colour themes of 1.2 are back, wall_glass (the blurred wallpaper
# shines through) and wall_solid (one plain colour), now also with a light and a dark version that follow the sun.
def _t(key, fa_, en, dark, base, text, sub, hol, card, border, ornate, gold, teal, accent):
    a = 255
    return Theme(key, fa_, en, False, dark, base, text + (a,), sub + (a,), hol + (a,),
                 (gold if ornate else text) + (60 if ornate else 40,), card + (235,), border + (200 if ornate else 46,), ornate, gold + (a,),
                 teal + (a,), accent)


VARIANTS = {
    ("yaqut", False): _t("yaqut", "یاقوت", "Yaqut", False, (251, 244, 239), (31, 42, 68),
                         (138, 110, 102), (200, 72, 60), (255, 251, 248), (217, 165, 146), True, (184, 115, 95),
                         (184, 115, 95), (184, 115, 95)),
    ("yaqut", True): _t("yaqut", "یاقوت", "Yaqut", True, (14, 26, 46), (244, 234, 228),
                        (169, 179, 198), (240, 123, 108), (25, 42, 72), (208, 154, 134), True, (226, 164, 142),
                        (79, 169, 160), (226, 164, 142)),
    ("firouzeh", False): _t("firouzeh", "فیروزه (پیش‌فرض)", "Firouzeh (default)", False, (251, 247, 239), (28, 53, 80), (125, 110, 88),
                            (208, 72, 72), (255, 253, 248), (198, 164, 90), True, (174, 138, 62), (42, 140, 140),
                            (174, 138, 62)),
    ("firouzeh", True): _t("firouzeh", "فیروزه (پیش‌فرض)", "Firouzeh (default)", True, (11, 34, 50), (243, 235, 216), (163, 181, 191),
                           (240, 123, 108), (20, 56, 76), (210, 174, 92), True, (216, 181, 98), (47, 165, 155),
                           (216, 181, 98)),
    ("minimal", False): _t("minimal", "مینیمال", "Minimal", False, (246, 244, 239), (30, 36, 48), (122, 127, 136),
                           (200, 88, 60), (255, 255, 255), (30, 36, 48), False, (192, 122, 78), (62, 143, 134),
                           (192, 122, 78)),
    ("minimal", True): _t("minimal", "مینیمال", "Minimal", True, (21, 27, 35), (236, 237, 239), (149, 156, 166),
                          (240, 123, 108), (31, 38, 48), (236, 237, 239), False, (216, 154, 106), (79, 179, 168),
                          (216, 154, 106)),
}
def _wall(key, fa_, en, glass, dark):
    """Placeholder colours of a wallpaper theme (used until the wallpaper has been read)."""
    if dark:
        return Theme(key, fa_, en, glass, True, (30, 44, 70), (255, 255, 255, 255), (255, 255, 255, 180),
                     (255, 128, 128, 255), (255, 255, 255, 42), (255, 255, 255, 40), (255, 255, 255, 90))
    return Theme(key, fa_, en, glass, False, (228, 233, 241), (24, 34, 54, 255), (24, 34, 54, 185),
                 (184, 48, 38, 255), (24, 34, 54, 42), (255, 255, 255, 110), (70, 90, 130, 110))


for _k, _fa, _en, _g in (("wall_glass", "رنگ کاغذدیواری، شیشه‌ای", "Wallpaper colour, glass", True),
                         ("wall_solid", "رنگ کاغذدیواری، ساده", "Wallpaper colour, simple", False)):
    for _d in (False, True):
        VARIANTS[(_k, _d)] = _wall(_k, _fa, _en, _g, _d)

THEMES = {k: VARIANTS[(k, False)] for k in ("firouzeh", "yaqut", "minimal", "wall_glass", "wall_solid")}   # Settings list
DEFAULT_THEME = "firouzeh"         # (Yaqut until 1.6.1; Altaf 2026-12-24)
WALL_KEYS = ("wall_glass", "wall_solid")       # these take their colours from the wallpaper


def migrate(key) -> str:
    """Theme key in use now for any key from an older settings file (every removed theme becomes the default)."""
    key = str(key or "")
    if key in THEMES:
        return key
    return DEFAULT_THEME


# ------------------------------------------------------------------ automatic light / dark (sunrise / sunset)
_loc = None                            # (lat, lng, tz) of the prayer-times place, set by the widget
_night_cache = (None, None)


def set_location(lat, lng, tz):
    global _loc, _night_cache
    if _loc != (lat, lng, tz):
        _loc, _night_cache = (lat, lng, tz), (None, None)


def is_night(now=None) -> bool:
    """True between sunset and sunrise at the chosen place (6:00-18:00 is day when no place / polar day)."""
    global _night_cache
    from datetime import datetime
    now = now or datetime.now()
    stamp = (now.date(), now.hour, now.minute)
    if _night_cache[0] == stamp:
        return _night_cache[1]
    night = not (6 <= now.hour < 18)
    if _loc:
        try:
            from . import prayer
            t = prayer.times_for(now.date(), *_loc)
            if t.get("sunrise") and t.get("sunset"):
                night = not (t["sunrise"] <= now < t["sunset"])
        except Exception:
            pass
    _night_cache = (stamp, night)
    return night


def dark_now(s) -> bool:
    """Is the dark version in use for settings s (theme_mode: auto | light | dark)?"""
    m = getattr(s, "theme_mode", "auto")
    return m == "dark" or (m != "light" and is_night())


def current(s) -> "Theme":
    return resolve(getattr(s, "theme", DEFAULT_THEME), getattr(s, "theme_mode", "auto"))


def follows_wall(key: str) -> bool:
    """Does this theme take its colours from the wallpaper?"""
    return key in WALL_KEYS


# ------------------------------------------------------------------ themes made from the wallpaper
import colorsys
import dataclasses

_wall_rgb = None            # main colour of the current wallpaper, set by the widget
_wall_accent = None         # (hue, saturation) of the wallpaper's accent colour, set by the widget


def dominant_color(img):
    """Most common colour of a QImage (coarse buckets, greys count less), slightly strengthened. (r, g, b)"""
    return palette(img)[0]


def palette(img):
    """(main colour, accent) of a QImage. The main colour is the most common one (greys count less); the accent is the
    most vivid of the wallpaper's other main colours that differs clearly from it, else a more vivid version of the
    main hue, else None (a grey wallpaper). The accent is (hue, saturation); its lightness is set when it is used."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    small = img.scaled(48, 48, Qt.AspectRatioMode.IgnoreAspectRatio,
                       Qt.TransformationMode.SmoothTransformation).convertToFormat(QImage.Format.Format_RGB32)
    buckets = {}
    for y in range(small.height()):
        for x in range(small.width()):
            v = small.pixel(x, y)
            r, g, b = (v >> 16) & 255, (v >> 8) & 255, v & 255
            k = (r >> 5, g >> 5, b >> 5)
            w = 1.0 + 2.0 * (max(r, g, b) - min(r, g, b)) / 255.0        # a colour beats an equal amount of grey
            e = buckets.setdefault(k, [0.0, 0.0, 0.0, 0.0])
            e[0] += w; e[1] += r * w; e[2] += g * w; e[3] += b * w
    if not buckets:
        return (30, 44, 70), None
    ranked = sorted(buckets.values(), key=lambda t: t[0], reverse=True)
    total = sum(t[0] for t in ranked)

    def avg(e):
        return e[1] / e[0], e[2] / e[0], e[3] / e[0]          # 0..255
    e = ranked[0]
    r, g, b = (c / 255.0 for c in avg(e))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    main = colorsys.hls_to_rgb(h, l, min(1.0, s * 1.15))
    main_rgb = tuple(round(c * 255) for c in main)
    # the accent: the most vivid of the other main colours (at least 3 % of the picture) that is clearly not the background
    best, best_score = None, 0.0
    for o in ranked[1:8]:
        if o[0] < 0.03 * total:
            break
        orgb = avg(o)
        oh, ol, os_ = colorsys.rgb_to_hls(*(c / 255.0 for c in orgb))
        dist = sum((a - b2) ** 2 for a, b2 in zip(orgb, avg(e))) ** 0.5
        if os_ < 0.35 or not 0.15 < ol < 0.9 or dist < 90:
            continue
        score = os_ * (1.0 - abs(ol - 0.5) * 0.8)
        if score > best_score:
            best, best_score = (oh, os_), score
    if best is None and s >= 0.12:                           # one colour only: a brighter, more vivid version of it
        best = (h, max(0.65, min(0.95, s * 1.3)))
    return main_rgb, best


def set_wallpaper_color(rgb, accent=None):
    global _wall_rgb, _wall_accent
    _wall_rgb = tuple(rgb) if rgb else None
    _wall_accent = tuple(accent) if accent else None


def accent_follows(s) -> bool:
    """Does the accent colour follow the wallpaper? Own switch; when never set it is on for the wallpaper themes."""
    f = getattr(s, "accent_follow", None)
    return follows_wall(migrate(getattr(s, "theme", ""))) if f is None else bool(f)


def accent_from_wallpaper(s) -> bool:
    """True when the accent in use really comes from the wallpaper (switch on and the wallpaper has an accent)."""
    return bool(_wall_accent) and accent_follows(s)


def effective_accent(s, dark=None) -> str:
    """The accent colour in use ('#RRGGBB'): from the wallpaper if the switch is on and the wallpaper has one, else the
    colour chosen in Settings. `dark`: is the background it is shown on dark (None = the widget theme)."""
    if _wall_accent and accent_follows(s):
        if dark is None:
            dark = current(s).dark
        h, sat = _wall_accent
        r, g, b = colorsys.hls_to_rgb(h, 0.62 if dark else 0.50, max(0.55, min(0.95, sat)))
        return "#%02X%02X%02X" % (round(r * 255), round(g * 255), round(b * 255))
    if getattr(s, "accent", ""):
        return s.accent
    if follows_wall(migrate(getattr(s, "theme", ""))):          # a grey wallpaper has no accent: a calm blue
        return "#7FB2F0" if (current(s).dark if dark is None else dark) else "#2F6DB5"
    return "#%02X%02X%02X" % tuple(current(s).accent[:3])


def resolve(key: str, mode: str = "auto", fallback: str = DEFAULT_THEME) -> Theme:
    """The Theme for a settings key and a light/dark mode (auto = by sunrise / sunset)."""
    key = migrate(key)
    dark = mode == "dark" or (mode not in ("light", "dark") and is_night())
    return wallpaper_theme(key, dark) if key in WALL_KEYS else VARIANTS[(key, dark)]


_made = {}


def wall_is_dark() -> bool:
    r, g, b = _wall_rgb or (30, 44, 70)
    return 0.299 * r + 0.587 * g + 0.114 * b < 140


def wallpaper_theme(key: str, dark: bool) -> Theme:
    """The wallpaper theme in a shade of the wallpaper's main colour (deep for the dark version, pale for the light)."""
    src = VARIANTS[(key, dark)]
    if not _wall_rgb:
        return src
    ck = (key, _wall_rgb, dark)
    if ck in _made:
        return _made[ck]
    h, l, s = colorsys.rgb_to_hls(*(c / 255.0 for c in _wall_rgb))

    def shade(ll, ss):
        return tuple(round(c * 255) for c in colorsys.hls_to_rgb(h, max(0.0, min(1.0, ll)), max(0.0, min(1.0, ss))))
    if dark:
        base = shade(max(0.12, min(0.22, l * 0.62)), min(s, 0.50))
        text, hol = (255, 255, 255), (255, 138, 138)
        step = shade(0.62, min(1.0, s + 0.1))
        card, border = step + (62,), step + (112,)
    else:
        base = shade(max(0.88, min(0.93, 0.82 + l * 0.14)), min(s, 0.50))
        text, hol = shade(0.17, min(s, 0.45)), (184, 48, 38)
        step = shade(0.48, min(s, 0.60))
        card, border = (255, 255, 255, 120), step + (120,)
    t = dataclasses.replace(src, base=base, text=text + (255,), sub=text + (185,), holiday=hol + (255,), line=text + (42,),
                            card=card, border=border, accent=step)
    if len(_made) > 40:
        _made.clear()
    _made[ck] = t
    return t
