import unittest
from datetime import date

from src.dates import resolve_period

TODAY = date(2026, 12, 24)


class TestResolvePeriod(unittest.TestCase):
    def test_new_city_starts_from_2021(self):
        self.assertEqual(
            resolve_period(None, today=TODAY),
            (date(2021, 1, 1), date(2026, 12, 17)))

    def test_loaded_city_starts_7_days_before_last_date(self):
        self.assertEqual(
            resolve_period(date(2026, 12, 10), today=TODAY),
            (date(2026, 12, 3), date(2026, 12, 17)))

    def test_start_can_cross_into_previous_year(self):
        start, _ = resolve_period(date(2026, 1, 3), today=TODAY)
        self.assertEqual(start, date(2025, 12, 27))

    def test_start_date_argument_overrides_last_date(self):
        start, end = resolve_period(
            date(2026, 12, 10), start_date=date(2023, 5, 1), today=TODAY)
        self.assertEqual((start, end), (date(2023, 5, 1), date(2026, 12, 17)))

    def test_end_date_argument_overrides_default(self):
        start, end = resolve_period(None, end_date=date(2021, 1, 31), today=TODAY)
        self.assertEqual((start, end), (date(2021, 1, 1), date(2021, 1, 31)))

    def test_start_equal_to_end_is_allowed(self):
        day = date(2024, 2, 29)
        self.assertEqual(
            resolve_period(None, start_date=day, end_date=day, today=TODAY), (day, day))

    def test_start_after_end_is_rejected(self):
        with self.assertRaises(ValueError):
            resolve_period(date(2026, 12, 10), end_date=date(2023, 1, 1), today=TODAY)


if __name__ == "__main__":
    unittest.main()
