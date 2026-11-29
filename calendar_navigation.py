"""Find the next playable fixture in the displayed calendar without advancing it."""


def upcoming_row(entries, today, national_team_eligible):
    candidates = []
    for index, entry in enumerate(entries):
        if entry.get('played') or entry.get('pending') or entry.get('date', '') < today:
            continue
        if entry.get('national'):
            selection = entry.get('selection')
            if selection == 'Not selected' or (selection == 'Selection pending' and not national_team_eligible):
                continue
        # On the same day the match dispatcher gives tournament fixtures priority.
        competition = entry.get('competition_key', '')
        candidates.append((entry['date'], not competition, competition, index))
    return min(candidates)[-1] if candidates else None
