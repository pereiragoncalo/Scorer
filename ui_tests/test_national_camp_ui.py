from unittest import TestCase
from unittest.mock import patch
from kivy.core.window import Window

from match_preparation import competition_name
from test_menus import isolated_game, settle
from world_competitions import Tournament


def prepare_final(game):
    career = game.career
    career.accept_starting_offer(career.offers[0])
    career.attend_coach_meeting()
    career._ensure_competitions()
    nations = career.world_competitions.nations
    actor = 'nation:' + career.nationality
    opponent = next(uid for uid in nations if uid != actor)
    cup = Tournament('euro', 'European Championship', [nations[actor], nations[opponent]],
                     seed=17, kind='knockout', national=True)
    career.world_competitions.tournaments[cup.key] = cup
    row = cup.fixtures[0]
    token = f"world|euro|{row['id']}"
    career.preparation_token = token
    return token, career._competition_club(cup.teams[row['home']]), career._competition_club(cup.teams[row['away']])


class NationalCampUITest(TestCase):
    def test_final_team_talk_training_and_competition_name(self):
        with patch('edition.WORLD_BUILD', True), isolated_game() as game:
            match = prepare_final(game)
            career = game.career
            old_club_meeting = career.coach_state['meeting'].copy()
            with patch.object(career, 'next_match', return_value=match):
                game.view = 'hub'
                game.draw()
                settle()
                self.assertEqual(game.view, 'coach')
                self.assertTrue(game._menu.body.portrait.source.endswith('/finals_talk.png'))
                self.assertTrue(career.attend_coach_meeting())
                self.assertEqual(career.coach_state['meeting'], old_club_meeting)
                game.view = 'training'
                game.draw()
                settle()
                self.assertTrue(game._menu.body.room.source.endswith('/national_camp.png'))
                game.shot_context = 'training'
                self.assertEqual(game._stadium_context()['home'].uid, 'nation:' + career.nationality)
                game.shot_context = ''
                for size in ((820, 400), (480, 320)):
                    previous = Window.size
                    try:
                        Window.size = size
                        game.size = size
                        game.view = 'hub'
                        game.draw()
                        settle()
                        title = competition_name(career, match, game.i18n)
                        self.assertTrue(any(title in getattr(w, 'text', '') for w in game._menu.walk()))
                    finally:
                        Window.size = previous
