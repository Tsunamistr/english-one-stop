import sqlite3
import unittest
from datetime import date

from backend.app.api_errors import ApiError
from backend.app.database import SCHEMA
from backend.app.services import activity


class ActivityServiceTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def test_check_in_records_today_once_and_is_idempotent(self):
        first = activity.check_in(self.db)
        second = activity.check_in(self.db)
        today = date.today().isoformat()
        self.assertEqual(first["today"], today)
        self.assertEqual(first["total_days"], 1)
        self.assertEqual(first["current_streak"], 1)
        self.assertEqual(first["longest_streak"], 1)
        self.assertEqual(first["days"], [today])
        self.assertEqual(second["total_days"], 1)
        self.assertEqual(second["longest_streak"], 1)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM activity_days").fetchone()[0], 1)

    def test_streaks_track_longest_and_current_runs(self):
        for day in (
            "2026-12-01", "2026-12-02", "2026-12-03",
            "2026-12-05", "2026-12-06", "2026-12-07", "2026-12-08",
        ):
            activity.check_in(self.db, day)
        summary = activity.check_in(self.db, "2026-12-08")
        self.assertEqual(summary["current_streak"], 4)
        self.assertEqual(summary["longest_streak"], 4)
        self.assertEqual(summary["total_days"], 7)
        # A missed day resets the current streak without touching the longest one.
        summary = activity.check_in(self.db, "2026-12-10")
        self.assertEqual(summary["current_streak"], 1)
        self.assertEqual(summary["longest_streak"], 4)
        self.assertEqual(summary["total_days"], 8)
        # A later run can overtake the previous longest streak.
        activity.check_in(self.db, "2026-12-11")
        summary = activity.check_in(self.db, "2026-12-12")
        self.assertEqual(summary["current_streak"], 3)
        self.assertEqual(summary["longest_streak"], 4)
        activity.check_in(self.db, "2026-12-13")
        summary = activity.check_in(self.db, "2026-12-14")
        self.assertEqual(summary["current_streak"], 5)
        self.assertEqual(summary["longest_streak"], 5)

    def test_calendar_window_is_monday_first_and_keeps_older_days_in_totals(self):
        self.assertEqual(date.fromisoformat("2026-12-28").weekday(), 0)
        for day in ("2026-01-01", "2026-09-14", "2026-12-06", "2026-12-07", "2026-12-27", "2026-12-28"):
            activity.check_in(self.db, day)
        summary = activity.check_in(self.db, "2026-12-28")
        self.assertEqual(summary["weeks"], activity.WINDOW_WEEKS)
        self.assertEqual(summary["weeks"], 4)
        self.assertEqual(summary["window_start"], "2026-12-07")
        self.assertEqual(summary["window_end"], "2027-01-03")
        self.assertEqual(summary["total_days"], 6)
        self.assertEqual(summary["window_days"], 3)
        self.assertEqual(summary["days"], ["2026-12-07", "2026-12-27", "2026-12-28"])
        self.assertEqual(summary["month_days"], ["2026-12-06", "2026-12-07", "2026-12-27", "2026-12-28"])
        self.assertEqual(summary["current_streak"], 2)
        self.assertEqual(summary["longest_streak"], 2)

    def test_month_days_reset_at_calendar_month_boundary(self):
        for day in ("2026-01-31", "2026-02-01", "2026-02-02"):
            activity.check_in(self.db, day)
        summary = activity.check_in(self.db, "2026-02-02")
        self.assertEqual(summary["month_days"], ["2026-02-01", "2026-02-02"])
        january = activity.check_in(self.db, "2026-01-31")
        self.assertEqual(january["month_days"], ["2026-01-31"])

    def test_gapped_week_reports_longest_run_not_total_days(self):
        for day in ("2026-12-28", "2026-12-30", "2026-12-31", "2027-01-01"):
            activity.check_in(self.db, day)
        summary = activity.check_in(self.db, "2027-01-01")
        self.assertEqual(summary["total_days"], 4)
        self.assertEqual(summary["current_streak"], 3)
        self.assertEqual(summary["longest_streak"], 3)

    def test_year_days_returns_only_dates_in_requested_year(self):
        for day in ("2025-12-31", "2026-01-01", "2026-12-31", "2027-01-01"):
            activity.check_in(self.db, day)
        result = activity.year_days(self.db, 2026)
        self.assertEqual(result["year"], 2026)
        self.assertEqual(result["days"], ["2026-01-01", "2026-12-31"])
        self.assertEqual(activity.year_days(self.db, 2025)["days"], ["2025-12-31"])

    def test_invalid_day_is_rejected_with_error_code(self):
        for value in ("2026-02-30", "20261228", "2026-1-1", "not-a-date", "2026-W01-1"):
            with self.assertRaises(ApiError) as caught:
                activity.check_in(self.db, value)
            self.assertEqual(caught.exception.code, "activity_day_invalid")


if __name__ == "__main__":
    unittest.main()
