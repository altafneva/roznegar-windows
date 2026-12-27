# Mawaqit (formerly Roznegar) rebuild kit — start here

This zip holds the complete, finished source of both apps, so nothing has to be written from zero.
- `windows/`: Windows widget (Python + PySide6). version 1.2.
- `android/`: Android app (Kotlin + Compose). version 1.2.
- `sync/`: the sync protocol both apps follow (`PROTOCOL.md`), the reference merge (`merge_ref.py`), a reference PC server (`ref_server.py`) and 19 test cases (`vectors/`).
- `REBUILD-PROMPT.md`: a short description of everything (Part 0 = summary, Parts 1–5 = details).

## 1. Build without any AI
**Windows:** install Python 3.14 or newer (64-bit, python.org, tick "Add to PATH"). Double-click `windows\build.bat`
(it needs internet once to download PySide6, PyInstaller and openpyxl). The app is in `windows\dist\Mawaqit\Mawaqit.exe`.
For the installer, install Inno Setup 6 and compile `windows\installer\Mawaqit.iss`. Your notes stay in `%APPDATA%\Mawaqit\`.
**Android:** install Android Studio, open the `android` folder, wait for Gradle, then Build › Build APK(s).
The APK is in `android/app/build/outputs/apk/debug/`. It is signed with `app/mawaqit.jks` (password `android`),
so every later Mawaqit APK installs over it and keeps the notes. Keep that file.
**Or GitHub, with no PC setup:** put each folder in its own GitHub repository. The workflows in `.github/workflows/`
test and build the `.exe` and the APK by themselves (Actions tab › the run › Artifacts).

## 2. Ask a free AI for a change (few tokens)
Never send the whole zip. Send only:
1. **Part 0** of `REBUILD-PROMPT.md` (the summary, about 400 tokens).
2. One line saying what you want.
3. Only the file(s) that change, from the map below (plus the matching Part if the change is large).
Say: "Change only what is needed. Return the whole changed file." Then replace the file and build again.
If the AI says it needs another file, send just that one.

## 3. File map (which file to send)
**Windows (`windows/`)**
| File | What it does |
| --- | --- |
| main.py | start, fonts, single-instance lock |
| app/widget.py | the widget: layout, drawing, glass, tile mode, auto-hide, mouse (biggest file) |
| app/dialogs.py | note dialog, notes manager, Settings window, Pair-a-phone window |
| app/settings.py | every setting and its default |
| app/themes.py | the five themes (light and dark), wallpaper colours, accent from wallpaper |
| app/look.py | painted parts of the windows: headers, cards, switches, chips, theme picker, menu |
| app/style.py | Windows 11 look of dialogs |
| app/controller.py | tray icon and menu, reminders timer, hotkey, autostart, ties everything |
| app/notes.py | notes file, edits, backups |
| app/repeat.py | repeat rules |
| app/jalali.py, hijri.py, holidays.py, calview.py, util.py | calendars, holidays, month names |
| app/prayer.py | prayer times and cities |
| app/reminder.py | reminder pop-up and snooze |
| app/review.py, tools.py | weekly review, year view, date converter, days between |
| app/export.py, export_tasks.py | PDF / Excel, .ics and Todoist/TickTick CSV |
| app/phonesync.py, syncmerge.py, aesgcm.py | Wi-Fi sync server, merge, encryption |
| app/winapi.py, sysevents.py, hotkey.py, edgeline.py, nowheel.py, i18n.py | Windows helpers, language |
| tests/ | `python tests\test_core.py` etc. |

**Android (`android/app/src/main/java/ir/mawaqit/`)**
| File | What it does |
| --- | --- |
| app/MainActivity.kt | app root, screen switching, Islamic-dates reminder dialog |
| app/Theme.kt | themes, colours, accent, fonts |
| app/UiKit.kt | shared bits: date picker (3 calendars), colour picker, share sheet |
| app/NotesScreen.kt, ToolsScreen.kt, Exporters.kt | manage notes; tools; PDF/Excel export |
| app/PrayerKit.kt, PrayerWidget.kt | GPS, adhan alerts, Islamic-table notices; clock + prayer widgets |
| app/SnoozeActivity.kt | snooze / not-interested choices from a reminder |
| app/MainScreen.kt | header, prayer card, month grid, month list, Upcoming |
| app/NoteEditor.kt | add/edit note |
| app/SettingsScreen.kt | settings |
| app/SyncScreen.kt, WifiSync.kt | pairing, sync status, conflicts, background sync |
| app/Reminders.kt, Morning.kt | notifications, morning summary |
| app/MonthWidget.kt (+ res/layout/widget.xml) | home-screen widget |
| app/Repo.kt | stored settings, notes store access |
| core/*.kt | calendars, holidays, repeat, notes, merge, sync client (pure Kotlin) |
| app/src/test/ | unit tests incl. the 19 sync vectors |

## 4. Rules to tell the AI if it touches sync
Both apps must still pass all 19 files in `sync/vectors/`. Change `PROTOCOL.md` only together with both apps.
`windows/app/syncmerge.py` must stay identical to `sync/merge_ref.py` (except its first comment line).

## 4. Where the newest copy is
Each repository's GitHub Actions run publishes to its `ci-output` branch: the Windows run → `Mawaqit-Setup-<ver>.exe` and
`Mawaqit-rebuild-kit.zip` (this file + the prompt + the Windows source); the Android run → `Mawaqit-<ver>.apk` and
`Mawaqit-android-source.zip`. So the kit is rebuilt on every change and never goes stale.
