# Mawaqit (مواقیت, formerly Roznegar) — rebuild-from-scratch prompt pack

_Version 1.4. Parts 0–5 describe the app as it was in 1.1 (still true); **PART 6 lists what 1.2 added, PART 7 what 1.3 changed and PART 8 the 1.4 gold design** — always give it to the AI together with the part it changes._

**If you have `Mawaqit-rebuild-kit.zip` (or the two source zips)** (full source of both apps): don't rebuild. Build it as in its `START-HERE.md`, and for changes send the AI only PART 0 + your request + the one or two files its file map names.
**Without the kit**, rebuild from this document:

How to use with a free AI (small context):
1. Start a new chat. Paste **PART 0** + **ONE** other part. Ask: "Write the files of this part. Full files, no explanations."
2. If the reply is cut off, say "continue from <file name>". One part per chat keeps tokens low.
3. Order: 0+1 (core) → 0+2 (Windows widget) → 0+3 (Windows sync server) → 0+4 (Android) → 0+5 (tests).
4. For a later part, also paste the file list (names + function signatures only) of earlier parts, not the code.
5. Errors: paste only the error text + the one file it names.

---------------------------------------------------------------------------
## PART 0 — Context (paste every time)

You are a senior developer. Build "Mawaqit" (مواقیت; formerly "Roznegar"), a three-calendar app: Solar Hijri (Jalali, main by default), Gregorian, Islamic (Hijri lunar), with official Iranian holidays, per-day notes, reminders, and Wi-Fi sync between:
- **Windows desktop widget**: Python 3.14+, PySide6, packaged with PyInstaller (`build.bat` → `dist\Mawaqit\Mawaqit.exe`, installer `installer\Mawaqit.iss` (Inno Setup) → `Mawaqit-Setup-<version>.exe`). Folder: `main.py`, `app\*.py`, `fonts\` (Vazirmatn Regular/Medium/SemiBold/Bold, OFL), `assets\` (icon.ico/png), `tests\`.
- **Android app**: Kotlin + Jetpack Compose (Material3), package `ir.mawaqit` (new app id from 1.2; app name Mawaqit / مواقیت), minSdk 26, target/compile 34, Java 17, WorkManager, font Vazirmatn. Pure logic in `ir.mawaqit.core`, UI in `ir.mawaqit.app`.
Rules: UI bilingual Persian (`fa`, RTL, Persian digits ۰-۹) / English (`en`, LTR, Latin digits); `tr(fa, en)` helper everywhere. Gregorian numbers always Latin digits. Font Vazirmatn everywhere. Data stays local; no internet, no accounts. Robust: bad/unknown data must never crash; keep unknown JSON keys.
Data folder (Windows): `%APPDATA%\Mawaqit\` (copied once from `%APPDATA%\Roznegar\` if that exists) → `settings.json`, `notes.json`, `backups\` (daily, keep 10), `sync-backups\` (keep 20), `app.lock` (single instance via QLockFile; second start shows "already running").

---------------------------------------------------------------------------
## PART 1 — Shared core logic (write in Python; Android ports it 1:1 to Kotlin)

### 1.1 Jalali ⇄ Gregorian
Use the standard "jalaali" algorithm (jalaali-js port): breaks `[-61,9,38,199,426,686,756,818,1111,1181,1210,1635,2060,2097,2192,2262,2324,2394,2456,3178]`, `jalCal(jy)` → (leap, gy, march). Months 1–6 = 31 days, 7–11 = 30, 12 = 29/30 (leap). Functions: `to_jalali(date)`, `from_jalali(y,m,d)`, `month_length(y,m)`, `add_months`.
Month names fa: فروردین اردیبهشت خرداد تیر مرداد شهریور مهر آبان آذر دی بهمن اسفند; en: Farvardin Ordibehesht Khordad Tir Mordad Shahrivar Mehr Aban Azar Dey Bahman Esfand.

### 1.2 Islamic (Hijri) dates
- Official table (Iran, year 1405) — first day of each lunar month (Gregorian, hijri y, m):
  2026-03-21 1447/10, 04-19 1447/11, 05-18 1447/12, 06-16 1448/1, 07-16 1448/2, 08-14 1448/3, 09-13 1448/4, 10-12 1448/5, 11-11 1448/6, 12-11 1448/7, 2027-01-10 1448/8, 02-08 1448/9, 03-10 1448/10.
  Inside 2026-03-21 … (last start + 28 days) use the table.
- Outside: tabular (civil) Islamic calendar (Kuwaiti algorithm on JDN = ordinal+1721425), shifted by K days, K ∈ {0,1,-1,2,-2,3,-3} = first value where tabular(last_table_start+K) = (1448,10,1).
- `hijri_for(d, adjust)` = lookup(d + adjust days); setting `hijri_adjust` −2…+2. `hijri_to_date(y,m,d)` = search ±45 days around estimate `622-07-19 + (y-1)*354.3667 + (m-1)*29.5306 + (d-1)`.
- Month length = 30 if day 30 maps to same month else 29.
Names fa: محرم صفر ربیع‌الاول ربیع‌الثانی جمادی‌الاول جمادی‌الثانی رجب شعبان رمضان شوال ذی‌القعده ذی‌الحجه; en: Muharram Safar "Rabi I" "Rabi II" "Jumada I" "Jumada II" Rajab Shaban Ramadan Shawwal "Dhu al-Qadah" "Dhu al-Hijjah".

### 1.3 Holidays (red days; Fridays also red)
Solar (m,d): 1/1–1/4 Nowruz; 1/12 Islamic Republic Day; 1/13 Nature Day (Sizdah Bedar); 3/14 Demise of Imam Khomeini; 3/15 15 Khordad Uprising; 11/22 Victory of the Islamic Revolution; 12/29 Oil Nationalization Day.
Lunar (m,d): 1/9 Tasua; 1/10 Ashura; 2/20 Arbaeen; 2/28 Demise of the Prophet & Martyrdom of Imam Hasan; 2/30 Martyrdom of Imam Reza; 3/8 Martyrdom of Imam Hasan al-Askari; 3/17 Birth of the Prophet & Imam Jafar al-Sadiq; 6/3 Martyrdom of Fatima al-Zahra; 7/13 Birth of Imam Ali (Father's Day); 7/27 Mabath; 8/15 Birth of Imam Mahdi (Mid-Shaban); 9/21 Martyrdom of Imam Ali; 10/1 Eid al-Fitr; 10/2 Eid al-Fitr holiday; 10/25 Martyrdom of Imam Jafar al-Sadiq; 12/10 Eid al-Adha; 12/18 Eid al-Ghadir.
Rule: if lunar month has 29 days, its "30th" holiday is on the 29th. Persian names in fa UI (write the usual official Persian names), English names above in en UI.

### 1.4 Calendar view helpers
- `others(main)`: solar→(gregorian,hijri), gregorian→(solar,hijri), hijri→(solar,gregorian).
- Week: Solar/Hijri start Saturday (headings ش ی د س چ پ ج / Sa Su Mo Tu We Th Fr), Friday column red. Gregorian main: start Monday, headings `M T W T F S S`, Sunday column red. Column = `weekday()` for Gregorian, `(weekday()+2)%7` otherwise. `sat_index(d) = (weekday()+2)%7` (Sat=0 … Fri=6).
- Month title = "<month name> <year>"; `range_label(cal, days)` for the other calendars: "Jan 2027", or "January – February 2027", or across years.

### 1.5 Note model (notes.json v3)
`{"version":3, "notes":[...], "deleted":{"<id>":"<stamp>"}}`
Note fields: `id` (uuid), `text`, `greg` (ISO start date / rule anchor), `rule` (dict, 1.6), `color` ("" = default note color), `highlight` none|dot|full, `items` [checklist texts], `ticks` {day:[item idx]}, `done_dates` [day], `skipped` [day] ("not interested in only this one"), `dropped` bool ("not interested anymore", moved to own tab, restorable), `rtime` "HH:MM" or "", `roffset` int (reminder N days before occurrence), `rstate` {day:"ack" | ISO snooze-until}, `created`, `updated` (last CONTENT change), `updated_by` pc|phone, `day_updated` {day:stamp}, `conflict` bool, `conflict_of` id. Keep any unknown key untouched (`extra`).
- day = Gregorian `YYYY-MM-DD`. Stamps: write UTC with ms `2026-12-07T15:40:12.123Z`, strictly increasing per app (`max(now_ms, last+1)`); read zone-less old stamps as local time; compare as epoch ms; empty/bad = 0.
- Content change → `updated=now, updated_by`. Per-day change (tick, done, skip, snooze, ack) → `day_updated[day]=now` only. Delete → remove + `deleted[id]=now`.
- Checklist: in the single note text box, lines starting with `- ` are checklist items. Note is done for a day when all items ticked (or in `done_dates` if no items). Done = crossed out/faded.
- Save atomically (write .tmp then replace). Daily dated backup, keep 10. Bad notes (not dicts / no id) are skipped, not fatal.

### 1.6 Repeat rule (plain dict)
`kind` none|days|weeks|months|years|nth_weekday; `n` every N (≥1); `cal` solar|gregorian|hijri (months/years/nth_weekday; nth_weekday never hijri → gregorian); `weekdays` [0..6 Sat=0] for weeks (default = start's weekday); `nth` 1..4 or −1 (last) + `wd`; `ay,am,ad` anchor in `cal` (filled from start); `end` never|date|count, `end_date`, `end_count`; `origin` optional birth/start year → show age "turns N" / «N ساله».
Match(d): d ≥ start; none: d==start; days: (d−start)%n==0; weeks: weekday in set and whole-week diff (weeks start Saturday) %n==0; months/years: month diff %n (or %12n) == 0 and day == min(ad, month length) (31st/Esfand 30 → last day); nth_weekday: weekday==wd and ((day−1)//7+1)==nth, or last: day+7 > month length. End count: scan forward to find the Nth occurrence (cache it).
Editing a repeating note: ask "only this one" (skip/tick that day) or "all future ones".

### 1.7 Merge (must pass the 19 test vectors in Part 5)
`merge(A, B, last_sync=0, make_conflicts=False, now)`; A = this device.
1. `deleted` = union; same id → larger instant (tie: A's string).
2. Each id in A∪B: one side only → deep copy. Both → W = larger `updated` instant (missing → `created`; tie → A), L = other; R = copy of W, then per day (days = all keys/values in ticks, rstate, done_dates, skipped, day_updated of both): tA/tB = day_updated instants (0 if missing). tA≠tB → take that day's whole state from the newer side (ticks[day] present/absent, in done_dates, in skipped, rstate[day], day_updated[day]). tA=tB → ticks = sorted union (absent if both absent); done/skipped = either; rstate = "ack" if either ack else W's else L's; day_updated = W's else L's. Write back sorted; empty day_updated → `{}`.
   Conflict copy (only make_conflicts and last_sync>0): if A.updated>last_sync and B.updated>last_sync and they differ (JSON-equal) in any of text, items, greg, rule → add copy of L with `id = L.id+"-c"+str(instant(L.updated))`, `conflict=true`, `conflict_of=L.id`; skip if that id exists or is deleted.
3. Drop note if `deleted[id]` instant ≥ note.updated instant.
4. Purge tombstones older than now−180 days.
5. Output = A's top-level object (its unknown keys kept), `version=3`, notes sorted by (greg, created, id), deleted sorted by id. Merge is idempotent.

---------------------------------------------------------------------------
## PART 2 — Windows widget (PySide6) — appearance and behaviour

### 2.1 Window
Frameless, translucent, tool window (no taskbar button), tray icon. All drawing with QPainter in logical units, base width **560**, scaled by `scale`% (40–160; below 55% show only the main calendar's dates). Layout constants: PAD 26, grid row height 62, event line 25, max 8 event lines.
Vertical layout (top→bottom, y starts PAD−6):
1. **Today card** (if on): rect PAD..W−PAD, h 112, radius 20, fill theme.card. Right: big day number of main calendar, 62px Bold, accent colour. Left of it: month+year 26px Bold (text) and below it weekday 19px Medium (sub), plus "· in 3d / 3d ago" and "· <holiday>" when the selected day ≠ today. Left side: the other two calendars' full dates (17px text, then 15px sub). Card shows the SELECTED day (click a day selects it).
2. **Prayer strip** (if on): h 84; title line 13px; columns of name (13px; next prayer in accent with outline) + time HH:MM 19px Bold. Shows Fajr, Sunrise, Dhuhr, (Asr), Sunset, Maghrib, (Isha).
3. **Title row** h 84: month title 38px Bold centred (click → today); prev/next arrows at the sides; under it the other two calendars' range labels 15px Medium (sub), one left one right. **Today button** (14px DemiBold pill, accent) beside the month arrow, only when another month is shown or another day selected; shrinks to a round arrow if title is long.
4. Line, then **weekday headings** h 34, 19px DemiBold (red for Friday/Sunday column).
5. **Grid**: 7 columns, rows×62. Cell = rect inset 3/2, radius 12. Main day number 25px Bold (centred in whole cell if both small calendars hidden); under it the two other calendars' day numbers 13px Medium side by side; a small number equal to 1 (month start) is in accent. Fri/holiday numbers in red. Holiday cell: red fill α55 + red border α190. Today: accent border 2.2 (setting `mark_today`). Selected day: accent fill α40 + border α200. Hover tint white α28 (dark) / 55 (light). Faint row separators.
   Note marking (`highlight_notes` master switch): per note `highlight`: full = cell tint (α60) + 2px border in the first full note's colour; dot = up to 3 dots (r 2.8) at the top corner, one per note colour; none = list only. Past days: same but faded (border α85, tint α18, dots α90).
6. Line, then **event list** for the shown month (holidays + notes, by date): coloured dot, "<day> <month>" 15px Bold in note/red colour, text 15px Medium elided, countdown 13px sub on the far side ("Today", "Tomorrow", "in 12 days"). Done = strike-out + faded. "+N more…" when over the limit. Empty: "No events this month". Yearly notes with origin show age.
**Full height** option: from screen top to taskbar, more event lines.
RTL: in fa everything mirrored; in en the whole layout runs left-to-right.

### 2.2 Background, themes, colours
Panel = rounded rect (radius `corner_radius` 0–30, default 28, × scale). Background has its own opacity `bg_opacity` (text stays sharp); `widget_opacity` 30–100 for whole window; border α follows bg opacity (0.25+0.75×).
Glass themes: crop the current wallpaper (cover-scaled to screen, blurred once at ¼ size with radius 8, cached by path+mtime) behind the window, then fill tint `base` with α = 80+strength×150 (no wallpaper: 120+strength×100), `glass_strength` default 55, plus white α14 (dark) / 40 (light). Solid: fill base.
Theme table: key → base RGB; text; sub α; holiday; card RGBA; border RGBA (line = text α~40):
- dark_glass (10,22,14) text white, sub α185, hol (255,107,107), card (255,255,255,22), border (255,255,255,80)
- light_glass (255,255,255) text (20,30,40), sub α175, hol (200,40,50), card (255,255,255,70), border (255,255,255,170)
- dark_solid (28,32,40) text (245,247,250), sub α170, hol (255,107,107), card (255,255,255,14), border (255,255,255,40)
- light_solid (246,247,250) text (25,32,44), sub α165, hol (200,40,50), card (25,32,44,12), border (25,32,44,40)
- midnight (20,29,58) text (236,240,255) sub α178 hol (255,123,123) card (111,140,255,78) border (150,170,255,90)
- turquoise (14,111,115) text (233,251,248) hol (255,210,122) card (63,214,198,84) border (140,235,225,100)
- rose "Sunset rose" (122,47,82) text (255,240,243) hol (255,208,160) card (255,143,107,90) border (255,180,160,100)
- forest (31,61,43) text (237,247,234) hol (255,154,138) card (127,207,106,80) border (160,220,140,90)
- paper "Warm paper" (244,234,216) LIGHT, text (74,59,40) hol (192,57,43) card (201,138,58,70) border (190,165,120,200)
- gold "Black and gold" (10,10,10) text (243,234,210) hol (255,107,107) card (216,178,74,80) border (216,178,74,120)
  (each of the last 6 exists as `_glass` and `_solid`, sub α178)
- wall_glass / wall_solid: built from the wallpaper. Palette: scale wallpaper to 48×48, bucket colours (r>>5,g>>5,b>>5), weight 1+2×saturation; main = top bucket with HLS saturation ×1.15. `wall_theme_mode` auto|dark|light (auto: dark if luminance<0.55). Dark: base = shade(L clamp(l×0.62,0.12,0.24), S≤0.5), text white, hol (255,128,128), card = shade(0.62, s+0.1) α74, border α112. Light: base L clamp(0.80+l×0.14, 0.86, 0.93), text = shade(0.17), hol (192,57,43), card shade(0.48) α56, border α120.
**Accent** default `#F5B700`; default note colour `#4DD0E1`. Setting "Take the accent color from the wallpaper" (`accent_follow`: None = on only for wall_ themes): accent = most vivid of the next 7 buckets (≥3% of image, sat≥0.35, 0.15<L<0.9, RGB distance ≥90 from main; score sat×(1−|L−0.5|×0.8)); if none and main sat≥0.12 → main hue with sat clamp(s×1.3,0.65,0.95); grey wallpaper → keep chosen accent. Use lightness 0.62 on dark, 0.50 on light, sat clamp 0.55–0.95. Accent used for: today ring, big day number, month-start digits, next prayer, selected day, year view, tray dome, dialog focus line/checkmarks/sliders/primary button. NOT for: red days, note colours, default note colour, exports, edge line.
Wallpaper change: react at once to WM_SETTINGCHANGE (SPI_SETDESKWALLPAPER), wake from sleep, display change; plus a 3 s check of the wallpaper file mtime (for apps like Bing Wallpaper); if the image can't be read yet retry shortly; don't re-read a broken file on every paint.

### 2.3 Behaviour
- Drag by empty area (unless `locked`); click day = select (shows in card); double-click day = note dialog; click title = today; arrows or mouse wheel = month. Right-click (widget or tray) menu: Go to today, Settings…, Manage and search notes…, Weekly review…, Year view…, Date converter…, Days between dates…, Export (PDF / Excel)…, Quit.
- `always_on_bottom`: owner = desktop (Progman) so Win+D does not hide it; watchdog (400 ms) restores it without stealing focus; stays hidden only if hidden by hotkey. Off = always on top.
- Global hotkey (RegisterHotKey) default `Ctrl+Alt+C` show/hide; tell the user if taken.
- Start with Windows (HKCU Run key).
- Position: Top/Center/Bottom on Right/Left edge, or Custom (dragging switches to Custom; "Reset position" → last automatic). Always kept inside the visible screen area.
- **Auto-hide** at the edge: slides off nearest side edge with fade after `hide_delay` 0–5 s (default 1.0); time-based animation 16 ms frames, 0.34 s out / 0.42 s in; touching that edge brings it back; optional thin line at the edge. Stays while a dialog/menu/reminder popup is open.
- **Tile mode** (excludes auto-hide): small tile 96 px ("Large icons") or 256 px ("Extra large icons"). 96: month name 14px DemiBold (sub), day number 46px Bold accent, weekday 14px. 256: month 28px Bold, day 100px Bold accent, weekday 21px, line, then the other two calendars' dates (17px, 15px). Mouse rests 0.15 s (or click) → grows smoothly from the corner nearest the screen corner into the full calendar (0.30 s open, 0.26 s close; tile fades out first 45%, calendar fades in from 25%). Closes after the hide delay when the mouse leaves; stays open while a dialog/menu is open. Must not stick open: poll the real mouse button state (GetAsyncKeyState) and ignore when another program's window covers the pointer. Tile is draggable; own position (tile_x/y). Uses theme, roundness, opacity.
- Speed (old Surface Pro): cache each month's notes/holidays; draw the calendar once into a pixmap at device resolution, reuse it for hover/animation frames; glass made once per position; resize the window once per tile animation; timers 16 ms; idle checks calm (30 s tick).
- **Reminders**: check every 20 s; one popup window only (no balloon). Popup shows note + event date; buttons: Snooze 30 min (main), 1 hour, 3 hours, Tomorrow (09:00), custom N minutes/hours/days; Done; Not interested. Closing with X keeps it pending. Missed reminders show at next start. Reminder may be N days before (`roffset`).
- Tray icon (128 px, redrawn each minute): rounded square #1E2430 r26, amber #F2A33A finial, dome (half ellipse) teal #2BA7A0 (or wallpaper accent), cream #F4F1EA base bar, today's day number on the dome 34px Bold.

### 2.4 Dialogs (Windows 11 look)
Dialog theme `ui_theme` light (default)/dark/system (live). Rounded group cards radius 10, flat buttons radius 6, accent primary button & focus underline, dark title bar in dark mode (DwmSetWindowAttribute). Mouse wheel never changes combo/spin/slider unless focused (scroll the page instead).
**Note dialog**: list of the day's notes + editor: one text box (lines "- " = checklist), "Date of the note", colour, marking (none/dot/full; new notes get default `dot`), Repeat (kind, every N, weekdays, nth weekday, calendar, end never/date/count, birth year), reminder time + reminder date (one-time) or days before (repeating), Done tick, Not interested, Delete.
**Settings** groups and controls (defaults in brackets):
- Language and main calendar: Interface language [Persian]; Main calendar (big digits) [Solar].
- Appearance: Widget theme [Dark glass]; Wallpaper-colour theme Automatic/Always dark/Always light (only for wall themes); Dialog appearance [Light]; Accent color [#F5B700] + "Take the accent color from the wallpaper"; Default note color [#4DD0E1]; Glass darkness [55]; Background opacity [100]; Whole widget opacity [100, min 30]; Widget size [100%, 40–160]; Corner roundness [28, 0–30]; Auto-hide [off]; Full height [off]; Tile mode [off] + Tile size; edge line [on]; Hide after the mouse leaves [1.0 s]; Widget position + side + Reset; Show Solar/Gregorian/Islamic dates (small) [on]; Show prayer times [off], Also show Asr / Isha [off], Hanafi Asr [off], City [list; search by typing] or "Other place" (name, lat, lng, UTC offset; default Delhi 28.6139, 77.2090, +5.5), Calculation method [Tehran]; Default marking for new notes [Small dot]; Show today's date card [on]; Mark today [on]; Highlight days with notes [on].
- Behavior: Always on the desktop [on]; Lock position [off]; Show reminders [on]; Start with Windows [off]; Islamic date adjustment [0, ±2]; Show/hide shortcut [Ctrl+Alt+C] + Clear.
- Notes and sync: Choose data folder… / Default folder (folder sync via Syncthing etc.), Back up now, Manage notes…, Export…, Import….
- Phone sync (Wi-Fi): see Part 3.
**Other windows**: Manage notes (tabs active / not interested, search, edit, move, delete); Weekly review (done this week + overdue); Year view (12 mini months, click → jump); Date converter (3 calendars); Days between dates; Export: A4 PDF month page or whole year with event list (dome logo), styled Excel (openpyxl), .ics, Todoist/TickTick CSV, for this month/year or next 3/12 months.
**Prayer times** offline: standard astronomical formulas; sunrise/sunset 0.833°; methods (Fajr°, Maghrib°, Isha°): Tehran 17.7/4.5/14; Qom Leva 16/4/14; MWL 18/—/17; Karachi 18/—/18; ISNA 15/—/15; Umm al-Qura 18.5/—/90 min after Maghrib; Egypt 19.5/—/17.5 (— = Maghrib at sunset). Cities: ~32 Iranian (UTC+3.5, Tehran first) + ~50 Indian (UTC+5.5) + others.

---------------------------------------------------------------------------
## PART 3 — Wi-Fi sync (PC = server `app/phonesync.py`, phone = client)

Network: HTTP/1.1 on port **47331** (all IPv4 interfaces), answer only private ranges (10/8, 172.16/12, 192.168/16, 169.254/16) + 127.0.0.1. UDP beacon every 2 s to 255.255.255.255:**47332** and each subnet's .255: `MAWAQIT-SYNC-1|47331|<pc name>|<pc_id>` (pc_id = 16 random hex, saved). JSON UTF-8; errors `{"error":code}`. Use 403 (never 401) for auth errors.
- `GET /hello` → `{"app":"MAWAQIT-SYNC-1","proto":1,"name","pc_id","time":<PC epoch ms>,"pairing":bool}`.
- `POST /pair` `{"code","phone_id","phone_name"}` → 200 `{"key":<base64 32 random bytes>,"pc_id","name"}`; 403 `{"error":"wrong_code","left":n}`; 409 `not_pairing`. Code = 4 random digits per Pair window; window closes on success, after 5 wrong codes, or 3 min. Re-pairing same phone replaces its key. Store per phone: id, name, key, last.
- `POST /sync`, headers `X-Phone`, `X-Time` (phone's estimate of PC clock). Body `{"n":b64 12-byte nonce,"c":b64 AES-256-GCM ciphertext||16-byte tag}`, AAD `req|<phone_id>|<X-Time>`. Plaintext `{"notes":{whole notes.json},"last_sync":ms,"phone_name"}`.
  Server: unknown phone → 403 unknown_phone; |X-Time−now|>120000 → 409 `{"error":"clock","time"}` (phone re-reads /hello, retries once); decrypt fail → 403 bad_key; save safety copy (keep 20); `merged = merge(pc, phone, last_sync, make_conflicts=True)`; save, redraw, reschedule reminders; reply envelope (new nonce, AAD `resp|<phone_id>|<X-Time>`) with `{"notes":merged,"time":now,"summary":{"added","changed","deleted","conflicts"}}`.
  Phone: `merge(phone_now, response, make_conflicts=False)`, save, `last_sync = time`.
Crypto: use `cryptography` if installed, else bundled pure-Python AES-GCM.
Windows UI (Settings > Phone sync): "Sync notes with the phone app over Wi-Fi" checkbox; PC address shown; "Pair a phone…" window with big 4-digit code + 3-min countdown; paired phones list with last sync ("5 min ago") + Remove; "Allow through Windows Firewall" (UAC netsh rule: port 47331, local subnet, any profile; remove old block rules for Roznegar.exe). Test mode: `python -m app.phonesync --data <folder> --code 1234`.

---------------------------------------------------------------------------
## PART 4 — Android app (Kotlin, Compose)

Core (`ir.mawaqit.core`): Jalali, Hijri, Holidays, CalView, Repeat, Notes (store + edit rules of 1.5), Merge, Json (org.json, keep unknown keys), SyncClient (HttpURLConnection, `Cipher("AES/GCM/NoPadding")` 128-bit tag), Strings (`L.fa`, `L.tr`, `L.digits`). Must give identical results to Part 1.
Look: Material3; primary Teal `#2BA7A0`, secondary Amber `#F2A33A`, red days `#E5484D`; light background `#F4F1EA`, surface white; dark scheme follows system; RTL when fa. Note colour palette: default, #E5484D, #F2A33A, #46B96B, #2BA7A0, #4C8DF6 (default note colour), #8E6BE8, #E26BA7.
Screens:
- **Main**: top bar "Roznegar" + sync chip (status; tap = sync now / set up); today card (selected day, three dates, relative days, holiday); month grid with arrows (same marking rules as Windows: full border/tint, up to 3 dots, past faded, Friday/holiday red, today ring); filter chips **Month** / **Upcoming** (next 30 days, countdowns, "turns N"); FAB + (teal). Tap day = select, double-tap = new note. Pull-down = sync.
- **Note editor**: text (lines "- " = checklist), date, colour swatches, "Mark the day in the calendar" (none/dot/border), Repeat (none/days/weeks/months/years, every N; rules made on the PC like nth weekday/end shown as "Custom (from PC)" and kept), reminder time, Skip only this day, Not interested anymore (all), Delete (confirm), "Last edited on the PC/phone".
- **Settings**: Language, Main calendar, Islamic adjustment, Default marking for new notes [dot], Reminders (show on this phone; allow notifications; exact-alarm settings), Morning summary time (Off / HH:MM: one quiet notification with today's notes + holiday), Sync with Windows (Set up Wi-Fi sync / Sync now / Stop syncing; or shared folder via SAF "Choose folder…").
- **Sync screen**: steps "1. same Wi-Fi 2. On the PC: Settings › Phone sync › Pair a phone 3. Find my PC + 4-digit code"; Find my PC (last good address → beacon listen 6 s with multicast lock → "Type the PC's address instead"); Pair; status, Last synced; errors: wrong code (tries left), not pairing, PC didn't answer (check firewall), "This phone was removed on the PC. Pair again." on 403; "Notes that need a look" = conflict copies with Keep current / Keep other; Battery settings hint; Remove pairing.
- Sync triggers: app open/resume, 5 s after any change, every 15 min on Wi-Fi (WorkManager unique periodic), Sync now / pull-down. Cleartext HTTP allowed for local addresses (network_security_config).
- **Reminders**: exact alarms (AlarmManager), notification actions Done / Snooze 30 min / Dismiss; reschedule on boot, update, time/zone/date change. Fire from the phone's own copy.
- **Home-screen widget** 4×4 resizable: background `#D91E2430` radius 22dp, header ‹ title › (white, 18sp bold), grid drawn as bitmap (red `#FF6B6B`, dim `#AAB4C3`, today/accent `#F2A33A`, note dots). Arrows change month, title → this month, grid tap opens app; refresh hourly and on change.
- Permissions: POST_NOTIFICATIONS, RECEIVE_BOOT_COMPLETED, USE_EXACT_ALARM (+SCHEDULE_EXACT_ALARM ≤32), INTERNET, ACCESS_NETWORK_STATE, ACCESS_WIFI_STATE, CHANGE_WIFI_MULTICAST_STATE.
- Sign every build with one fixed keystore (`app/mawaqit.jks`) so updates install over each other.

---------------------------------------------------------------------------
## PART 5 — Acceptance tests (give to the AI after the code exists)

Write unit tests (pytest + JUnit) for:
- Jalali: 2026-03-21 = 1405/1/1; 2025-03-21 = 1404/1/1; round-trip every day 1950–2100.
- Hijri: 2026-03-21 = 1447/10/1 (Eid al-Fitr, red); 2026-06-16 = 1448/1/1; Ashura 1448 = 2026-06-25.
- Repeat: monthly on 31 → last day in short months; Esfand 30 in non-leap year → 29; every 2nd Thursday; last Friday; end after 3 times.
- Merge vectors (A, B, last_sync, make_conflicts → expected):
  1 only-one-side notes copied; 2 newer `updated` wins content; 3 equal stamps → A; 4 `+03:30` vs `Z` stamps compared as instants; 5 tick on phone + text edit on PC → both kept; 6 newer untick beats older tick; 7 legacy days (no day_updated) → union, ack wins; 8 equal day stamps, both snoozed → winner's snooze; 9 delete after edit → dropped; 10 edit after delete → kept; 11 tombstones union by max, purged after 180 days; 12 both changed text since last_sync → conflict copy `id-c<ms>`; 13 no conflict when last_sync=0; 14 none when only one side changed; 15 none when content equal; 16 none when make_conflicts=false; 17 conflict copy id already deleted → skipped; 18 unknown keys kept; 19 bad notes skipped.
- Sync end-to-end: pair (wrong code → left 4…), sync both ways, clock error retry, removed phone → 403.

Optional later (to-do, not built yet): in Windows Settings, when a click on a setting takes time, show a small round loading spinner so the user knows to wait.

---------------------------------------------------------------------------
## PART 6 — What 1.2 added (both apps unless marked)

**Name and look.** App name Mawaqit / مواقیت everywhere (window titles, tray, menus, exports, notifications). Version in `app/__init__.py` (`__version__`) and Android `versionName`; About shows version, "Official Islamic dates up to <date>", data folder. Icon from the logo (navy `#1A3A52`, gold `#D6BA78`, teal `#2BA89C`, cream `#F7EED6`). New default theme **mawaqit** built from these colours. Theme order: Mawaqit (default), Wallpaper colour (glass), Wallpaper colour (solid), Light glass, Dark glass, then the rest. Existing users keep their chosen theme.
**Windows installer.** Inno Setup, per user (`{localappdata}\Programs\Mawaqit`, no admin), fixed AppId so a new version upgrades in place; closes the running app first; removes the old Run values "Roznegar"/"IranCalendarWidget"; never touches `%APPDATA%\Mawaqit` (notes stay on uninstall). Firewall rule "Mawaqit phone sync" replaces "Roznegar phone sync". CI test `tests/installer_check.py`: fresh install migrates Roznegar data, upgrade while running keeps notes, uninstall keeps notes.
**Windows settings spinner** (`app/spinner.py`): a 64 px round spinner shows at once over the Settings window when a setting that re-draws the widget is applied; stays ≥0.35 s and 0.3 s after the work.
**Official Islamic table** extended through 1406 SH (month starts 1448/11 = 2027-04-08 … 1449/10 = 2028-02-27; last covered day 2028-03-26). Reminders (offline, `hijri_notice`): ~30 days before the table ends and after it ends ("Islamic dates may be off by a day…", buttons Adjust now / Remind me in a week / Not this year); every autumn from 1 Aban ("Next year's official calendar is usually out…", Remind me in a week / Done for this year), skipped when the table already covers next year. Settings shows "Official Islamic dates up to <date>".
**Android parity (now like Windows):**
- Note editor: date picker in Solar/Islamic/Gregorian (one month-grid picker, `CalDatePicker`); reminder day for one-time notes or "N days before each occurrence" (0–30) for repeating notes (`roffset`, the reminder rings on occurrence − roffset); repeat kinds none/days/weeks/months/years/nth weekday (first…fourth/last), calendar choice for months/years/nth (no Islamic for nth); end never / on date / after N times; birth/start year (`origin`) for yearly notes; "Summary: …" line; official holiday line; full colour picker; "Not interested anymore" asks Only this one (skip) / All future ones (drop); delete warns that all occurrences go.
- Reminders: actions Done / Snooze… (30 min, 1 h, 3 h, tomorrow 09:00, custom minutes/hours/days in a small window) / Not interested anymore; swipe-away = dismiss; shows the event's own date when it differs.
- Manage notes: search, Active / Not interested tabs, restore, edit, delete. Backup now, Export/Import JSON, daily dated backups (keep 10).
- Main screen: header with big day badge + weekday + the three dates + today's occasion; prayer-times card (next prayer highlighted, time left, progress bar); month grid; Today chip beside the arrows when away; list of the month's notes and holidays with countdowns.
- Tools: weekly review, year view (tap month → calendar), date converter (+ Show on calendar), days between, export PDF month/year page, Excel (.xlsx), .ics, Todoist/TickTick CSV (share sheet).
- Prayer times (`core/Prayer.kt`, same as `prayer.py`): 100 cities (incl. ~50 Indian) with search, custom lat/lng/UTC offset, or **My location (GPS)** — LocationManager, offline, refreshed when the app opens; methods Tehran, Qom (Leva), MWL, Karachi, ISNA, Umm al-Qura, Egypt; Hanafi Asr; choose shown times; adhan notifications per prayer (one exact alarm for the next).
- Appearance: the 13 themes (see Theme.kt), Light/Dark/Follow system, accent colour (picker or from wallpaper on Android 12+), default note colour, show/hide each small calendar, mark-days master switch, mark-today switch.
- Widgets: Month calendar (theme, opacity, corner radius, small calendars switchable); Clock + prayer times (Baad-e Saba style: date line — tap cycles Solar → Islamic → Gregorian per widget —, TextClock, countdown Chronometer + progress bar to the next prayer, row of times with the next highlighted, today's occasion); slim prayer-times bar. Settings: widget theme, opacity, corner roundness, text size.
**Internal ids (1.2, fresh start).** Android applicationId and Kotlin package `ir.mawaqit` (a new app beside the old Roznegar; notes come over by pairing with the PC), keystore `app/mawaqit.jks` alias `mawaqit`, prefs file `mawaqit`; Wi-Fi sync magic word `MAWAQIT-SYNC-1` (old Roznegar phones/PCs do not pair with Mawaqit); .ics UIDs `…@mawaqit`.
**Release.** One Windows installer `Mawaqit-Setup-1.2.0.exe` and one APK `Mawaqit-1.2.0.apk` (signed with `app/mawaqit.jks`), plus English and Persian how-to guides. CI of each repo publishes its build and a source zip to the `ci-output` branch.

---------------------------------------------------------------------------
## PART 7 — What 1.3 changed (redesign in the style of a reference video)

**Icon.** New square icon (navy/teal/gold arch with sun, calendar, crescent, mosque, paisley), no rounded corners. Sources in `/branding` (1024/512 PNG, .ico); Windows `assets/icon.png|.ico`; Android launcher PNGs + adaptive foreground (the square art centred, edges extended), `drawable-nodpi/logo.png`.
**Windows.** Today card: a round gold-ringed badge with the day number and month name in the middle; weekday (bold) + main month-year (+ "in N days"/holiday) on the reading-start side; the two other calendars' dates on the other side. Settings window = a short list of sub-pages (Language and calendar · Appearance · Widget position and behaviour · Prayer times · Notes and backup · Phone sync); each page has an icon-only back arrow (points right in Persian) and the page title; `SettingsDialog.show_page(key)`; "Islamic date adjustment" opens the calendar page.
**Android main screen.** Navy header (gold text) with logo, name, sync icon (status dot) and gear; day badge row (weekday + Islamic | round badge with crescent + day number | month-year + Gregorian); month row: Today icon (only when away, never overlays), chevron previous (start side) / title (tap = Go to date) / chevron next (end side); full weekday names; circle day cells (today filled gold, selected ringed); swipe changes month. Below on a rounded sheet: "Events and notes of the day" card with + button, prayer card (one row of times, next highlighted, no countdown, expandable sun-path arc), 2-column tool tiles (Upcoming, Go to date, Weekly review, Year view, Date converter, Days between, Export, Manage notes, Wi-Fi sync, About), then the month's events. A compact week strip sticks to the top when scrolled. All icons are vector line icons; back buttons are icon-only (auto-mirrored).
**Android settings.** List of sub-pages (Language and calendar, Appearance, Prayer times and adhan, Reminders and notifications, Notes and backup, Sync with Windows, About). Choices with more than 3 options are dropdowns (theme, accent, method, place, Hijri adjust, summary time; multi-select dropdowns for shown times and adhan alerts); 2–3 options are segmented buttons. Reminders page: notification health (permission, app notifications, channel, exact alarms, battery optimisation) with Fix buttons and "Send a test notification".
**Android reliability.** Reminders: exact alarms plus a WorkManager safety net every 15 min; adhan alerts fire up to 20 min late (de-duplicated); rescheduled when notification permission is granted. Wi-Fi sync 2 s after any local change and every 40 s while the app is open.
**Android note editor.** One text box; a checklist button turns the current line into "☐ item" and Enter continues the list (`core/ChecklistEdit.kt`); saved as text + items as before.
**Android widgets.** No settings in the app: each widget has its own configure screen (on add, by the ⚙ on the widget, or long-press → Settings): theme, opacity, corner roundness, text size, clock digits Persian/English (clock widget), small dates on/off (month widget); live preview. No time-left countdown. Month widget centres the day number when no small dates are shown. Persian clock = TextView updated by a once-a-minute alarm.
**Version** 1.3.0 (Android versionCode 2).
**1.3.1–1.3.2.** Android reminders use alarm-clock alarms and catch up when the app opens; dark themes never draw black text (Windows: Fusion style + full palette); Windows settings list in the Android style (icon rows in cards, About). **Official occasions** (1.3.2): besides the red public holidays, each day shows the official Iranian calendar's other occasions (≈416: solar, lunar, international; e.g. 27 Azar = روز وحدت حوزه و دانشگاه …). Data `data/iran-occasions.json` (from github.com/persian-calendar/events, CC0) → `tools|scripts/gen_occasions.py` → `app/occasions_data.py` / `core/OccasionsData.kt`; rules: simple dates, nth/last weekday of a month (0 = Saturday, offset −1 = the eve), end of a lunar month; a lunar "30th" falls on the 29th in a 29-day month. Windows: a box under the month grid for the selected day (its height fits the month's busiest day, so the grid never moves) + the note dialog; Android: the "Events and notes of the day" card + the prayer widget line. Switch "Show the day's occasions" (on). Titles are Persian only. Android versionCode 4.

## PART 8 — What 1.4 changed (the gold "Mawaqit" design, from Altaf's pictures)
**Look.** Navy/teal with gold ornaments: an 8-point-star girih lattice (faint, fading), a round gold medallion with a thin crescent and star holding the day number, gold-ringed round month arrows with lattice bands to both sides, weekday letters in gold (Friday red), no row lines, today = a gold gradient disc, the selected day = a gold ring, holidays = a faint red disc, small dates as "a - b" with the Islamic one in the second colour (teal), cards with a thin gold frame and lattice in two corners, gold fading dividers, prayer times as chips with a small sun/moon (next one filled teal, gold frame). Colours: light = bg FBF7EF, text 1C3550, sub 7D6E58, gold AE8A3E, teal 2A8C8C, red D04848; dark = bg 0B2232, card 14384C, text F3EBD8, sub A3B5BF, gold D8B562, teal 2FA59B, red F07B6C. Drawing helpers: Windows `app/ornament.py`, Android `Art.kt`.
**Windows.** Three new themes first in the list: `royal_wall` (the default: the gold design in the wallpaper's colours — background a shade of the wallpaper's main colour, dark or light by the wallpaper's brightness or as chosen with the existing "wallpaper-colour theme" mode, ornaments stay gold, teal = the wallpaper's accent), `royal_light`, `royal_dark`. The old default is renamed "Mawaqit plain"; all old themes stay. Settings saved by an older version switch once to `royal_wall` (flag `design14`).
**Android (versionCode 5).** Theme `royal` is the default, its light version, with one switch "dark version" in Settings › Appearance (pref `royal_dark`); old themes kept. Note editor redesigned (one text box with a checklist chip, colour circles, quick repeat chips, gold save button). Five widgets, each one bitmap drawn in code with transparent tap areas on top: month calendar, calendar + today card, prayer times + digital clock, + analog clock, + no clock. Widgets are dark by default; each widget's own settings (gear on the widget) have the light switch, other themes, opacity, corners, occasions on/off, countdown, digits, small dates; tapping elsewhere opens the app; the widget picker shows real preview pictures (`res/drawable-nodpi/wprev_*.png`, rendered by the Robolectric test `WidgetShots`).

## PART 9 — What 1.5 changed (Altaf 2026-12-22)
**Themes.** Exactly three themes, each with a light and a dark version, the same colours in both apps: **Yaqut** (rose/navy, the DEFAULT; light bg FBF4EF, text 1F2A44, rose B8735F, ornament D9A592; dark bg 0E1A2E, text F4EAE4, rose E2A48E, teal 4FA9A0), **Firouzeh** (the 1.4 teal/gold design) and **Minimal** (plain; light bg F6F4EF, accent C07A4E; dark bg 151B23, accent D89A6A). Every other theme key from an older settings file becomes Yaqut (flag `design15` on Windows, `design15` pref on Android). The accent colour is the theme's own unless one is chosen.
**Light/dark.** Automatic by default: light from sunrise to sunset at the prayer-times place, dark after sunset (Windows `theme_mode` auto|light|dark; Android `theme_auto`/`theme_dark`). A moon/sun button on the home card (Windows: on the today card; Android: top bar) switches to the other version and turns automatic off. Windows dialogs follow the widget by default (`ui_theme` = widget).
**First run.** Asked once (also after updating): the place (city list or coordinates) and the prayer-time method, with *Leva Research Institute, Qom* preselected (Windows `app/firstrun.py`, flag `setup15`; Android `Setup.kt`). Default method is `qom`. Default prayer times shown: Subh, Tulu, Zohr, Ghurub, Maghrib, Nime-shab (Islamic midnight = half way from sunset to the next Fajr for the Tehran/Qom methods, else to the next sunrise); every time can be switched on/off (`prayer_shown`).
**Indian festivals.** Bundled offline list (Windows `app/indian.py`, Android `core/IndianFestivals.kt`, same data): fixed days + the Government of India 2026/2027 holiday lists; a switch in Settings, OFF by default. Add each next year's list.
**Reminders.** Choosing a reminder asks for the date first (today by default), then the time.
**Sync between any number of devices.** PROTOCOL.md section 5. A phone keeps a list of PCs (each with its own key and last_sync); a PC can also pair with other PCs as a client (`app/pcsync.py`, Settings › Sync › "Pair with another PC…"; the other PC shows its code with "Pair a phone…"). One round syncs with every paired PC, with a second pass when two or more answered. Test: `tests/test_pcsync.py`.
**Android widgets.** Five widgets drawn from Altaf's own art per theme and light/dark (cleaned base pictures + anchors in `assets/wb`, made by `tools/widget-bases/*.py`), live text drawn on top, the whole widget scrolls, events and today's notes listed under it, tap areas for the date (cycles calendars), city (place settings), moon (light/dark), gear (widget settings), clock (alarm app). Settings › Widgets lists all five; ones not on the home screen are greyed out.
