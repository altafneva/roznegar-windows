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


THEMES = {
    # 1.4: the gold design from Altaf's pictures. royal_wall (the default) takes its colours from the wallpaper
    # (dark or light by the wallpaper, or as chosen); royal_light / royal_dark are the fixed colours of the pictures.
    "royal_wall": Theme("royal_wall", "مواقیت طلایی، رنگ کاغذدیواری (پیش‌فرض)", "Mawaqit gold, wallpaper colours (default)",
                        False, False, (251, 247, 239), (28, 53, 80, 255), (125, 110, 88, 255), (208, 72, 72, 255),
                        (174, 138, 62, 60), (255, 253, 248, 235), (198, 164, 90, 200), True, (174, 138, 62, 255),
                        (42, 140, 140, 255)),
    "royal_light": Theme("royal_light", "مواقیت طلایی روشن", "Mawaqit gold, light", False, False, (251, 247, 239),
                         (28, 53, 80, 255), (125, 110, 88, 255), (208, 72, 72, 255), (174, 138, 62, 60),
                         (255, 253, 248, 235), (198, 164, 90, 200), True, (174, 138, 62, 255), (42, 140, 140, 255)),
    "royal_dark": Theme("royal_dark", "مواقیت طلایی تیره", "Mawaqit gold, dark", False, True, (11, 34, 50),
                        (243, 235, 216, 255), (163, 181, 191, 255), (240, 123, 108, 255), (210, 174, 92, 60),
                        (20, 56, 76, 235), (210, 174, 92, 200), True, (216, 181, 98, 255), (47, 165, 155, 255)),
    # the default theme, in the colours of the Mawaqit logo: navy tile, gold ornaments, teal highlights
    "mawaqit": Theme("mawaqit", "مواقیت ساده", "Mawaqit plain", False, True, (24, 52, 74),
                     (247, 238, 214, 255), (247, 238, 214, 180), (255, 150, 128, 255),
                     (214, 186, 120, 60), (43, 168, 156, 72), (214, 186, 120, 140)),
    "dark_glass": Theme("dark_glass", "شیشه‌ای تیره", "Dark glass", True, True, (10, 22, 14),
                        (255, 255, 255, 255), (255, 255, 255, 185), (255, 107, 107, 255),
                        (255, 255, 255, 40), (255, 255, 255, 22), (255, 255, 255, 80)),
    "light_glass": Theme("light_glass", "شیشه‌ای روشن", "Light glass", True, False, (255, 255, 255),
                         (20, 30, 40, 255), (20, 30, 40, 175), (200, 40, 50, 255),
                         (20, 30, 40, 45), (255, 255, 255, 70), (255, 255, 255, 170)),
    "dark_solid": Theme("dark_solid", "تیره ساده", "Solid dark", False, True, (28, 32, 40),
                        (245, 247, 250, 255), (245, 247, 250, 170), (255, 107, 107, 255),
                        (255, 255, 255, 35), (255, 255, 255, 14), (255, 255, 255, 40)),
    "light_solid": Theme("light_solid", "روشن ساده", "Solid light", False, False, (246, 247, 250),
                         (25, 32, 44, 255), (25, 32, 44, 165), (200, 40, 50, 255),
                         (25, 32, 44, 40), (25, 32, 44, 12), (25, 32, 44, 40)),
    "midnight_glass": Theme("midnight_glass", "آبی نیمه‌شب (شیشه‌ای)", "Midnight blue (glass)", True, True, (20, 29, 58),
        (236, 240, 255, 255), (236, 240, 255, 178), (255, 123, 123, 255),
        (236, 240, 255, 42), (111, 140, 255, 78), (150, 170, 255, 90)),
    "midnight_solid": Theme("midnight_solid", "آبی نیمه‌شب (ساده)", "Midnight blue (solid)", False, True, (20, 29, 58),
        (236, 240, 255, 255), (236, 240, 255, 178), (255, 123, 123, 255),
        (236, 240, 255, 42), (111, 140, 255, 78), (150, 170, 255, 90)),
    "turquoise_glass": Theme("turquoise_glass", "فیروزه‌ای (شیشه‌ای)", "Turquoise (glass)", True, True, (14, 111, 115),
        (233, 251, 248, 255), (233, 251, 248, 178), (255, 210, 122, 255),
        (233, 251, 248, 42), (63, 214, 198, 84), (140, 235, 225, 100)),
    "turquoise_solid": Theme("turquoise_solid", "فیروزه‌ای (ساده)", "Turquoise (solid)", False, True, (14, 111, 115),
        (233, 251, 248, 255), (233, 251, 248, 178), (255, 210, 122, 255),
        (233, 251, 248, 42), (63, 214, 198, 84), (140, 235, 225, 100)),
    "rose_glass": Theme("rose_glass", "غروب صورتی (شیشه‌ای)", "Sunset rose (glass)", True, True, (122, 47, 82),
        (255, 240, 243, 255), (255, 240, 243, 178), (255, 208, 160, 255),
        (255, 240, 243, 42), (255, 143, 107, 90), (255, 180, 160, 100)),
    "rose_solid": Theme("rose_solid", "غروب صورتی (ساده)", "Sunset rose (solid)", False, True, (122, 47, 82),
        (255, 240, 243, 255), (255, 240, 243, 178), (255, 208, 160, 255),
        (255, 240, 243, 42), (255, 143, 107, 90), (255, 180, 160, 100)),
    "forest_glass": Theme("forest_glass", "سبز جنگلی (شیشه‌ای)", "Forest green (glass)", True, True, (31, 61, 43),
        (237, 247, 234, 255), (237, 247, 234, 178), (255, 154, 138, 255),
        (237, 247, 234, 42), (127, 207, 106, 80), (160, 220, 140, 90)),
    "forest_solid": Theme("forest_solid", "سبز جنگلی (ساده)", "Forest green (solid)", False, True, (31, 61, 43),
        (237, 247, 234, 255), (237, 247, 234, 178), (255, 154, 138, 255),
        (237, 247, 234, 42), (127, 207, 106, 80), (160, 220, 140, 90)),
    "paper_glass": Theme("paper_glass", "کاغذ گرم (شیشه‌ای)", "Warm paper (glass)", True, False, (244, 234, 216),
        (74, 59, 40, 255), (74, 59, 40, 178), (192, 57, 43, 255),
        (74, 59, 40, 42), (201, 138, 58, 70), (190, 165, 120, 200)),
    "paper_solid": Theme("paper_solid", "کاغذ گرم (ساده)", "Warm paper (solid)", False, False, (244, 234, 216),
        (74, 59, 40, 255), (74, 59, 40, 178), (192, 57, 43, 255),
        (74, 59, 40, 42), (201, 138, 58, 70), (190, 165, 120, 200)),
    "gold_glass": Theme("gold_glass", "مشکی و طلایی (شیشه‌ای)", "Black and gold (glass)", True, True, (10, 10, 10),
        (243, 234, 210, 255), (243, 234, 210, 178), (255, 107, 107, 255),
        (243, 234, 210, 42), (216, 178, 74, 80), (216, 178, 74, 120)),
    "gold_solid": Theme("gold_solid", "مشکی و طلایی (ساده)", "Black and gold (solid)", False, True, (10, 10, 10),
        (243, 234, 210, 255), (243, 234, 210, 178), (255, 107, 107, 255),
        (243, 234, 210, 42), (216, 178, 74, 80), (216, 178, 74, 120)),
    # built from the main colour of the desktop wallpaper (see resolve() below); these entries only name them
    "wall_glass": Theme("wall_glass", "رنگ کاغذدیواری (شیشه‌ای)", "Wallpaper colour (glass)", True, True, (30, 44, 70),
                        (255, 255, 255, 255), (255, 255, 255, 180), (255, 123, 123, 255),
                        (255, 255, 255, 42), (255, 255, 255, 40), (255, 255, 255, 90)),
    "wall_solid": Theme("wall_solid", "رنگ کاغذدیواری (ساده)", "Wallpaper colour (solid)", False, True, (30, 44, 70),
                        (255, 255, 255, 255), (255, 255, 255, 180), (255, 123, 123, 255),
                        (255, 255, 255, 42), (255, 255, 255, 40), (255, 255, 255, 90)),
}

# Order shown in Settings: the gold design (default + light + dark), the old default, the two wallpaper-colour
# themes, light glass, dark glass, then the rest.
_ORDER = ["royal_wall", "royal_light", "royal_dark", "mawaqit", "wall_glass", "wall_solid", "light_glass", "dark_glass"]
THEMES = {k: THEMES[k] for k in _ORDER + [k for k in THEMES if k not in _ORDER]}
DEFAULT_THEME = "royal_wall"
WALL_KEYS = ("wall_glass", "wall_solid", "royal_wall")


def follows_wall(key: str) -> bool:
    """Does this theme take its colours from the wallpaper?"""
    return key in WALL_KEYS


# ------------------------------------------------------------------ themes made from the wallpaper
import colorsys
import dataclasses

_wall_rgb = None            # main colour of the current wallpaper, set by the widget
_wall_accent = None         # (hue, saturation) of the wallpaper's accent colour, set by the widget
_made = {}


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
    return str(getattr(s, "theme", "")) in ("wall_glass", "wall_solid") if f is None else bool(f)


def accent_from_wallpaper(s) -> bool:
    """True when the accent in use really comes from the wallpaper (switch on and the wallpaper has an accent)."""
    return bool(_wall_accent) and accent_follows(s)


def effective_accent(s, dark=None) -> str:
    """The accent colour in use ('#RRGGBB'): from the wallpaper if the switch is on and the wallpaper has one, else the
    colour chosen in Settings. `dark`: is the background it is shown on dark (None = the widget theme)."""
    if _wall_accent and accent_follows(s):
        if dark is None:
            dark = resolve(s.theme, getattr(s, "wall_theme_mode", "auto")).dark
        h, sat = _wall_accent
        r, g, b = colorsys.hls_to_rgb(h, 0.62 if dark else 0.50, max(0.55, min(0.95, sat)))
        return "#%02X%02X%02X" % (round(r * 255), round(g * 255), round(b * 255))
    return s.accent


def wallpaper_theme(key: str, rgb, mode: str = "auto") -> Theme:
    """Theme whose background is a shade of `rgb`; mode: auto | dark | light."""
    rgb = tuple(rgb or (30, 44, 70))
    ck = (key, rgb, mode)
    if ck in _made:
        return _made[ck]
    h, l, s = colorsys.rgb_to_hls(*(c / 255.0 for c in rgb))
    lum = (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255.0
    dark = mode == "dark" or (mode != "light" and lum < 0.55)

    def shade(ll, ss):
        return tuple(round(c * 255) for c in colorsys.hls_to_rgb(h, max(0.0, min(1.0, ll)), max(0.0, min(1.0, ss))))
    if dark:
        base = shade(max(0.12, min(0.24, l * 0.62)), min(s, 0.50))
        text, hol = (255, 255, 255), (255, 128, 128)
        step = shade(0.62, min(1.0, s + 0.1))
        card, border = step + (74,), step + (112,)
    else:
        base = shade(max(0.86, min(0.93, 0.80 + l * 0.14)), min(s, 0.50))
        text, hol = shade(0.17, min(s, 0.45)), (192, 57, 43)
        step = shade(0.48, min(s, 0.60))
        card, border = step + (56,), step + (120,)
    src = THEMES[key]
    t = Theme(key, src.label, src.label_en, src.glass, dark, base, text + (255,), text + (178,), hol + (255,),
              text + (42,), card, border)
    if len(_made) > 40:
        _made.clear()
    _made[ck] = t
    return t


def royal_wall_theme(rgb, mode: str = "auto") -> Theme:
    """The gold design in the wallpaper's colours: the background is a shade of the wallpaper's main colour (dark or
    light by the wallpaper's brightness, or as chosen), ornaments stay gold, the second colour is the wallpaper's."""
    ck = ("royal_wall", tuple(rgb) if rgb else None, mode, _wall_accent)
    if ck in _made:
        return _made[ck]
    if not rgb:
        src = THEMES["royal_dark" if mode == "dark" else "royal_light"]
        t = dataclasses.replace(src, key="royal_wall", label=THEMES["royal_wall"].label,
                                label_en=THEMES["royal_wall"].label_en)
        _made[ck] = t
        return t
    h, l, s = colorsys.rgb_to_hls(*(c / 255.0 for c in rgb))
    lum = (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255.0
    dark = mode == "dark" or (mode != "light" and lum < 0.55)

    def shade(ll, ss):
        return tuple(round(c * 255) for c in colorsys.hls_to_rgb(h, max(0.0, min(1.0, ll)), max(0.0, min(1.0, ss))))
    ah, asat = _wall_accent if _wall_accent else (h, max(0.45, s))
    second = tuple(round(c * 255) for c in colorsys.hls_to_rgb(ah, 0.55 if dark else 0.38, max(0.45, min(0.85, asat))))
    if dark:
        base = shade(max(0.10, min(0.17, l * 0.5)), min(s, 0.55))
        card = shade(max(0.16, min(0.24, l * 0.7)), min(s, 0.50)) + (235,)
        text, sub, hol = (243, 235, 216), shade(0.72, min(s, 0.22)), (240, 123, 108)
        gold = (216, 181, 98)
    else:
        base = shade(0.955, min(s, 0.40))
        card = shade(0.985, min(s, 0.35)) + (235,)
        text, sub, hol = shade(0.20, min(s, 0.45)), shade(0.40, min(s, 0.18)), (208, 72, 72)
        gold = (174, 138, 62)
    src = THEMES["royal_wall"]
    t = Theme("royal_wall", src.label, src.label_en, False, dark, base, text + (255,), sub + (255,), hol + (255,),
              gold + (60,), card, (210, 174, 92, 200) if dark else (198, 164, 90, 200), True, gold + (255,),
              second + (255,))
    if len(_made) > 40:
        _made.clear()
    _made[ck] = t
    return t


def resolve(key: str, mode: str = "auto", fallback: str = DEFAULT_THEME) -> Theme:
    """The Theme for a settings key (the wallpaper themes are built from the current wallpaper colour)."""
    if key == "royal_wall":
        return royal_wall_theme(_wall_rgb, mode)
    if key in ("wall_glass", "wall_solid"):
        return wallpaper_theme(key, _wall_rgb, mode)
    if key not in THEMES:
        return resolve(fallback, mode) if fallback in THEMES and fallback != key else THEMES[DEFAULT_THEME]
    return THEMES[key]
