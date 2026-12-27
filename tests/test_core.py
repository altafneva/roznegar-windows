import json
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from app import calview, hijri, holidays, hotkey, i18n, jalali, repeat  # noqa: E402
from app.notes import NoteStore  # noqa: E402
from app.repeat import make_rule  # noqa: E402

# Official non-weekly holidays of Iranian year 1405 (month, day), taken from the published calendar.
OFFICIAL_1405 = {
    (1, 1), (1, 2), (1, 3), (1, 4), (1, 12), (1, 13), (1, 25),
    (3, 6), (3, 14), (3, 15), (4, 3), (4, 4),
    (5, 13), (5, 21), (5, 22), (5, 30), (6, 8), (8, 22),
    (10, 2), (10, 16), (11, 4), (11, 22), (12, 9), (12, 19), (12, 20), (12, 29),
}

# Official holidays of Iranian year 1406 (month, day), from the official calendar published in autumn 2026.
OFFICIAL_1406 = {
    (1, 1), (1, 2), (1, 3), (1, 4), (1, 12), (1, 13), (1, 14),
    (2, 27), (3, 4), (3, 14), (3, 15), (3, 24), (3, 25),
    (5, 3), (5, 11), (5, 12), (5, 20), (5, 29), (8, 11), (9, 21),
    (10, 5), (10, 23), (11, 22), (11, 28), (12, 8), (12, 9), (12, 29),
}


class HijriNoticeTests(unittest.TestCase):
    def test_runout_phases_and_answers(self):
        from app import hijri_notice as hn
        end = hn.table_end()
        st = {}
        self.assertIsNone(hn.due_runout(st, end - timedelta(days=31)))
        soon = end - timedelta(days=30)
        self.assertEqual(hn.due_runout(st, soon), "soon")
        hn.runout_answer(st, soon, "week")
        self.assertIsNone(hn.due_runout(st, soon + timedelta(days=6)))
        self.assertEqual(hn.due_runout(st, soon + timedelta(days=7)), "soon")
        hn.runout_answer(st, soon + timedelta(days=7), "close")
        self.assertIsNone(hn.due_runout(st, soon + timedelta(days=8)))
        self.assertEqual(hn.due_runout(st, end + timedelta(days=1)), "ended")    # shown again once it has ended
        hn.runout_answer(st, end + timedelta(days=1), "year")
        self.assertIsNone(hn.due_runout(st, end + timedelta(days=2)))
        nxt = jalali.from_jalali(jalali.to_jalali(end)[0] + 1, 1, 1)
        self.assertEqual(hn.due_runout(st, nxt), "ended")                         # 'not this year' ends with the year

    def test_autumn(self):
        from app import hijri_notice as hn
        st = {}
        # the table covers 1406 (to March 2028): in autumn 1405 next year is covered, no reminder
        self.assertFalse(hn.due_autumn(st, jalali.from_jalali(1405, 8, 1)))
        # autumn 1406: 1407 is not covered yet
        self.assertFalse(hn.due_autumn(st, jalali.from_jalali(1406, 7, 30)))
        a = jalali.from_jalali(1406, 8, 1)
        self.assertTrue(hn.due_autumn(st, a))
        hn.autumn_answer(st, a, "week")
        self.assertFalse(hn.due_autumn(st, a + timedelta(days=6)))
        self.assertTrue(hn.due_autumn(st, a + timedelta(days=7)))
        hn.autumn_answer(st, a + timedelta(days=7), "done")
        self.assertFalse(hn.due_autumn(st, a + timedelta(days=30)))
        self.assertTrue(hn.due_autumn(st, jalali.from_jalali(1407, 8, 1)))


class RenameTests(unittest.TestCase):
    def test_data_moves_from_roznegar(self):
        import os
        from app import util
        home = Path(tempfile.mkdtemp())
        old_env = {k: os.environ.pop(k, None) for k in ("MAWAQIT_DATA", "ROZNEGAR_DATA", "IRACAL_DATA")}
        old_home, old_app = os.environ.get("HOME"), os.environ.get("APPDATA")
        try:
            os.environ["HOME"] = os.environ["APPDATA"] = str(home)
            old = home / ("Roznegar" if os.name == "nt" else ".roznegar")
            old.mkdir()
            (old / "notes.json").write_text('{"version": 3, "notes": []}', encoding="utf-8")
            (old / "settings.json").write_text('{"theme": "rose_glass"}', encoding="utf-8")
            (old / "app.lock").write_text("x")
            d = util.data_dir()
            self.assertEqual(d.name, "Mawaqit" if os.name == "nt" else ".mawaqit")
            self.assertTrue((d / "notes.json").exists() and (d / "settings.json").exists())
            self.assertFalse((d / "app.lock").exists())
            self.assertTrue((old / "notes.json").exists())           # the old folder stays as a backup
            (d / "settings.json").write_text('{"theme": "mawaqit"}', encoding="utf-8")
            util.data_dir()                                          # second start: nothing copied again
            self.assertIn("mawaqit", (d / "settings.json").read_text(encoding="utf-8"))
        finally:
            for k, v in old_env.items():
                if v is not None:
                    os.environ[k] = v
            for k, v in (("HOME", old_home), ("APPDATA", old_app)):
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v

    def test_version_and_names(self):
        import app
        from app import winapi
        self.assertEqual(app.__version__, "1.6.4")
        self.assertEqual((app.APP_NAME_EN, app.APP_NAME_FA), ("Mawaqit", "مواقیت"))
        cmd = winapi.firewall_commands(47331, r"C:\\Apps\\Mawaqit\\Mawaqit.exe")
        self.assertIn('delete rule name="Roznegar phone sync"', cmd)
        self.assertIn('name="Mawaqit phone sync"', cmd)
        self.assertIn("Mawaqit.exe", cmd)


class JalaliTests(unittest.TestCase):
    def test_known_dates(self):
        self.assertEqual(jalali.to_jalali(date(2026, 3, 21)), (1405, 1, 1))
        self.assertEqual(jalali.to_jalali(date(2026, 10, 23)), (1405, 8, 1))
        self.assertEqual(jalali.to_jalali(date(2026, 11, 7)), (1405, 8, 16))
        self.assertEqual(jalali.to_jalali(date(2027, 3, 20)), (1405, 12, 29))
        self.assertEqual(jalali.to_jalali(date(2026, 3, 20)), (1404, 12, 29))

    def test_roundtrip_and_lengths(self):
        d = date(2020, 1, 1)
        for _ in range(0, 365 * 40):
            y, m, dd = jalali.to_jalali(d)
            self.assertEqual(jalali.from_jalali(y, m, dd), d)
            d += timedelta(days=1)
        self.assertEqual(jalali.month_length(1405, 12), 29)
        self.assertEqual(jalali.month_length(1403, 12), 30)
        self.assertEqual(jalali.month_length(1405, 8), 30)

    def test_against_jdatetime(self):
        try:
            import jdatetime
        except ImportError:
            self.skipTest("jdatetime not installed")
        d = date(2000, 1, 1)
        for _ in range(0, 365 * 50):
            j = jdatetime.date.fromgregorian(date=d)
            self.assertEqual(jalali.to_jalali(d), (j.year, j.month, j.day), d)
            d += timedelta(days=1)


class HijriTests(unittest.TestCase):
    def test_anchor_dates(self):
        self.assertEqual(hijri.hijri_for(date(2026, 11, 7)), (1448, 5, 27))
        self.assertEqual(hijri.hijri_for(date(2026, 10, 23)), (1448, 5, 12))
        self.assertEqual(hijri.hijri_for(date(2026, 11, 21)), (1448, 6, 11))
        self.assertEqual(hijri.hijri_for(date(2026, 6, 16)), (1448, 1, 1))
        self.assertEqual(hijri.hijri_for(date(2027, 3, 10)), (1448, 10, 1))
        self.assertEqual(hijri.hijri_for(date(2027, 3, 20)), (1448, 10, 11))

    def test_continuous_and_valid(self):
        # from 400 AH to far ahead, across both ends of the official table: no day repeated or skipped
        d = date(1009, 8, 1)
        prev = hijri.hijri_for(d)
        while d < date(2300, 1, 1):
            d += timedelta(days=1)
            cur = hijri.hijri_for(d)
            self.assertTrue(1 <= cur[2] <= 30, (d, cur))
            if cur[2] == 1:
                self.assertIn(prev[2], (29, 30), (d, prev, cur))
            else:
                self.assertEqual((cur[0], cur[1], cur[2]), (prev[0], prev[1], prev[2] + 1), (d, prev, cur))
            prev = cur

    def test_end_of_1404(self):
        # 1 Shawwal 1447 used to appear on both 20 and 21 March 2026
        self.assertEqual(hijri.hijri_for(date(2026, 1, 20)), (1447, 8, 1))
        self.assertEqual(hijri.hijri_for(date(2026, 2, 19)), (1447, 9, 1))
        self.assertEqual(hijri.hijri_for(date(2026, 3, 20)), (1447, 9, 30))
        self.assertEqual(hijri.hijri_for(date(2026, 3, 21)), (1447, 10, 1))

    def test_old_years(self):
        self.assertEqual(hijri.hijri_for(date(1009, 8, 31)), (400, 1, 1))
        self.assertEqual(hijri.hijri_to_date(400, 1, 1), date(1009, 8, 31))
        for y in (1, 400, 1000, 1400, 2000, 3000):
            for m in range(1, 13):
                g = hijri.hijri_to_date(y, m, 1)
                self.assertIsNotNone(g, (y, m))
                self.assertEqual(hijri.hijri_for(g), (y, m, 1))

    def test_app_span_from_1ah(self):
        self.assertEqual(hijri.hijri_for(calview.MIN_DATE), (1, 1, 1))
        self.assertEqual(calview.month_limits("hijri"), ((1, 1), (3070, 11)))
        self.assertEqual(calview.month_limits("gregorian"), ((622, 7), (3600, 12)))
        self.assertEqual(calview.month_limits("solar"), ((1, 4), (2979, 10)))
        for cal in calview.CALS:
            lo, hi = calview.month_limits(cal)
            self.assertEqual(calview.clamp_month(cal, lo[0] - 5, 1), lo)
            self.assertEqual(calview.clamp_month(cal, hi[0] + 5, 1), hi)
            for adj in range(-2, 3):
                self.assertTrue(calview.month_days(cal, *lo, adj))
                self.assertTrue(calview.month_days(cal, *hi, adj))
        self.assertEqual(calview.month_days("hijri", 1, 1)[0], date(622, 7, 19))
        self.assertFalse(calview.has_date("hijri", date(622, 7, 18)))
        self.assertEqual(holidays.holidays_for(date(622, 7, 7)), [])   # would be 18 Dhu al-Hijja 0 (Ghadir)

    def test_adjust(self):
        self.assertEqual(hijri.hijri_for(date(2026, 11, 7), 1)[2], 28)
        self.assertEqual(hijri.hijri_for(date(2026, 11, 7), -1)[2], 26)


class HolidayTests(unittest.TestCase):
    def test_1405_matches_official_list(self):
        found = set()
        d = date(2026, 3, 21)
        while d <= date(2027, 3, 20):
            if holidays.holidays_for(d):
                _y, m, dd = jalali.to_jalali(d)
                found.add((m, dd))
            d += timedelta(days=1)
        self.assertEqual(found - OFFICIAL_1405, set(), "extra holidays")
        self.assertEqual(OFFICIAL_1405 - found, set(), "missing holidays")

    def test_1406_matches_official_list(self):
        found = set()
        d = date(2027, 3, 21)
        while d <= date(2028, 3, 19):
            if holidays.holidays_for(d):
                _y, m, dd = jalali.to_jalali(d)
                found.add((m, dd))
            d += timedelta(days=1)
        self.assertEqual(found - OFFICIAL_1406, set(), "extra holidays")
        self.assertEqual(OFFICIAL_1406 - found, set(), "missing holidays")

    def test_1406_month_starts(self):
        self.assertEqual(hijri.hijri_for(date(2027, 3, 21)), (1448, 10, 12))     # 1 Farvardin 1406
        self.assertEqual(hijri.hijri_for(date(2027, 6, 6)), (1449, 1, 1))        # 16 Khordad: new year 1449
        self.assertEqual(hijri.hijri_for(date(2027, 10, 1)), (1449, 4, 30))      # 9 Mehr = 30 Rabi II
        self.assertEqual(hijri.hijri_for(date(2027, 10, 2)), (1449, 5, 1))
        self.assertEqual(hijri.hijri_for(date(2028, 3, 19)), (1449, 10, 22))     # 29 Esfand 1406
        self.assertEqual(hijri.TABLE_LAST, date(2028, 3, 26))

    def test_aban_22(self):
        self.assertEqual(holidays.holidays_for(date(2026, 11, 13)), ["شهادت حضرت فاطمه زهرا (س)"])
        self.assertEqual(holidays.holidays_for(date(2026, 11, 7)), [])


class NoteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "notes.json"
        self.store = NoteStore(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def hits(self, note, start, days):
        return [d for d in (start + timedelta(days=i) for i in range(days)) if self.store.matches(note, d)]

    def test_none_repeat(self):
        self.store.add(date(2026, 11, 7), "a")
        self.assertEqual(len(self.store.notes_for(date(2026, 11, 7))), 1)
        self.assertEqual(len(self.store.notes_for(date(2027, 11, 7))), 0)

    def test_legacy_string_rules(self):
        self.store.add(date(2026, 11, 7), "bday", "gregorian")
        self.assertEqual(len(self.store.notes_for(date(2030, 11, 7))), 1)
        self.assertEqual(len(self.store.notes_for(date(2025, 11, 7))), 0)     # before creation
        self.assertEqual(len(self.store.notes_for(date(2027, 11, 8))), 0)

    def test_gregorian_leap_day(self):
        self.store.add(date(2028, 2, 29), "leap", "gregorian")
        self.assertEqual(len(self.store.notes_for(date(2029, 2, 28))), 1)
        self.assertEqual(len(self.store.notes_for(date(2032, 2, 29))), 1)
        self.assertEqual(len(self.store.notes_for(date(2032, 2, 28))), 0)

    def test_hijri_yearly(self):
        self.store.add(date(2026, 11, 7), "lunar", "hijri")   # 27 Jumada I 1448
        hits = [d for d in (date(2027, 10, 1) + timedelta(days=i) for i in range(60)) if self.store.notes_for(d)]
        self.assertEqual(len(hits), 1)
        self.assertEqual(hijri.hijri_for(hits[0])[1:], (5, 27))
        self.assertEqual(len(self.store.notes_for(date(2027, 11, 7))), 0)

    def test_every_n_days(self):
        n = self.store.add(date(2026, 11, 7), "x", make_rule("days", date(2026, 11, 7), n=10))
        self.assertEqual(self.hits(n, date(2026, 11, 7), 31),
                         [date(2026, 11, 7), date(2026, 11, 17), date(2026, 11, 27), date(2026, 12, 7)])

    def test_every_two_weeks_on_thursday(self):
        start = date(2026, 11, 5)       # a Thursday
        n = self.store.add(start, "x", make_rule("weeks", start, n=2))
        self.assertEqual(self.hits(n, start, 30), [date(2026, 11, 5), date(2026, 11, 19), date(2026, 12, 3)])

    def test_weekly_multiple_weekdays(self):
        start = date(2026, 11, 7)       # Saturday = 0, Wednesday = 4
        n = self.store.add(start, "x", make_rule("weeks", start, n=1, weekdays=[0, 4]))
        self.assertEqual(self.hits(n, start, 8),
                         [date(2026, 11, 7), date(2026, 11, 11), date(2026, 11, 14)])

    def test_monthly_solar_with_short_month_fallback(self):
        start = jalali.from_jalali(1405, 1, 31)          # 31 Farvardin
        n = self.store.add(start, "x", make_rule("months", start, cal="solar"))
        # Mehr..Esfand have 30 days: 31st does not exist -> last day of month; Esfand 1405 has 29 days
        self.assertTrue(self.store.matches(n, jalali.from_jalali(1405, 7, 30)))
        self.assertFalse(self.store.matches(n, jalali.from_jalali(1405, 7, 29)))
        self.assertTrue(self.store.matches(n, jalali.from_jalali(1405, 12, 29)))
        self.assertTrue(self.store.matches(n, jalali.from_jalali(1405, 2, 31)))

    def test_monthly_gregorian_31st(self):
        start = date(2026, 1, 31)
        n = self.store.add(start, "x", make_rule("months", start, cal="gregorian"))
        self.assertTrue(self.store.matches(n, date(2026, 2, 28)))
        self.assertTrue(self.store.matches(n, date(2026, 4, 30)))
        self.assertFalse(self.store.matches(n, date(2026, 2, 27)))

    def test_every_three_months_hijri(self):
        start = date(2026, 11, 7)       # 27 Jumada I 1448
        n = self.store.add(start, "x", make_rule("months", start, n=3, cal="hijri"))
        hits = self.hits(n, start, 140)
        self.assertEqual([hijri.hijri_for(d)[1:] for d in hits], [(5, 27), (8, 27)])

    def test_a_day_of_every_islamic_month(self):
        # Altaf 2026-12-24: "29th of every Islamic month". The same dates are checked in the Android tests
        frm = date(2026, 12, 24)
        start = repeat.first_on_day("hijri", 29, frm)
        rule = make_rule("months", start, cal="hijri", ad=29)
        n = self.store.add(start, "x", rule)
        hits = self.hits(n, frm, 420)
        self.assertGreaterEqual(len(hits), 14)
        self.assertEqual({hijri.hijri_for(d)[2] for d in hits}, {29})
        self.assertTrue(all((b - a).days in (29, 30) for a, b in zip(hits, hits[1:])))
        # the 30th comes on the last day of a 29-day month, also when the first month is such a month (Safar 1448)
        start = repeat.first_on_day("hijri", 30, date(2026, 7, 20))
        self.assertEqual(hijri.hijri_for(start), (1448, 2, 29))
        rule = make_rule("months", start, cal="hijri", ad=30)
        self.assertEqual(rule["ad"], 30)
        for i in range(400):
            d = start + timedelta(days=i)
            self.assertEqual(repeat.matches(rule, start, d), hijri.hijri_for(d + timedelta(days=1))[2] == 1, d)
        self.assertEqual(repeat.first_on_day("gregorian", 31, date(2027, 2, 1)), date(2027, 2, 28))

    def test_solar_yearly(self):
        start = jalali.from_jalali(1405, 8, 16)
        n = self.store.add(start, "x", make_rule("years", start, cal="solar"))
        self.assertTrue(self.store.matches(n, jalali.from_jalali(1406, 8, 16)))
        self.assertFalse(self.store.matches(n, jalali.from_jalali(1406, 8, 17)))

    def test_first_friday_and_last_thursday(self):
        start = date(2026, 11, 6)       # first Friday of Nov 2026
        n = self.store.add(start, "x", make_rule("nth_weekday", start, nth=1, wd=6, cal="gregorian"))
        self.assertEqual([d for d in self.hits(n, start, 70)], [date(2026, 11, 6), date(2026, 12, 4), date(2027, 1, 1)])
        last = self.store.add(date(2026, 11, 26), "y", make_rule("nth_weekday", date(2026, 11, 26), nth=-1, wd=5))
        self.assertEqual(self.hits(last, date(2026, 11, 26), 40), [date(2026, 11, 26), date(2026, 12, 31)])

    def test_end_rules(self):
        start = date(2026, 11, 7)
        n = self.store.add(start, "x", make_rule("days", start, n=1, end="count", end_count=3))
        self.assertEqual(len(self.hits(n, start, 20)), 3)
        m = self.store.add(start, "y", make_rule("days", start, n=1, end="date", end_date="2026-11-10"))
        self.assertEqual(len(self.hits(m, start, 20)), 4)

    def test_age(self):
        start = date(2026, 11, 7)
        r = make_rule("years", start, cal="gregorian", origin=1996)
        self.assertEqual(repeat.age_on(r, date(2026, 11, 7)), 30)
        self.assertEqual(repeat.age_on(r, date(2027, 11, 7)), 31)
        self.assertIsNone(repeat.age_on(make_rule("years", start), date(2027, 11, 7)))

    def test_done_checklist_skip_drop(self):
        d = date(2026, 11, 7)
        n = self.store.add(d, "x", make_rule("days", d, n=1))
        self.store.set_done(n, d, True)
        self.assertTrue(self.store.is_done(n, d))
        self.assertFalse(self.store.is_done(n, d + timedelta(days=1)))          # done is per occurrence
        c = self.store.add(d, "list", items=["a", "b"])
        self.store.set_item(c, d, 0, True)
        self.assertFalse(self.store.is_done(c, d))
        self.store.set_item(c, d, 1, True)
        self.assertTrue(self.store.is_done(c, d))
        self.store.skip_occurrence(n, d + timedelta(days=2))
        self.assertFalse(self.store.matches(n, d + timedelta(days=2)))
        self.assertTrue(self.store.matches(n, d + timedelta(days=3)))
        self.store.drop(n)
        self.assertEqual(self.store.notes_for(d + timedelta(days=3)), [])
        self.store.restore(n)
        self.assertTrue(self.store.matches(n, d + timedelta(days=3)))

    def test_persistence_roundtrip_and_legacy_file(self):
        self.store.add(date(2026, 11, 7), "persist", "gregorian", color="#E5484D", rtime="09:30")
        again = NoteStore(self.path)
        self.assertEqual(again.notes[0].color, "#E5484D")
        self.assertEqual(again.notes[0].rule["kind"], "years")
        legacy = Path(self.tmp.name) / "old.json"
        legacy.write_text(json.dumps({"version": 1, "notes": [
            {"id": "a1", "text": "old hijri", "repeat": "hijri", "greg": "2026-11-07", "hm": 5, "hd": 27, "created": "2026-11-07T10:00:00"},
            {"id": "a2", "text": "old greg", "repeat": "gregorian", "greg": "2026-11-07", "hm": None, "hd": None},
            {"id": "a3", "text": "old once", "repeat": "none", "greg": "2026-11-07"}]}), encoding="utf-8")
        old = NoteStore(legacy)
        self.assertEqual({n.id: n.rule["kind"] for n in old.notes}, {"a1": "years", "a2": "years", "a3": "none"})
        self.assertTrue(old.matches(old.notes[2], date(2026, 11, 7)))

    def test_export_import(self):
        self.store.add(date(2026, 11, 7), "persist", "gregorian")
        out = Path(self.tmp.name) / "backup.json"
        self.store.export_to(out)
        other = NoteStore(Path(self.tmp.name) / "other.json")
        self.assertEqual(other.import_from(out), 1)
        self.assertEqual(other.import_from(out), 0)

    def test_update_and_delete(self):
        n = self.store.add(date(2026, 11, 7), "old")
        self.store.update(n.id, text="new", rule=make_rule("years", date(2026, 11, 7)))
        self.assertEqual(self.store.notes[0].text, "new")
        self.assertEqual(len(self.store.notes_for(date(2027, 11, 7))), 1)
        self.store.delete(n.id)
        self.assertEqual(self.store.notes, [])
        self.assertIn(n.id, self.store.deleted)

    def test_highlight_field_and_legacy_default(self):
        n = self.store.add(date(2026, 11, 7), "x", highlight="dot")
        self.assertEqual(NoteStore(self.path).notes[0].highlight, "dot")
        legacy = Path(self.tmp.name) / "old2.json"
        legacy.write_text(json.dumps({"version": 2, "notes": [
            {"id": "z", "text": "old", "greg": "2026-11-07", "rule": {"kind": "none", "n": 1, "end": "never"}}]}), encoding="utf-8")
        self.assertEqual(NoteStore(legacy).notes[0].highlight, "full")     # notes made earlier keep their look

    def test_search(self):
        self.store.add(date(2026, 11, 7), "Dentist appointment")
        self.store.add(date(2026, 11, 8), "buy milk", items=["bread", "eggs"])
        self.assertEqual([n.text for n in self.store.search("dent")], ["Dentist appointment"])
        self.assertEqual([n.text for n in self.store.search("EGGS")], ["buy milk"])
        self.assertEqual(len(self.store.search("")), 2)


class ReminderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = NoteStore(Path(self.tmp.name) / "notes.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_due_snooze_ack_and_missed(self):
        d = date(2026, 11, 7)
        n = self.store.add(d, "call", rtime="09:00")
        self.assertEqual(self.store.due_reminders(datetime(2026, 11, 7, 8, 59)), [])
        due = self.store.due_reminders(datetime(2026, 11, 7, 9, 1))
        self.assertEqual([(x[0].id, x[1]) for x in due], [(n.id, d)])
        # snooze 30 minutes
        self.store.snooze(n, d, datetime(2026, 11, 7, 9, 31))
        self.assertEqual(self.store.due_reminders(datetime(2026, 11, 7, 9, 20)), [])
        self.assertEqual(len(self.store.due_reminders(datetime(2026, 11, 7, 9, 32))), 1)
        # missed: app was closed, next start is 3 days later -> still pending
        self.assertEqual(len(self.store.due_reminders(datetime(2026, 11, 10, 8, 0))), 1)
        self.store.ack(n, d)
        self.assertEqual(self.store.due_reminders(datetime(2026, 11, 10, 8, 0)), [])

    def test_done_and_repeating(self):
        d = date(2026, 11, 7)
        n = self.store.add(d, "pill", make_rule("days", d, n=1), rtime="08:00")
        now = datetime(2026, 11, 8, 8, 5)
        keys = sorted(x[1] for x in self.store.due_reminders(now))
        self.assertEqual(keys, [date(2026, 11, 7), date(2026, 11, 8)])
        self.store.set_done(n, date(2026, 11, 7), True)
        self.assertEqual([x[1] for x in self.store.due_reminders(now)], [date(2026, 11, 8)])

    def test_long_snooze_beyond_lookback(self):
        d = date(2026, 11, 7)
        n = self.store.add(d, "x", rtime="09:00")
        self.store.snooze(n, d, datetime(2026, 11, 30, 9, 0))
        self.assertEqual(len(self.store.due_reminders(datetime(2026, 11, 30, 9, 1))), 1)


class SyncTests(unittest.TestCase):
    def test_merge_by_id_newest_wins_and_deletions(self):
        with tempfile.TemporaryDirectory() as tmp:
            shared = Path(tmp) / "shared" / "notes.json"
            shared.parent.mkdir()
            a = NoteStore(shared)
            n1 = a.add(date(2026, 11, 7), "one")
            n2 = a.add(date(2026, 11, 8), "two")
            # computer B starts from a copy of the file (as a sync service would do)
            b = NoteStore(shared)
            b.update(n1.id, text="one (edited on B)")
            b.delete(n2.id)
            b.add(date(2026, 11, 9), "three (B)")
            # computer A did not know about B's changes yet and adds a note, then saves
            a.add(date(2026, 11, 10), "four (A)")
            texts = sorted(n.text for n in NoteStore(shared).notes)
            self.assertEqual(texts, ["four (A)", "one (edited on B)", "three (B)"])
            # A picks up the external change by itself
            a.merge_disk()
            self.assertEqual(sorted(n.text for n in a.notes), texts)

    def test_check_external_and_set_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            local = NoteStore(Path(tmp) / "local.json")
            local.add(date(2026, 11, 7), "mine")
            remote_path = Path(tmp) / "sync" / "notes.json"
            remote_path.parent.mkdir()
            other = NoteStore(remote_path)
            other.add(date(2026, 11, 8), "theirs")
            local.set_path(remote_path)           # moving to the synced folder merges both sets
            self.assertEqual(sorted(n.text for n in local.notes), ["mine", "theirs"])
            self.assertEqual(sorted(n.text for n in NoteStore(remote_path).notes), ["mine", "theirs"])
            other2 = NoteStore(remote_path)
            other2.add(date(2026, 11, 9), "later")
            self.assertTrue(local.check_external())
            self.assertEqual(len(local.notes), 3)
            self.assertFalse(local.check_external())

    def test_backups_keep_last_ten(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = NoteStore(Path(tmp) / "notes.json")
            s.add(date(2026, 11, 7), "x")
            bdir = Path(tmp) / "backups"
            bdir.mkdir()
            for i in range(14):
                (bdir / f"notes-202601{i + 1:02d}-120000.json").write_text("{}", encoding="utf-8")
            made = s.backup()
            self.assertIsNotNone(made)
            self.assertEqual(len(list(bdir.glob("notes-*.json"))), 10)
            self.assertIsNone(s.backup())            # only one per day


class CalviewTests(unittest.TestCase):
    def test_month_grids(self):
        self.assertEqual(len(calview.month_days("solar", 1405, 8)), 30)
        self.assertEqual(calview.month_days("gregorian", 2026, 11)[0], date(2026, 11, 1))
        self.assertEqual(len(calview.month_days("gregorian", 2028, 2)), 29)
        h = calview.month_days("hijri", 1448, 5)
        self.assertEqual((h[0], len(h)), (date(2026, 10, 12), 30))
        self.assertEqual(hijri.hijri_to_date(1448, 5, 27), date(2026, 11, 7))
        self.assertIsNone(hijri.hijri_to_date(1448, 2, 30))       # Safar 1448 has 29 days

    def test_navigation_and_others(self):
        self.assertEqual(calview.add_months("gregorian", 2026, 12, 1), (2027, 1))
        self.assertEqual(calview.add_months("hijri", 1448, 1, -1), (1447, 12))
        self.assertEqual(calview.others("gregorian"), ("solar", "hijri"))
        self.assertEqual(calview.others("hijri"), ("solar", "gregorian"))

    def test_language(self):
        i18n.set_lang("en")
        try:
            self.assertEqual(calview.title("solar", 1405, 8), "Aban 1405")
            self.assertEqual(calview.month_name("hijri", 5), "Jumada I")
            self.assertEqual(holidays.holidays_for(date(2026, 11, 13)), ["Martyrdom of Fatima al-Zahra"])
        finally:
            i18n.set_lang("fa")
        self.assertEqual(calview.title("solar", 1405, 8), "آبان ۱۴۰۵")


class PrayerTests(unittest.TestCase):
    def test_tehran_times_are_plausible_and_ordered(self):
        from app import prayer
        c = prayer.CITIES[0]
        t = prayer.times_for(date(2026, 11, 8), c[2], c[3])
        hm = {k: v.hour * 60 + v.minute for k, v in t.items()}
        self.assertTrue(hm["fajr"] < hm["sunrise"] < hm["dhuhr"] < hm["sunset"] < hm["maghrib"])
        self.assertAlmostEqual(hm["dhuhr"], 11 * 60 + 48, delta=5)       # solar noon in Tehran in early November
        self.assertAlmostEqual(hm["sunrise"], 6 * 60 + 33, delta=5)
        self.assertAlmostEqual(hm["sunset"], 17 * 60 + 3, delta=5)
        summer = prayer.times_for(date(2026, 6, 21), c[2], c[3])
        self.assertGreaterEqual(summer["sunset"].hour, 19)                   # long summer day
        self.assertEqual(prayer.next_key(t, t["sunrise"].replace(minute=0)), "sunrise")

    def test_every_city_has_all_times(self):
        from app import prayer
        for fa_, en, lat, lng, tz in prayer.CITIES:
            self.assertEqual(len(prayer.times_for(date(2026, 12, 21), lat, lng)), 8, en)      # + midnight (1.5)


class ReviewTests(unittest.TestCase):
    def test_week_review_split(self):
        from app.review import week_review, week_start
        with tempfile.TemporaryDirectory() as tmp:
            st = NoteStore(Path(tmp) / "n.json")
            today = date(2026, 11, 8)                       # Sunday
            start = week_start(today)
            self.assertEqual(start, date(2026, 11, 7))      # Saturday
            a = st.add(date(2026, 11, 7), "finished")
            st.set_done(a, date(2026, 11, 7), True)
            st.add(date(2026, 11, 10), "later this week")
            st.add(date(2026, 11, 1), "late")                # overdue
            st.add(date(2026, 8, 1), "ancient")              # older than 30 days: not listed
            c = st.add(date(2026, 11, 2), "skipped")
            st.skip_occurrence(c, date(2026, 11, 2))
            r = week_review(st, start, 0, today)
            self.assertEqual([n.text for n, _ in r["done"]], ["finished"])
            self.assertEqual([n.text for n, _ in r["todo"]], ["later this week"])
            self.assertEqual([n.text for n, _ in r["overdue"]], ["late"])
            self.assertEqual(r["total"], 2)


class ChecklistTextTests(unittest.TestCase):
    def test_split(self):
        from app.dialogs import split_checklist
        self.assertEqual(split_checklist("- buy milk", ""), ("buy milk", []))
        self.assertEqual(split_checklist("Shopping\n- bread\n* eggs\n[ ] tea", ""), ("Shopping", ["bread", "eggs", "tea"]))
        self.assertEqual(split_checklist("Call", "one"), ("Call", ["one"]))
        self.assertEqual(split_checklist("", "only item"), ("only item", []))
        self.assertEqual(split_checklist("plain note", ""), ("plain note", []))


class ToolTests(unittest.TestCase):
    def test_solar_difference(self):
        from app.tools import solar_difference
        self.assertEqual(solar_difference(date(2026, 11, 7), date(2026, 11, 7)), (0, 0, 0))
        self.assertEqual(solar_difference(date(2026, 3, 21), date(2027, 3, 21)), (1, 0, 0))
        self.assertEqual(solar_difference(date(2026, 11, 7), date(2027, 3, 20)), (0, 4, 13))

    def test_hotkey_parse(self):
        self.assertEqual(hotkey.parse("Ctrl+Alt+C"), (3, ord("C")))
        self.assertIsNone(hotkey.parse("C"))
        self.assertEqual(hotkey.parse("Ctrl+Shift+F5"), (6, 0x74))


class ExportTests(unittest.TestCase):
    def test_export_files(self):
        import tempfile
        from pathlib import Path
        from PySide6.QtWidgets import QApplication
        _app = QApplication.instance() or QApplication([])
        from app import export
        from app.settings import SettingsStore
        tmp = Path(tempfile.mkdtemp())
        st = NoteStore(tmp / "n.json"); ss = SettingsStore(tmp / "s.json")
        st.add(date(2026, 11, 3), "test")
        export.export_pdf(tmp / "a.pdf", st, ss, "solar", [(1405, 8)])
        export.export_excel(tmp / "a.xlsx", st, ss, "solar", [(1405, 8)])
        self.assertGreater((tmp / "a.pdf").stat().st_size, 1000)
        import openpyxl
        self.assertEqual(len(openpyxl.load_workbook(tmp / "a.xlsx").sheetnames), 2)


class PrayerMethodTests(unittest.TestCase):
    def test_methods_and_india(self):
        from app import prayer
        d = date(2026, 11, 8)
        tehran = prayer.times_for(d, 35.6892, 51.3890, 3.5, "tehran")
        qom = prayer.times_for(d, 35.6892, 51.3890, 3.5, "qom")
        mwl = prayer.times_for(d, 35.6892, 51.3890, 3.5, "mwl")
        self.assertLess(qom["fajr"], tehran["fajr"] + timedelta(minutes=30))
        self.assertNotEqual(qom["fajr"], tehran["fajr"])
        self.assertEqual(mwl["maghrib"], mwl["sunset"])            # Sunni methods: Maghrib at sunset
        self.assertGreater(tehran["maghrib"], tehran["sunset"])
        names = [c[1] for c in prayer.CITIES]
        for n in ("Delhi", "Mumbai", "Kozhikode", "Srinagar"):
            self.assertIn(n, names)
        c = prayer.CITIES[names.index("Delhi")]
        t = prayer.times_for(d, c[2], c[3], c[4])
        self.assertTrue(6 <= t["sunrise"].hour <= 7 and 17 <= t["sunset"].hour <= 18, t)
        self.assertEqual(prayer.location(-1, ("X", 1.0, 2.0, 3.0))[0], "X")

    def test_asr_isha(self):
        from app import prayer
        d = date(2026, 11, 8)
        t = prayer.times_for(d, 28.6139, 77.2090, 5.5, "mwl")
        self.assertTrue(t["dhuhr"] < t["asr"] < t["sunset"] <= t["maghrib"] < t["isha"], t)
        self.assertTrue(15 <= t["asr"].hour <= 16, t["asr"])
        # 1.6.4: only the Jafari Asr; a Hanafi switch saved by an older version is ignored
        import tempfile
        from app.settings import SettingsStore
        f = Path(tempfile.mkdtemp()) / "s.json"
        f.write_text(json.dumps({"prayer_hanafi": True, "prayer_city": 3}))
        st = SettingsStore(f)
        self.assertFalse(hasattr(st.data, "prayer_hanafi"))
        self.assertEqual(st.data.prayer_city, 3)
        self.assertTrue(18 <= t["isha"].hour <= 19, t["isha"])
        mk = prayer.times_for(d, 21.3891, 39.8579, 3, "makkah")
        self.assertEqual(int((mk["isha"] - mk["sunset"]).total_seconds() // 60), 90)
        th = prayer.times_for(d, 35.6892, 51.3890, 3.5, "tehran")
        self.assertEqual(set(th), set(prayer.KEYS))


class ExchangeExportTests(unittest.TestCase):
    def test_ics_and_csv(self):
        import tempfile
        from datetime import date, timedelta
        from pathlib import Path
        from app import export_tasks as X
        from app.notes import NoteStore
        st = NoteStore(Path(tempfile.mkdtemp()) / "n.json")
        t = date(2026, 11, 9)
        st.add(t, "Buy food", None, 0, items=["milk", "eggs"], rtime="09:30")
        st.add(t + timedelta(days=1), "Call, mom; now", {"kind": "days", "n": 2, "end": "never", "ay": 2026, "am": 11,
                                                         "ad": 10, "cal": "gregorian"}, 0)
        ics = X.build_ics(st, 0, t, t + timedelta(days=4))
        self.assertIn("BEGIN:VALARM", ics)
        self.assertIn("SUMMARY:Call\\, mom\\; now", ics)
        self.assertTrue(all(len(line.encode()) <= 75 for line in ics.split("\r\n")))
        p = Path(tempfile.mkdtemp()) / "t.csv"
        X.export_todoist(p, st, 0, t, t + timedelta(days=4))
        rows = p.read_text(encoding="utf-8-sig").splitlines()
        self.assertTrue(rows[0].startswith("TYPE,CONTENT"))
        self.assertIn("task,milk,,4,2,,,,,", rows)

    def test_single_note_box(self):
        from app.dialogs import compose_text, split_checklist
        from app.notes import Note
        n = Note(id="1", text="Shop", greg="2026-11-09", items=["a", "b"])
        box = compose_text(n)
        self.assertEqual(box, "Shop\n- a\n- b")
        self.assertEqual(split_checklist(box, ""), ("Shop", ["a", "b"]))
        # no title typed: the first line names the checklist, and editing shows it only once
        t, items = split_checklist("- milk\n- eggs", "")
        self.assertEqual((t, items), ("milk", ["milk", "eggs"]))
        self.assertEqual(compose_text(Note(id="2", text=t, greg="2026-11-09", items=items)), "- milk\n- eggs")



class TestNewSettings(unittest.TestCase):
    def test_validation(self):
        from app.settings import SettingsStore
        pth = Path(tempfile.mkdtemp()) / "s.json"
        pth.write_text(json.dumps({"position": "nope", "pos_side": "up", "hide_delay": 99, "last_preset": "x"}))
        d = SettingsStore(pth).data
        self.assertEqual((d.position, d.pos_side, d.hide_delay, d.last_preset), ("custom", "right", 5.0, "top"))
        self.assertTrue(d.edge_line)


class TestReminderDateAndThemes(unittest.TestCase):
    def test_reminder_days_before(self):
        from datetime import date, datetime
        from app.notes import NoteStore
        st = NoteStore(Path(tempfile.mkdtemp()) / "n.json")
        n = st.add(date(2026, 11, 10), "event", rtime="09:00", roffset=1)
        self.assertEqual(st.due_reminders(datetime(2026, 11, 8, 23, 0)), [])
        self.assertEqual(st.due_reminders(datetime(2026, 11, 9, 8, 59)), [])
        due = st.due_reminders(datetime(2026, 11, 9, 9, 1))
        self.assertEqual([(x[1], x[2]) for x in due], [(date(2026, 11, 10), datetime(2026, 11, 9, 9, 0))])
        st.ack(n, date(2026, 11, 10))
        self.assertEqual(st.due_reminders(datetime(2026, 11, 10, 12, 0)), [])
        m = st.add(date(2026, 11, 10), "late", rtime="09:00", roffset=-2)      # reminder after the event
        self.assertEqual(st.due_reminders(datetime(2026, 11, 11, 12, 0)), [])
        self.assertEqual(len(st.due_reminders(datetime(2026, 11, 12, 9, 0))), 1)
        st2 = NoteStore(st.path)                                              # saved and loaded again
        self.assertEqual({x.text: x.roffset for x in st2.notes}, {"event": 1, "late": -2})

    def test_themes_and_corner_setting(self):
        from app.settings import SettingsStore
        from app.themes import THEMES
        # 1.6 (Altaf 2026-12-22): exactly 5 themes. 1.6.2: Firouzeh is the default
        self.assertEqual(list(THEMES), ["firouzeh", "yaqut", "minimal", "wall_glass", "wall_solid"])
        from app.settings import Settings
        from app import themes
        self.assertEqual(Settings().theme, "firouzeh")
        self.assertEqual(Settings().theme_mode, "auto")
        self.assertEqual(Settings().prayer_method, "qom")
        self.assertEqual(Settings().prayer_shown, ["fajr", "sunrise", "dhuhr", "sunset", "maghrib", "midnight"])
        self.assertFalse(Settings().show_indian)
        self.assertEqual(themes.resolve("rose_glass", "light").key, "firouzeh")
        self.assertTrue(themes.resolve("firouzeh", "dark").dark and themes.resolve("firouzeh", "dark").ornate)
        self.assertFalse(themes.resolve("minimal", "light").dark or themes.resolve("minimal", "light").ornate)
        # automatic light / dark: by sunrise and sunset at the place (Tehran)
        themes.set_location(35.6892, 51.3890, 3.5)
        self.assertFalse(themes.is_night(datetime(2026, 12, 22, 12, 0)))
        self.assertTrue(themes.is_night(datetime(2026, 12, 22, 21, 0)))
        self.assertTrue(themes.is_night(datetime(2026, 12, 22, 6, 30)))          # before sunrise (07:11)
        # settings saved before 1.5 switch once to the default + automatic; a later choice stays
        pth0 = Path(tempfile.mkdtemp()) / "s.json"
        pth0.write_text(json.dumps({"theme": "royal_dark", "design14": True, "prayer_isha": True, "accent": "#123456"}))
        st0 = SettingsStore(pth0)
        self.assertEqual((st0.data.theme, st0.data.theme_mode, st0.data.accent), ("firouzeh", "auto", ""))
        self.assertIn("isha", st0.data.prayer_shown)
        self.assertIn("midnight", st0.data.prayer_shown)
        self.assertFalse(st0.data.setup15)                                        # the first-run questions come once
        pth0.write_text(json.dumps({"theme": "minimal", "design15": True, "theme_mode": "dark"}))
        self.assertEqual((SettingsStore(pth0).data.theme, SettingsStore(pth0).data.theme_mode), ("minimal", "dark"))
        pth0.write_text(json.dumps({"theme": "gold_glass", "design15": True}))
        self.assertEqual(SettingsStore(pth0).data.theme, "firouzeh")
        # 1.6.2: the old default switches once to the new one; Yaqut chosen after that stays
        pth0.write_text(json.dumps({"theme": "yaqut", "design15": True, "theme_mode": "dark"}))
        st1 = SettingsStore(pth0)
        self.assertEqual((st1.data.theme, st1.data.theme_mode), ("firouzeh", "dark"))
        st1.data.theme = "yaqut"
        st1.save()
        self.assertEqual(SettingsStore(pth0).data.theme, "yaqut")
        pth0.write_text(json.dumps({"theme": "wall_solid", "design15": True}))
        self.assertEqual(SettingsStore(pth0).data.theme, "wall_solid")
        # 1.4.1: only the solar calendar's small dates by default; old settings switch once
        self.assertFalse(Settings().show_cal_hijri or Settings().show_cal_gregorian)
        pth0.write_text(json.dumps({"show_cal_hijri": True, "show_cal_gregorian": True, "design14": True}))
        self.assertFalse(SettingsStore(pth0).data.show_cal_hijri)
        pth0.write_text(json.dumps({"show_cal_hijri": True, "cals141": True, "design14": True}))
        self.assertTrue(SettingsStore(pth0).data.show_cal_hijri)
        for t in themes.VARIANTS.values():
            self.assertTrue(len(t.base) == 3 and len(t.text) == 4 and t.label and t.label_en)
        pth = Path(tempfile.mkdtemp()) / "s.json"
        pth.write_text(json.dumps({"square_corners": True}))
        self.assertEqual(SettingsStore(pth).data.corner_radius, 0)
        pth.write_text(json.dumps({"corner_radius": 99}))
        self.assertEqual(SettingsStore(pth).data.corner_radius, 30)


class TestOccasions(unittest.TestCase):
    def test_27_azar_1405(self):
        from app import occasions
        got = occasions.occasions_for(date(2026, 12, 18))          # Friday 27 Azar 1405 (Baad-e Saba shows these)
        for want in ("شهادت آیت‌الله دکتر محمد مفتح (۱۳۵۸ ه‍.ش)", "روز وحدت حوزه و دانشگاه",
                     "روز جهان عاری از خشونت و افراطی‌گری"):
            self.assertIn(want, got)
        self.assertEqual(len(got), 3)

    def test_rules_and_lunar(self):
        from app import occasions, jalali
        from app.hijri import hijri_to_date
        # eve of the last Wednesday of the year (Tuesday 26 Esfand 1404)
        self.assertIn("روز تکریم همسایگان (شب آخرین چهارشنبهٔ سال)", occasions.occasions_for(date(2026, 3, 17)))
        # second Friday of Mehr 1405 = 2 October 2026
        self.assertTrue(any("اردهال" in x for x in occasions.occasions_for(date(2026, 10, 2))))
        self.assertFalse(any("اردهال" in x for x in occasions.occasions_for(date(2026, 9, 25))))
        # Quds day: last Friday of Ramadan 1447
        quds = [d for d in (date(2026, 2, 18) + timedelta(days=i) for i in range(40))
                if "روز جهانی قدس (آخرین جمعهٔ رمضان)" in occasions.occasions_for(d)]
        self.assertEqual(len(quds), 1)
        self.assertEqual(quds[0].weekday(), 4)
        # lunar: 13 Rajab is Father's Day; Gregorian: 1 December World AIDS Day
        self.assertIn("روز پدر", occasions.occasions_for(hijri_to_date(1448, 7, 13)))
        self.assertIn("روز جهانی مبارزه با ایدز", occasions.occasions_for(date(2027, 12, 1)))
        # every day of 2026-2027 works, and none is a public-holiday duplicate
        d = date(2026, 1, 1)
        while d < date(2028, 1, 1):
            for x in occasions.occasions_for(d):
                self.assertNotIn(x, holidays.holidays_for(d))
            d += timedelta(days=1)
        for d in (date(622, 7, 7), date(622, 7, 19), date(3600, 12, 31)):     # the calendar's ends don't fail
            self.assertIsInstance(occasions.occasions_for(d), tuple)


class TestWallpaperTheme(unittest.TestCase):
    def test_dominant_colour_and_modes(self):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtGui import QColor, QImage, QPainter
        from app import themes
        img = QImage(200, 100, QImage.Format.Format_RGB32)
        img.fill(QColor(20, 60, 160))                      # mostly blue
        p = QPainter(img)
        p.fillRect(0, 0, 50, 100, QColor(240, 240, 240))   # a quarter is near white
        p.end()
        r, g, b = themes.dominant_color(img)
        self.assertTrue(b > 120 and b > r + 60 and b > g + 60, (r, g, b))
        lum = lambda t: 0.299 * t[0] + 0.587 * t[1] + 0.114 * t[2]
        self.assertEqual(themes.resolve("nope").key, "firouzeh")
        # 1.6: the two wallpaper themes, light and dark; readable text on every wallpaper colour
        try:
            for wall in ((20, 60, 160), (250, 240, 60), (128, 128, 128), (0, 0, 0), (255, 255, 255)):
                themes.set_wallpaper_color(wall)
                for key in ("wall_glass", "wall_solid"):
                    self.assertTrue(themes.follows_wall(key))
                    light, dark = themes.wallpaper_theme(key, False), themes.wallpaper_theme(key, True)
                    self.assertEqual((light.dark, dark.dark), (False, True))
                    self.assertEqual(light.glass, key == "wall_glass")
                    self.assertGreater(lum(light.base) - lum(light.text), 90)
                    self.assertGreater(lum(dark.text) - lum(dark.base), 90)
        finally:
            themes.set_wallpaper_color(None)
        self.assertFalse(themes.follows_wall("yaqut"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
