import datetime as dt

from django.test import SimpleTestCase

from saas.rules import add_months, add_workdays, contains_card_data


class RuleTests(SimpleTestCase):
    def test_card_guard(self):
        self.assertTrue(contains_card_data('card 4111 1111 1111 1111'))
        self.assertTrue(contains_card_data('4111-1111-1111-1111'))
        self.assertTrue(contains_card_data('my CVV: 123'))
        self.assertFalse(contains_card_data('Invoice INV-00012, payment PAY-00003'))
        self.assertFalse(contains_card_data('Phone 0300 1234567'))
        self.assertFalse(contains_card_data('1234 5678 9012 3456'), 'fails Luhn')

    def test_working_days_skip_weekends_and_holidays(self):
        # Friday 7 Aug 2026 + 7 working days, with Independence Day (Fri 14 Aug) off → Wed 19 Aug.
        start = dt.datetime(2026, 8, 7, 10, 0)
        self.assertEqual(add_workdays(start, 7, {dt.date(2026, 8, 14)}).date(), dt.date(2026, 8, 19))
        self.assertEqual(add_workdays(start, 1).date(), dt.date(2026, 8, 10))

    def test_month_arithmetic_clamps_to_month_end(self):
        self.assertEqual(add_months(dt.date(2026, 1, 31), 1), dt.date(2026, 2, 28))
        self.assertEqual(add_months(dt.date(2027, 3, 15), 12), dt.date(2028, 3, 15))
