"""Presentation and identity for the fixture selected by the career scheduler."""
from international_calendar import FINALS


def tournament(career, token):
    if token.startswith('world|') and career.world_competitions:
        return career.world_competitions.tournaments.get(token.split('|', 2)[1])
    return None


def competition_name(career, fixture, loc):
    token = fixture[0]
    cup = tournament(career, token)
    if cup:
        return loc.competition(career, cup.title)
    if token == 'cup':
        return loc.competition(career, career.cup_name, career.current_league.country)
    return loc.league(career, career.current_league)


def national_camp(career):
    token = getattr(career, 'preparation_token', '')
    cup = tournament(career, token)
    return cup if cup and cup.national else None


def finals_camp(career):
    cup = national_camp(career)
    if not cup:
        return False
    if cup.key in FINALS:
        return True
    if cup.key == 'nations_a':
        fixture_id = career.preparation_token.split('|', 2)[2]
        return any(f['id'] == fixture_id and f['stage'] in ('Last 4', 'Final') for f in cup.fixtures)
    return False
