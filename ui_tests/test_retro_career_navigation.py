import unittest
from pathlib import Path
from unittest.mock import patch

from kivy.uix.button import Button

from career_life import ITEMS
from test_menus import isolated_game, settle


class RetroCareerNavigationTests(unittest.TestCase):
    def test_standings_opens_competition_choices_before_selecting_a_table(self):
        with patch('edition.WORLD_BUILD', True), isolated_game() as game:
            career = game.career
            career.accept_starting_offer(career.offers[0])
            career.attend_coach_meeting()
            game._activate_ui('standings')
            settle()
            screen = game._menu.body
            popup = game._standings_picker
            key, cup = next((key, cup) for key, cup in screen.entries if key.startswith('domestic:'))
            title = screen.title(key, cup)
            choice = next(widget for widget in popup.walk() if isinstance(widget, Button) and widget.text == title)
            choice.dispatch('on_release')
            settle()
            self.assertIsNone(game._standings_picker)
            self.assertEqual(game._menu.body.key, key)
            self.assertTrue(game._menu.body.table.rows)

    def test_calendar_opens_on_next_fixture_and_keeps_manual_navigation(self):
        with isolated_game() as game:
            career = game.career
            career.accept_starting_offer(career.offers[0])
            career.attend_coach_meeting()
            game.size = (640, 360)
            entries = [dict(date=career.current_date.isoformat(), home='Old home', away='Old away',
                            status='1-0', played=True) for _ in range(17)]
            entries.append(dict(date=career.current_date.isoformat(), home='Next home', away='Next away',
                                status='Matchweek 18', played=False))
            with patch.object(career, 'calendar_entries', return_value=entries):
                game.view = 'calendar'
                game.draw()
                settle()
                table = game._menu.body
                self.assertGreater(table.page, 0)
                self.assertIn(table.rows[17], table.visible_rows)
                table.move(-1)
                self.assertNotIn(table.rows[17], table.visible_rows)
                table.move(1)
                self.assertIn(table.rows[17], table.visible_rows)

    def test_every_catalogue_item_has_distinct_art(self):
        artwork = [Path(f'assets/lifestyle/{key}.png').read_bytes() for key, *_ in ITEMS]
        self.assertEqual(len(set(artwork)), len(ITEMS))
