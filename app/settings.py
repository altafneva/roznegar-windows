import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Optional


@dataclass
class Settings:
    theme: str = "firouzeh"            # firouzeh (default) | yaqut | minimal | wall_glass | wall_solid (themes.THEMES)
    theme_mode: str = "auto"           # auto (light by day, dark after sunset at the prayer-times place) | light | dark
    accent: str = ""                   # own accent colour '#RRGGBB'; "" = the theme's own accent
    accent_follow: Optional[bool] = None   # accent colour follows the wallpaper; None = on for the wallpaper themes only
    note_color: str = "#2BA89C"
    highlight_notes: bool = True       # master switch for marking days that have notes
    default_highlight: str = "dot"     # highlight style given to new notes: none | dot | full
    glass_strength: int = 55           # 0..100
    scale: int = 100                   # percent, 40..160
    show_today_card: bool = True
    show_occasions: bool = True        # the day's official occasions (روز وحدت حوزه و دانشگاه …) under the date card
    mark_today: bool = True
    always_on_bottom: bool = True
    locked: bool = False
    hijri_adjust: int = 0              # -2..+2 days
    hijri_notice: dict = field(default_factory=dict)   # state of the Islamic-table reminders (app/hijri_notice.py)
    autostart: bool = False
    language: str = "fa"               # fa | en : interface language
    primary_cal: str = "solar"         # solar | gregorian | hijri : which calendar is the big/main one
    bg_opacity: int = 100              # % : opacity of the panel background only (text stays sharp)
    widget_opacity: int = 100          # % : opacity of the whole widget (30..100)
    hotkey: str = "Ctrl+Alt+C"         # global show/hide shortcut ("" = off)
    data_folder: str = ""              # folder with notes.json (kept in sync by a sync service); "" = default
    reminders: bool = True
    show_prayer: bool = False          # prayer-times strip under the date card
    prayer_city: int = 0               # index into prayer.CITIES; -1 = custom location below
    prayer_method: str = "qom"         # key of prayer.METHODS (1.5 default: Leva Institute, Qom)
    prayer_custom_name: str = ""
    prayer_lat: float = 28.6139
    prayer_lng: float = 77.2090
    prayer_tz: float = 5.5
    prayer_asr: bool = False           # (before 1.5) also show Asr in the strip
    prayer_isha: bool = False          # (before 1.5) also show Isha in the strip
    prayer_shown: list = field(default_factory=lambda: ["fajr", "sunrise", "dhuhr", "sunset", "maghrib", "midnight"])
    show_indian: bool = False          # Indian festivals and holidays (Diwali, Holi, ...): OFF by default (Altaf)
    prayer_hanafi: bool = False        # Asr by the Hanafi rule (shadow = 2x)
    show_cal_solar: bool = True        # small dates of the other calendars (the main calendar is always shown)
    show_cal_gregorian: bool = False   # Altaf 2026-12-19: only the solar calendar by default
    show_cal_hijri: bool = False
    ui_theme: str = "widget"          # look of dialogs: widget (same as the widget, default) | light | dark | system
    autohide: bool = False             # slide off the screen edge, come back when the mouse touches that edge
    hide_delay: float = 1.0            # seconds after the mouse leaves before an auto-hidden widget slides away
    edge_line: bool = True             # thin line at the screen edge while the widget is auto-hidden
    position: str = "custom"           # top | center | bottom (automatic, on pos_side) | custom (where the user dragged it)
    pos_side: str = "right"            # left | right edge for the automatic positions
    last_preset: str = "top"           # the automatic position "Reset position" goes back to
    square_corners: bool = False       # (old setting, replaced by corner_radius)
    corner_radius: int = 28            # 0 (square) .. 30
    wall_theme_mode: str = "auto"      # wallpaper-colour themes: auto | dark | light
    cals141: bool = True               # False/missing before 1.4.1: switch once to "solar calendar only"
    design14: bool = True              # False/missing in a settings file from before 1.4: switch once to the gold design
    design15: bool = True              # False/missing before 1.5: switch once to the default theme, automatic light/dark
    firouzeh162: bool = True           # False/missing before 1.6.2: switch once from the old default (Yaqut) to Firouzeh
    setup15: bool = False              # the first-run questions (place, prayer method) were answered
    full_height: bool = False          # stretch from the top of the screen down to the taskbar
    tile_mode: bool = False            # show a small tile that grows into the full calendar when the mouse rests on it
    tile_size: str = "large"           # large (96 px) | xlarge (256 px)
    tile_x: Optional[int] = None       # where the tile sits (the full calendar keeps its own x / y)
    tile_y: Optional[int] = None
    sync_enabled: bool = False         # Wi-Fi sync with the phone app (server on this PC)
    sync_pc_id: str = ""               # random id of this PC, made once
    sync_phones: list = field(default_factory=list)   # paired phones: [{id, name, key (base64), last (epoch ms)}]
    sync_pcs: list = field(default_factory=list)      # 1.5: other PCs this PC syncs with as a client (app/pcsync.py)
    x: Optional[int] = None
    y: Optional[int] = None


class SettingsStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.data = Settings()
        self.load()

    def load(self):
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return
        names = {f.name for f in fields(Settings)}
        for k, v in raw.items():
            if k in names:
                setattr(self.data, k, v)
        d = self.data
        if not isinstance(d.hijri_notice, dict):
            d.hijri_notice = {}
        if not isinstance(d.sync_phones, list):
            d.sync_phones = []
        if not isinstance(d.sync_pcs, list):
            d.sync_pcs = []
        if not isinstance(d.sync_pc_id, str):
            d.sync_pc_id = ""
        if "cals141" not in raw:           # 1.4.1 (Altaf): only the solar calendar shown by default
            d.show_cal_gregorian = d.show_cal_hijri = False
            d.cals141 = True
        if "design15" not in raw:          # first start of 1.5 (Altaf 2026-12-22): the old themes are gone
            wall = d.theme in ("wall_glass", "wall_solid")          # 1.6: these two exist again, so keep that choice
            d.theme, d.theme_mode, d.accent, d.ui_theme, d.design15 = d.theme if wall else "firouzeh", "auto", "", "widget", True
            if "prayer_shown" not in raw:
                d.prayer_shown = [k for k in ("fajr", "sunrise", "dhuhr", "asr", "sunset", "maghrib", "isha", "midnight")
                                  if k not in ("asr", "isha") or raw.get("prayer_" + k)]
        if "firouzeh162" not in raw:       # 1.6.2 (Altaf 2026-12-24): Firouzeh is the default instead of Yaqut. A saved
            if d.theme == "yaqut":         # "yaqut" was nearly always just the old default; every other choice stays
                d.theme = "firouzeh"
            d.firouzeh162 = True
        from .themes import migrate
        d.theme = migrate(d.theme)
        if d.theme_mode not in ("auto", "dark", "light"):
            d.theme_mode = "auto"
        if not isinstance(d.prayer_shown, list):
            d.prayer_shown = list(Settings().prayer_shown)
        if "corner_radius" not in raw and raw.get("square_corners"):
            d.corner_radius = 0
        try:
            d.corner_radius = max(0, min(30, int(d.corner_radius)))
        except (TypeError, ValueError):
            d.corner_radius = 28
        if d.position not in ("top", "center", "bottom", "custom"):
            d.position = "custom"
        if d.last_preset not in ("top", "center", "bottom"):
            d.last_preset = "top"
        if d.tile_size not in ("large", "xlarge"):
            d.tile_size = "large"
        if d.tile_mode and d.autohide:
            d.autohide = False               # the two modes exclude each other
        if d.pos_side not in ("left", "right"):
            d.pos_side = "right"
        try:
            d.hide_delay = max(0.0, min(5.0, float(d.hide_delay)))
        except (TypeError, ValueError):
            d.hide_delay = 1.0

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self.data), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)
