# Mawaqit (مواقیت) - desktop calendar widget for Windows 10/11

Formerly **Roznegar (روزنگار)**. Version 1.2.0.

## Install (normal users)
Run `Mawaqit-Setup-1.2.0.exe`. No admin rights are needed; it installs into `%LOCALAPPDATA%\Programs\Mawaqit` and adds a
Start-menu entry. A newer setup installs over the older one and keeps your notes and settings. On the first start, the
notes and settings of an older Roznegar are copied over automatically (the old `%APPDATA%\Roznegar` folder is left as a
backup). After that the old portable Roznegar folder can be deleted.

A desktop widget with the dome icon. It shows today's date in three calendars (solar, Gregorian, Islamic), a month
calendar with Fridays and official Iranian holidays in red, per-day notes and reminders, a weekly review, a prayer-times strip, and PDF/Excel export.
The interface can be **Persian or English**, and you choose which calendar is the main one.

## Run it
You need Python 3.14 or 3.15 (64-bit Windows) from python.org (the `py` command is used by the scripts).

**Option A - build an .exe (recommended)**
1. Double-click `build.bat`. If the `wheels` folder is next to it, everything installs **offline**.
2. Your app is in `dist\Mawaqit\Mawaqit.exe`. (The CI also wraps it into the installer with `installer\Mawaqit.iss`.)
3. `build.bat` prefers Python 3.15. To use 3.14 instead, change `py -3.15` to `py -3.14` in the first lines.

**Option B - run from source:** after `build.bat` created `.venv`, double-click `run.bat`.

Your notes and settings from the older "IranCalendarWidget" version are copied automatically on the first start.

## Using it
- **Drag** the widget by an empty area; click a day to add notes; click the month title to jump to today;
  arrows change the month, the mouse wheel scrolls to the events hidden below. **Right-click** (widget or tray icon) for the menu.
- **Settings -> Language and main calendar:** Persian / English, and solar / Gregorian / Islamic as the main calendar.
  The big digits, month grid and title follow the main calendar; the other two are the small dates.
  In English the whole layout runs left-to-right.
- **Opacity:** one slider for the background only (text stays sharp), one for the whole widget (minimum 30%).
- **Notes**
  - **Highlighting is per note:** each note chooses how its day is marked in the calendar: no mark (only listed under
    the calendar), a small colored dot, or the full border and color. New notes get the default you set in Settings
    (small dot); a master switch in Settings turns all marking off.
  - Days that have already passed keep their marking but faded, so upcoming days stand out.
  - Colors per note, optional checklist (the note is done when every item is ticked), a tick for "done",
    and "Not interested anymore" (moves the note to its own tab, restorable). For repeating notes you can choose
    "only this one" or "all future ones".
  - **Repeat:** every N days / weeks (choose weekdays, e.g. Sat + Wed, or every second Thursday) / months / years,
    using the solar, Gregorian or Islamic calendar; or "first Friday / last Thursday of the month". End: never, on a
    date, or after N times. Monthly notes: pick the day, e.g. the 29th of every Islamic month (one button). If a month is too short for the day (31st, Esfand 30...), the last day of the month is used.
  - **Yearly notes with a birth/start year** show the age ("turns 30").
  - The list under the calendar shows countdowns ("in 12 days"). Done notes are crossed out.
  - **Search** all notes in "Manage notes".
- **Reminders:** give a note a time; a pop-up and a tray notification appear (the widget must be running; reminders
  missed while it was closed appear at the next start). Snooze: 30 minutes by default, quick buttons 1 hour, 3 hours,
  tomorrow (09:00), or a custom amount of minutes/hours/days. You can also mark it done or not interested.
- **Tools** (right-click): year view (click a month to jump there), date converter between the three calendars,
  days between two dates.
- **Shortcut:** Ctrl+Alt+C shows/hides the widget (change it in Settings; you are told if another program uses it).
- **Sync and backup:** Settings -> Notes and sync -> "Choose data folder". Pick a folder that a sync service keeps
  in sync between your computers (Dropbox / Google Drive may be blocked in Iran; Syncthing or any reachable synced
  folder works). Notes are merged by ID (newest edit wins, deletions are remembered). A dated backup is made once per
  day and the last 10 are kept in the `backups` folder. Position and other settings stay per computer.

## Data accuracy
- Solar dates: standard arithmetic, checked against an independent library for 50 years.
- Islamic dates and holidays for the Iranian year **1405** (21 Mar 2026 - 20 Mar 2027) follow the published official
  calendar. After that they are calculated and can be off by a day; use "Islamic date adjustment" in Settings.

## Where is my data?
`%APPDATA%\Mawaqit\` -> `settings.json` and `notes.json` (or the data folder you chose for the notes).

## Notes
- "Always on desktop" keeps the widget behind other windows, so Win+D may hide it; switch it off in Settings to keep it on top.
- Font: Vazirmatn (SIL Open Font License, see `fonts\OFL.txt`).
- Tests (optional): `python tests\test_core.py`, `test_ui_smoke.py`, `test_tile.py`, `test_speed.py`, `test_accent.py`, `test_hover.py`, `test_wallpaper.py`, `test_phonesync.py`, `test_sync_ui.py` (all in `tests\`).

## Project layout
`main.py` - `app\` (jalali, hijri, holidays, repeat, notes, calview, widget, dialogs, tools, reminder, hotkey, controller, i18n, sysevents)
- `fonts\` - `assets\` - `tests\`

## New in this version
- **Weekly review** (right-click menu): what you finished this week and what is overdue.
- **Prayer-times strip** (Settings > Appearance): choose a city; times are calculated offline and may differ 1-3 minutes from official calendars.
- **Export** (right-click menu > Export): a printable A4 PDF month page (or whole year) with a list of events and notes, or a styled Excel workbook (needs openpyxl; included in `wheels/`).
- **Checklist shortcut**: a single checklist item can be typed straight in the note text with a leading "- ".
- The wallpaper changer was removed (the widget still reads the current wallpaper only for the frosted-glass look).

## Latest changes
- Gregorian as main calendar: weeks start on Monday, headings are English initials (M T W T F S S), Sunday is red. Also applied to the year view and exports.
- Click a day to show it in the top card (relative days and holiday included); double-click it to open the note dialog. Click the month title to return to today.
- The widget comes back by itself after "Show desktop" (Win+D); it stays hidden only if you hide it with the hotkey.
- Prayer times: choose the calculation method (Tehran University, Qom Leva, MWL, Karachi, ISNA, Umm al-Qura, Egypt) and a city from a list that now includes about 50 Indian cities and other places (type in the box to search). For any other place choose "Other place" and enter name, latitude, longitude and UTC offset.
- Settings: choose which of the other two calendars' small dates are shown (hide both to use a single calendar). Prayer strip can also show Asr and Isha (off by default). Asr always follows the Jafari rule.
- Show desktop (Win+D): the widget window is now owned by the desktop window, which keeps it visible; a watchdog still restores it if Windows hides it.
- Mouse wheel no longer changes dropdowns, spin boxes or sliders by accident; it scrolls the window (spin boxes and sliders react only after being clicked).

- Windows 11 style: new app/style.py gives all dialogs rounded cards, flat buttons, accent focus lines and a dark title bar in dark themes. The today card always shows all three dates for the selected day.
- New settings (Appearance): "Square corners" and "Full height" (top of the screen down to the taskbar, more event lines shown). The widget is now always kept inside the visible screen area, also after size/scale changes.
- Dialog appearance (Settings): Light (default), Dark, or Follow system (switches live with Windows light/dark mode). Independent of the widget theme.
- Single note box: lines starting with "- " are the checklist (no separate checklist box). Bigger text area.
- Export now also writes .ics (calendar apps) and Todoist / TickTick CSV files, from today for 3 or 12 months or for a month/year.
- Auto-hide at the screen edge (Settings): the widget slides off the nearest side edge; touching that edge brings it back.
- Faster saving/redraw: the blurred wallpaper is made once and reused. Main calendar digits are centered when the other dates are off. Wheel can no longer change the date adjustment spin box.

## Auto-hide, positions (new)
- Slide in/out is time-based (smooth on any PC) with a fade; hide delay is a 0-5 s setting.
- Settings > Widget position: Top / Center / Bottom on the Right or Left edge, or Custom. Dragging the widget switches to Custom; "Reset position" returns to the last automatic position.
- "Show a thin line at the screen edge while hidden" can be turned off; moving the mouse to that edge always brings the widget back.

## 1.6: new look
- Five themes: Firouzeh (default), Yaqut, Minimal, Wallpaper colour glass and Wallpaper colour simple. Each has a light and a
  dark version; by default they switch at sunrise and sunset. (Older theme names further down no longer exist.)
- Settings, notes, the right-click menu and all other windows follow the theme and can be minimized, maximized and resized.
- Phone pairing with a QR code: Settings > Sync > Pair a phone.

## 1.6.1
- The calendar never gets taller than the screen: all events are listed and the mouse wheel (or the slim scroll bar) scrolls
  to the hidden ones. The wheel no longer changes the month.

## Notes, reminders, themes (new)
- The note dialog has a "Date of the note" field: set it for a new note or change it for an existing one (for a repeating note it is the start of the series).
- Reminders can be on another date: pick the reminder date for a one-time note, or "days before" for a repeating note. The reminder window shows the event's own date.
- Only one reminder window opens (the Windows notification balloon is gone).
- Six new themes, each as glass and solid: Midnight blue, Turquoise, Sunset rose, Forest green, Warm paper, Black and gold.
- Settings: "Corner roundness" slider (0 = square) and the widget size now goes down to 40% (below 55% only the main calendar's dates are shown).
- Two themes take their colour from the desktop wallpaper: "Wallpaper colour (glass)" and "Wallpaper colour (solid)". They use the wallpaper's most common colour and follow it when the wallpaper changes; "Wallpaper-colour theme" in settings chooses Automatic / Always dark / Always light.

## Tile mode, instant wallpaper theme (new)
- **Tile mode** (Settings > Appearance, checkbox): the widget becomes a small tile on the desktop.
  - Size: **Large icons** (96 px, like Explorer's large icons) or **Extra large icons** (256 px). At 96 px the tile shows the day number,
    month name and weekday; at 256 px it also shows the other two calendars' dates, as on today's card.
  - Opening: after the mouse rests on the tile for 0.15 s it grows smoothly into the full calendar from the same corner
    (the corner nearest to the screen corner). A click on the tile opens it at once.
  - Using it: the full calendar works normally while open. It closes back to the tile after the "Hide after the mouse leaves"
    delay, and stays open while a dialog (or a menu) is open. You can drag the tile (or the open calendar) to move it.
  - Look: it uses your theme, corner roundness and opacity. Position (top / center / bottom, left / right) applies to the tile.
  - Auto-hide and tile mode exclude each other: turning one on switches the other off.
- **Wallpaper-colour theme:** it now updates at once when the wallpaper changes (Windows tells the app), and again after the PC
  wakes up from sleep (also when the display settings change). A 2-second check remains as a safety net.

## Accent colour follows the wallpaper (new)
- Settings > Appearance: **"Take the accent color from the wallpaper"**. It has its own switch, so it works with any theme;
  until you touch it, it is on for the two wallpaper themes and off for the others.
- The accent is the most vivid of the wallpaper's other main colours that differs clearly from the background shade; with a
  one-colour wallpaper it is a brighter, more vivid version of that hue (a grey wallpaper keeps your chosen accent). Its
  lightness is adjusted so it stays readable on light and dark backgrounds.
- It is used for today's ring, the big day number, month starts, the next-prayer outline, the selected-day ring, the year view,
  the tray icon's dome, and the Settings / note windows (focus underline, checkmarks, sliders, main button).
- Not changed: red for Fridays and holidays, colours of individual notes, the default note colour, PDF / Excel exports, the thin
  hidden-calendar line. Tests: `python tests\test_accent.py`.

## Faster drawing, Today button (new)
- **Today button:** a small "Today" button appears beside the month arrow whenever another month is shown or another day is
  selected; one click goes back to today and the button disappears. With a long month title it shrinks to a round arrow.
  (Clicking the month title still does the same.)
- **Speed:** each month's notes and holidays are worked out once (not on every repaint); the calendar is drawn once into a
  picture that hover and animation frames reuse; the wallpaper file is read only when it changes; the glass background is
  made at the screen's real resolution once instead of being enlarged on every repaint; during the tile animation the
  window is resized once instead of on every frame; animation timers run at 16 ms; background checks are calmer
  (wallpaper fallback check every 30 s, auto-hide check only while auto-hide is on). Tests: `python tests\test_speed.py`.


## Phone sync over Wi-Fi (new)
- **Settings > Phone sync (Wi-Fi):** tick "Sync notes with the phone app over Wi-Fi". The PC then waits for the Mawaqit (Roznegar) phone
  app on your home Wi-Fi (port 47331, and a small "I am here" signal every 2 seconds so the phone finds it). Nothing goes
  to the internet and no account is needed; everything sent is encrypted with a key that only the paired phone has.
- **Pair a phone…** shows a 4-digit code for 3 minutes. In the phone app tap "Pair with PC", choose this PC (or type the
  address shown) and enter the code. Paired phones are listed with their last sync time; "Remove" stops a phone.
- **Windows Firewall:** the first time, Windows asks whether Mawaqit may use the network: tick both private and public
  and click Allow. If you clicked Cancel, or the phone cannot connect, press **Allow through Windows Firewall** (Windows asks
  for permission once). It only opens port 47331 to your own local network.
- **What is synced:** all notes, checklists, done ticks, skipped days, snoozes and deletions, in both directions. A tick on
  the phone and a text edit on the PC are both kept. If the same note's text was changed on both sides since the last sync,
  both versions are kept and the extra one is marked as a conflict copy.
- **Safety copies:** before a sync changes anything, a copy of notes.json goes to `sync-backups` beside it (last 20 kept).
- notes.json is now version 3 (new: `day_updated`, stamps in UTC). Older versions of the app can still read it.
- For testing without the widget: `python -m app.phonesync --data <folder> --code 1234`.

## Fixes in this version
- Tile mode: the calendar no longer stays open when a mouse press never got its release (for example a popup took the
  mouse), or while the pointer sits over another program's window that covers the calendar's area.
- Auto-hide: a waiting reminder pop-up no longer keeps the widget from sliding away (as in tile mode).
- Wallpaper-colour theme: wallpaper apps that change the picture silently (e.g. Bing Wallpaper) are noticed within
  3 seconds again (was 30); if the new picture is still being saved, it is read again a moment later instead of keeping
  the old colours; a wallpaper file that cannot be read is no longer re-read on every repaint.
- Includes the earlier "tile does not close after the mouse leaves" fix (stuck drag after a plain click, reminder pop-ups).
