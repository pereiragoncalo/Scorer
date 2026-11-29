import unittest

from calendar_navigation import upcoming_row


class CalendarNavigationTests(unittest.TestCase):
    def test_skips_history_pending_draws_and_rejected_callups(self):
        entries = [
            {'date': '2026-09-12', 'played': True},
            {'date': '2026-09-14'},
            {'date': '2026-09-16', 'pending': True},
            {'date': '2026-09-17', 'national': True, 'selection': 'Not selected'},
            {'date': '2026-09-18', 'national': True, 'selection': 'Selection pending'},
            {'date': '2026-09-19'},
            {'date': '2026-09-19', 'competition_key': 'uel'},
        ]
        self.assertEqual(upcoming_row(entries, '2026-09-15', national_team_eligible=False), 6)
        self.assertEqual(upcoming_row(entries, '2026-09-15', national_team_eligible=True), 4)
        self.assertIsNone(upcoming_row(entries, '2026-09-20', national_team_eligible=True))

    def test_confirmed_callup_still_counts_if_eligibility_changes(self):
        entries = [{'date': '2026-09-17', 'national': True, 'selection': 'Called up'}]
        self.assertEqual(upcoming_row(entries, '2026-09-17', national_team_eligible=False), 0)
