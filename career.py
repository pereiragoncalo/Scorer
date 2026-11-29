"""Original Striker simulation and career, importable without Kivy."""
from __future__ import annotations
import honours
from match_moments import clean_moments
from coach import CoachCareer, fresh_state, clean_state, clean_appearance, REQUIRED as COACH_REQUIRED
import newspaper


import json
import copy
import hashlib
from functools import lru_cache
import math
import os
import random
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Optional, Protocol


import tempfile
import sys

from domestic_rules import division_depth, uses_simplified_model, exchange_three

GAME_VERSION = 47
GRAVITY = 9.81
GOAL_WIDTH = 7.32
GOAL_HEIGHT = 2.44
GOAL_DEPTH = 2.65
VEIL_TOP_DEPTH = 0.55
VEIL_GROUND_SLACK = 0.50
VEIL_TOUCH_DEPTH = GOAL_DEPTH - VEIL_GROUND_SLACK
VEIL_SAG = 0.28
VEIL_SLOPE_LENGTH = math.hypot(
    VEIL_TOUCH_DEPTH - VEIL_TOP_DEPTH, GOAL_HEIGHT
)
VEIL_PATH_LENGTH = VEIL_TOP_DEPTH + VEIL_SLOPE_LENGTH + VEIL_GROUND_SLACK
NET_RIPPLE_DURATION = 1.55
PHYSICS_STEP = 1.0 / 120.0
POST_RADIUS = 0.060
BALL_RADIUS = 0.115
START_Y = 10.0
GOALKEEPER_Y = 0.85
GOALKEEPER_SCALE = 0.80
PLAYER_SCALE = 0.76
FIELD_PLAYER_SCALE = 0.72
HEADER_BALL_HEIGHT = 2.0
STAND_CONCRETE = (0.20, 0.22, 0.21, 1.0)
STAND_RISER = (0.145, 0.165, 0.155, 1.0)
STAND_TREAD = (0.245, 0.265, 0.250, 1.0)
STAND_EDGE = (0.34, 0.37, 0.35, 0.86)
STAND_RAIL = (0.66, 0.69, 0.65, 0.92)
STAND_ROOF = (0.075, 0.095, 0.095, 1.0)
STAND_ROWS = 13
STAND_CORNER_X = 36.20
STAND_FRONT_Y = -3.95
STAND_ROW_DEPTH = 0.92
STAND_TREAD_DEPTH = 0.84
STAND_ROW_RISE = 0.42


SHOT_ORIGINS = (
    (0.0, 7.0),
    (-6.0, 8.0),
    (6.0, 8.0),
    (-15.0, 7.0),
    (15.0, 7.0),
    (-18.0, 5.0),
    (18.0, 5.0),
    (0.0, 11.0),
    (-5.5, 12.5),
    (5.5, 12.5),
    (-10.0, 15.0),
    (10.0, 15.0),
    (-3.5, 18.0),
    (3.5, 18.0),
    (-6.0, 4.6),
    (0.0, 4.9),
    (6.0, 4.6),
)


HEADER_ORIGINS = (
    (-6.2, 4.2),
    (-3.1, 4.8),
    (0.0, 4.6),
    (3.1, 4.8),
    (6.2, 4.2),
)


PENALTY_ORIGIN = (0.0, 11.0)
# FA Cup 2026/27: clubes de League One/League Two entram na 1.ª ronda
# proper; Premier League e Championship entram na 3.ª ronda proper. As semanas
# são calculadas a partir do calendário interno, que começa em 12 Jul 2026.
CUP_WEEKS = (17, 21, 26, 31, 34, 38, 41, 45)
CUP_ROUNDS = (
    'ROUND 1',
    'ROUND 2',
    'ROUND 3',
    'ROUND 4',
    'ROUND 5',
    'QUARTER-FINAL',
    'SEMI-FINAL',
    "FINAL",
)


FREE_KICK_ORIGINS = (
    (-10.5, 20.0), (-6.0, 19.0), (-2.5, 18.5), (0.0, 19.5),
    (2.5, 18.5), (6.0, 19.0), (10.5, 20.0), (-8.0, 23.0),
    (8.0, 23.0), (-4.0, 25.0), (4.0, 25.0),
)


# Nomes reais usados pelo sorteio da FA Cup para evitar os clubes-placeholder
# gerados pelo simulador mundial. Nas rondas 1-2 só entram equipas elegíveis
# das divisões inferiores; a partir da 3.ª entram também PL/Championship.
FA_CUP_EARLY_REAL_CLUBS = (
    "Ashford Rovers", "Bexley Athletic", "Cedarbridge FC", "Dunwich Town",
    "Eastmere United", "Foxley Rovers", "Greyford City", "Highmoor Athletic",
    "Ironvale FC", "Kingsport Town", "Larkspur United", "Moorfield Rovers",
    "Northgate City", "Oakminster FC", "Pinehurst Athletic", "Queensbridge Town",
    "Redhaven Rovers", "Stonebridge United", "Thornfield FC", "Upton Vale",
    "Westmere City", "Yarrow Athletic", "Brookchester FC", "Ravenford Town",
)
FA_CUP_BIG_REAL_CLUBS = (
    "North London FC", "Manchester Sky", "Mersey Reds", "West London Blues",
    "Manchester Reds", "North London Whites", "Birmingham Lions", "Bristol Harbour",
    "Leicester Foxes FC", "South Coast FC", "Sheffield Steel", "Tyne United",
)


# Câmara de bancada central: 12 m para lá da linha lateral, no alinhamento
# do meio-campo e cerca de 9,5 m acima do relvado.
CAMERA_POSITION = (-46.0, 52.5, 9.5)
CAMERA_TARGET = (0.0, 5.0, 1.0)
# Campo de visão suficientemente largo para incluir remates junto às duas
# linhas de fundo sem abandonar a bancada central.
CAMERA_VERTICAL_FOV = 17.0




def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))




def length3(x: float, y: float, z: float) -> float:
    return math.sqrt(x * x + y * y + z * z)




def dot3(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]




def subtract3(
    a: tuple[float, float, float], b: tuple[float, float, float]
) -> tuple[float, float, float]:
    return a[0] - b[0], a[1] - b[1], a[2] - b[2]




def cross3(
    a: tuple[float, float, float], b: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )




def normalize3(vector: tuple[float, float, float]) -> tuple[float, float, float]:
    size = length3(*vector)
    if size < 1e-9:
        return 0.0, 0.0, 0.0
    return vector[0] / size, vector[1] / size, vector[2] / size




CAMERA_FORWARD = normalize3(subtract3(CAMERA_TARGET, CAMERA_POSITION))
CAMERA_RIGHT = normalize3(cross3(CAMERA_FORWARD, (0.0, 0.0, 1.0)))
CAMERA_UP = normalize3(cross3(CAMERA_RIGHT, CAMERA_FORWARD))




@dataclass
class Ball:
    x: float = 0.0
    y: float = START_Y
    z: float = BALL_RADIUS
    vx: float = 0.0
    vy: float = 0.0
    vz: float = 0.0
    radius: float = BALL_RADIUS
    active: bool = False
    crossed_goal: bool = False
    goalkeeper_touched: bool = False
    post_cooldown: float = 0.0
    player_cooldown: float = 0.0
    net_cooldown: float = 0.0


    def reset(
        self,
        x: float = 0.0,
        y: float = START_Y,
        z: Optional[float] = None,
    ) -> None:
        self.x = x
        self.y = y
        self.z = self.radius if z is None else z
        self.vx = self.vy = self.vz = 0.0
        self.active = False
        self.crossed_goal = False
        self.goalkeeper_touched = False
        self.post_cooldown = 0.0
        self.player_cooldown = 0.0
        self.net_cooldown = 0.0


    @property
    def speed(self) -> float:
        return length3(self.vx, self.vy, self.vz)




@dataclass
class NetRipple:
    surface: str
    u: float
    v: float
    amplitude: float
    age: float = 0.0




@dataclass
class FieldPlayer:
    x: float
    y: float
    team: str
    phase: float




# ---------------------------------------------------------------------------
# Modo carreira
# ---------------------------------------------------------------------------


FREE_LEAGUE_KEY = "England|4"


def sanitize_local_display_name(value: object, *, limit: int = 48) -> str:
    """Keep local editor names short, printable and inert."""
    raw = str(value or "").strip()
    cleaned = "".join(
        ch for ch in raw
        if (ch.isalnum() or ch in " -.'&") and ch not in "\r\n\t"
    )
    cleaned = " ".join(cleaned.split())[:limit].strip(" .'-&")
    if len(cleaned) < 2:
        raise ValueError("name must contain at least two safe characters")
    return cleaned


def capitalise_player_initials(name: str) -> str:
    """Uppercase word initials without changing internal spelling (e.g. McDonald)."""
    return " ".join(word[:1].upper() + word[1:] for word in name.split(" "))


class EntitlementProvider(Protocol):
    """Production entitlement source contract; billing implementation arrives later."""

    def has_world_access(self) -> bool:
        ...

    def restore_world_access(self) -> bool:
        """Re-query durable ownership and return the resulting WORLD state."""
        ...


class FreeEntitlementProvider:
    """Fail-safe provider used until verified WORLD ownership exists."""

    __slots__ = ()

    def has_world_access(self) -> bool:
        return False

    def restore_world_access(self) -> bool:
        return False


class EntitlementManager:
    """Single fail-closed gateway between gameplay and ownership providers.

    Test/fake providers deliberately live outside this release source file so they
    cannot be enabled by a save edit, local flag, environment variable or hidden UI.
    """

    __slots__ = ("_provider",)

    def __init__(self, provider: Optional[EntitlementProvider] = None) -> None:
        self._provider = provider or FreeEntitlementProvider()

    @property
    def world_unlocked(self) -> bool:
        try:
            return self._provider.has_world_access() is True
        except Exception:
            return False

    def restore_world_access(self) -> bool:
        try:
            restore = getattr(self._provider, "restore_world_access", None)
            if not callable(restore):
                return False
            restored = restore() is True
            return restored and self.world_unlocked
        except Exception:
            return False


LEAGUE_TWO_2026 = (
    "Ashford Rovers", "Bexley Athletic", "Cedarbridge FC", "Dunwich Town",
    "Eastmere United", "Foxley Rovers", "Greyford City", "Highmoor Athletic",
    "Ironvale FC", "Kingsport Town", "Larkspur United", "Moorfield Rovers",
    "Northgate City", "Oakminster FC", "Pinehurst Athletic", "Queensbridge Town",
    "Redhaven Rovers", "Stonebridge United", "Thornfield FC", "Upton Vale",
    "Westmere City", "Yarrow Athletic", "Brookchester FC", "Ravenford Town",
)


# Profundidade das pirâmides nacionais europeias. Apenas entram escalões
# nacionais; campeonatos distritais/regionais ficam deliberadamente de fora.
EUROPE_PYRAMID_DEPTH = {
    "Albania": 2, "Andorra": 2, "Armenia": 2, "Austria": 2,
    "Azerbaijan": 2, "Belarus": 2, "Belgium": 3,
    "Bosnia and Herzegovina": 2, "Bulgaria": 2, "Croatia": 2,
    "Cyprus": 2, "Czechia": 3, "Denmark": 3, "England": 5,
    "Estonia": 2, "Faroe Islands": 2, "Finland": 3, "France": 3,
    "Georgia": 2, "Germany": 3, "Gibraltar": 2, "Greece": 2,
    "Hungary": 2, "Iceland": 3, "Israel": 2, "Italy": 3,
    "Kazakhstan": 2, "Kosovo": 2, "Latvia": 2, "Liechtenstein": 1,
    "Lithuania": 2, "Luxembourg": 2, "Malta": 2, "Moldova": 2,
    "Montenegro": 2, "Netherlands": 2, "North Macedonia": 2,
    "Northern Ireland": 2, "Norway": 3, "Poland": 3, "Portugal": 4,
    "Republic of Ireland": 2, "Romania": 3, "Russia": 3,
    "San Marino": 1, "Scotland": 4, "Serbia": 2, "Slovakia": 2,
    "Slovenia": 2, "Spain": 3, "Sweden": 3, "Switzerland": 2,
    "Turkey": 3, "Ukraine": 2, "Wales": 2,
}


EUROPE_COUNTRIES = tuple(EUROPE_PYRAMID_DEPTH)
SOUTH_AMERICA_COUNTRIES = tuple(
    "Argentina|Bolivia|Brazil|Chile|Colombia|Ecuador|Paraguay|Peru|Uruguay|Venezuela".split("|")
)
NORTH_AMERICA_COUNTRIES = tuple(
    "Anguilla|Antigua and Barbuda|Aruba|Bahamas|Barbados|Belize|Bermuda|British Virgin Islands|Canada|Cayman Islands|Costa Rica|Cuba|Curacao|Dominica|Dominican Republic|El Salvador|Grenada|Guatemala|Guyana|Haiti|Honduras|Jamaica|Mexico|Montserrat|Nicaragua|Panama|Puerto Rico|Saint Kitts and Nevis|Saint Lucia|Saint Vincent and the Grenadines|Suriname|Trinidad and Tobago|Turks and Caicos Islands|United States|US Virgin Islands".split("|")
)
ASIA_COUNTRIES = tuple(
    "Afghanistan|Australia|Bahrain|Bangladesh|Bhutan|Brunei|Cambodia|China|Chinese Taipei|Guam|Hong Kong|India|Indonesia|Iran|Iraq|Japan|Jordan|Kuwait|Kyrgyzstan|Laos|Lebanon|Macau|Malaysia|Maldives|Mongolia|Myanmar|Nepal|North Korea|Northern Mariana Islands|Oman|Pakistan|Palestine|Philippines|Qatar|Saudi Arabia|Singapore|South Korea|Sri Lanka|Syria|Tajikistan|Thailand|Timor-Leste|Turkmenistan|United Arab Emirates|Uzbekistan|Vietnam|Yemen".split("|")
)
AFRICA_COUNTRIES = tuple(
    "Algeria|Angola|Benin|Botswana|Burkina Faso|Burundi|Cameroon|Cape Verde|Central African Republic|Chad|Comoros|Congo|DR Congo|Djibouti|Egypt|Equatorial Guinea|Eritrea|Eswatini|Ethiopia|Gabon|Gambia|Ghana|Guinea|Guinea-Bissau|Ivory Coast|Kenya|Lesotho|Liberia|Libya|Madagascar|Malawi|Mali|Mauritania|Mauritius|Morocco|Mozambique|Namibia|Niger|Nigeria|Rwanda|Sao Tome and Principe|Senegal|Seychelles|Sierra Leone|Somalia|South Africa|South Sudan|Sudan|Tanzania|Togo|Tunisia|Uganda|Zambia|Zimbabwe".split("|")
)
OCEANIA_COUNTRIES = tuple(
    "American Samoa|Cook Islands|Fiji|New Caledonia|New Zealand|Papua New Guinea|Samoa|Solomon Islands|Tahiti|Tonga|Vanuatu".split("|")
)
WORLD_COUNTRIES = (
    EUROPE_COUNTRIES + SOUTH_AMERICA_COUNTRIES + NORTH_AMERICA_COUNTRIES
    + ASIA_COUNTRIES + AFRICA_COUNTRIES + OCEANIA_COUNTRIES
)


DIVISION_NAMES = {
    "England": ("England Division 1", "England Division 2", "England Division 3", "England Division 4", "England Division 5"),
    "Portugal": ("Portugal Division 1", "Portugal Division 2", "Portugal Division 3", "Portugal Division 4"),
    "Spain": ("Spain Division 1", "Spain Division 2", "Spain Division 3"),
    "Germany": ("Germany Division 1", "Germany Division 2", "Germany Division 3"),
    "Italy": ("Italy Division 1", "Italy Division 2", "Italy Division 3"),
    "France": ("France Division 1", "France Division 2", "France Division 3"),
    "Netherlands": ("Netherlands Division 1", "Netherlands Division 2"),
    "Scotland": ("Scotland Division 1", "Scotland Division 2", "Scotland Division 3", "Scotland Division 4"),
    "Belgium": ("Belgium Division 1", "Belgium Division 2", "Belgium Division 3"),
    "Turkey": ("Turkey Division 1", "Turkey Division 2", "Turkey Division 3"),
}


NATIONAL_CUP_NAMES = {
    "England": "England National Cup",
    "Portugal": "Portugal National Cup",
    "Spain": "Spain National Cup",
    "Germany": "Germany National Cup",
    "Italy": "Italy National Cup",
    "France": "France National Cup",
    "Netherlands": "Netherlands National Cup",
    "Scotland": "Scotland National Cup",
    "Belgium": "Belgium National Cup",
    "Turkey": "Turkey National Cup",
}


FAMOUS_CLUBS = {
    "England": ("North London FC", "Manchester Sky", "Mersey Reds", "West London Blues", "Manchester Reds", "North London Whites"),
    "Portugal": ("Lisbon Eagles", "Lisbon Lions", "Porto Dragons", "Braga Warriors", "Guimaraes Castle", "Minho FC"),
    "Spain": ("Madrid Whites", "Catalonia Stars", "Madrid Stripes", "Basque Lions", "Yellow Coast FC", "San Sebastian Blue"),
    "Germany": ("Munich Reds", "Dortmund Gold", "Rhine Works", "Leipzig Bulls FC", "Frankfurt Eagles", "Swabia FC"),
    "Italy": ("Milan Blue", "Milan Red", "Turin Stripes", "Naples Blue", "Rome Wolves", "Bergamo Blue"),
    "France": ("Paris Blue", "Marseille Coast", "Monaco Red", "Lyon FC", "Lille Red", "Lens Gold"),
    "Netherlands": ("Amsterdam FC", "Eindhoven FC", "Rotterdam FC", "Alkmaar FC", "Twente FC", "Utrecht FC"),
    "Scotland": ("Glasgow Green", "Glasgow Blue", "Aberdeen Red", "Edinburgh Maroon", "Edinburgh Green", "Dundee Orange"),
    "Brazil": ("Rio Red", "Sao Paulo Green", "Sao Paulo Black", "Sao Paulo Tricolor", "Rio Tricolor", "Porto Alegre Blue"),
    "Argentina": ("Buenos Aires Red", "Buenos Aires Blue", "Avellaneda Sky", "Avellaneda Red", "Boedo FC", "Liniers FC"),
    "United States": ("Miami Pink", "Los Angeles Gold", "Seattle Green", "Atlanta Red", "New York Sky", "Columbus Gold"),
    "Saudi Arabia": ("Riyadh Blue", "Riyadh Gold", "Jeddah Tigers", "Jeddah Green", "Dammam FC", "Riyadh White"),
}


# Free kit palettes stay generic. World colour references live in world_clubs.py; no official logos.
CLUB_KIT_HEX: dict[str, tuple[str, str, str, str]] = {}




def division_name(country: str, tier: int) -> str:
    if country == "England" and tier == 4:
        return "Scorer League"
    names = DIVISION_NAMES.get(country, ())
    if 0 < tier <= len(names):
        return names[tier - 1]
    return f"{country} Division {tier}"




def national_cup_name(country: str) -> str:
    return NATIONAL_CUP_NAMES.get(country, f"{country} National Cup")




def hex_rgba(value: str) -> tuple[float, float, float, float]:
    clean = value.lstrip("#")
    return (
        int(clean[0:2], 16) / 255.0,
        int(clean[2:4], 16) / 255.0,
        int(clean[4:6], 16) / 255.0,
        1.0,
    )




def club_kit(
    club_name: str,
) -> tuple[
    tuple[float, float, float, float],
    tuple[float, float, float, float],
    tuple[float, float, float, float],
    tuple[float, float, float, float],
]:
    saved = CLUB_KIT_HEX.get(club_name)
    if saved:
        return tuple(hex_rgba(value) for value in saved)  # type: ignore[return-value]
    palettes = (
        ("#176FC1", "#FFFFFF", "#176FC1", "#FFFFFF"),
        ("#D71920", "#FFFFFF", "#D71920", "#FFFFFF"),
        ("#188D4B", "#111111", "#188D4B", "#FFFFFF"),
        ("#F4B41A", "#111111", "#F4B41A", "#111111"),
        ("#7A263A", "#FFFFFF", "#7A263A", "#FFFFFF"),
        ("#FFFFFF", "#111111", "#FFFFFF", "#176FC1"),
    )
    digest = hashlib.sha256(club_name.encode("utf-8")).digest()
    chosen = palettes[digest[0] % len(palettes)]
    return tuple(hex_rgba(value) for value in chosen)  # type: ignore[return-value]




def poisson_goal(rng: random.Random, mean: float) -> int:
    """Poisson pequeno sem dependências externas, limitado a 8 golos."""
    limit = math.exp(-max(0.05, mean))
    product = 1.0
    value = 0
    while product > limit and value < 9:
        value += 1
        product *= rng.random()
    return value - 1




# League Two 2022/23–2024/25 pooled goals: 4316 / 1656 fixtures.
# Aggregated reference and reproducible sources: docs/REALISM_0.6.17.md.
MATCH_HOME_GOALS = 1.43
MATCH_AWAY_GOALS = 1.18
CLEAR_CHANCE_CONVERSION = 0.51
HARD_CHANCE_CONVERSION = 0.20


def realistic_goal_means(home_rating: float, away_rating: float, *, rating_scale=18.0, neutral=False) -> tuple[float, float]:
    """Share an empirical goal budget by quality without capping actual scores."""
    home_advantage = 0.0 if neutral else math.log(MATCH_HOME_GOALS / MATCH_AWAY_GOALS)
    advantage = home_advantage + (home_rating - away_rating) / rating_scale
    home_share = 1.0 / (1.0 + math.exp(-clamp(advantage, -4.0, 4.0)))
    total = MATCH_HOME_GOALS + MATCH_AWAY_GOALS
    return total * home_share, total * (1.0 - home_share)


def expected_highlight_goals(chances: int, clear_probability: float, penalty_probability: float = 0.0, *, clear_conversion: float = CLEAR_CHANCE_CONVERSION) -> float:
    if chances <= 0:
        return 0.0
    penalty = clamp(penalty_probability, 0.0, 1.0)
    clear = clamp(clear_probability, 0.0, 1.0) * (1.0-penalty if chances==1 else 1.0)
    return (chances * HARD_CHANCE_CONVERSION
            + clear * (clear_conversion - HARD_CHANCE_CONVERSION)
            + penalty * (0.65 - HARD_CHANCE_CONVERSION))


def teammate_goal_mean(team_mean: float, personal_mean: float, *, world: bool) -> float:
    # Interactive chances represent one player. In World they can replace only
    # that player's share of the attack, even when the team is an underdog.
    reservation=min(personal_mean,team_mean*.40) if world else personal_mean
    return max(.05,team_mean-reservation)


def ensure_club_uid(club):
    if not club.uid:
        club.uid = hashlib.sha256(f'{club.country}:{club.tier}:{club.name}'.encode()).hexdigest()[:20]
    return club.uid


@lru_cache(maxsize=2048)
def fictional_club_names(country, tier, count):
    first = ('Amber', 'Birch', 'Cedar', 'Dawn', 'Elm', 'Fern', 'Glen', 'Hazel', 'Iron', 'Juniper', 'Kings', 'Lark', 'Moor', 'North', 'Oak', 'Pine')
    second = ('brook', 'crest', 'dale', 'field', 'ford', 'gate', 'haven', 'hill', 'mere', 'mont', 'ridge', 'shore', 'vale', 'view', 'well', 'wick')
    endings = (' Athletic', ' City', ' FC', ' Rovers', ' Town', ' United', ' Rangers', ' Wanderers')
    reserved = set(FAMOUS_CLUBS.get(country, ())) | (set(LEAGUE_TWO_2026) if country == 'England' else set())
    pool = [a+b+c for a in first for b in second for c in endings if a+b+c not in reserved]
    random.Random(country).shuffle(pool)
    return pool[(tier-1)*24:(tier-1)*24+count]


@dataclass
class CareerClub:
    name: str
    country: str
    league: str
    tier: int
    rating: float
    uid: str = ""
    played: int = 0
    won: int = 0
    drawn: int = 0
    lost: int = 0
    goals_for: int = 0
    goals_against: int = 0
    points: int = 0


    @property
    def goal_difference(self) -> int:
        return self.goals_for - self.goals_against


    def add_result(self, scored: int, conceded: int) -> None:
        self.played += 1
        self.goals_for += scored
        self.goals_against += conceded
        if scored > conceded:
            self.won += 1
            self.points += 3
        elif scored == conceded:
            self.drawn += 1
            self.points += 1
        else:
            self.lost += 1




@dataclass(frozen=True)
class OpponentChanceProfile:
    pressure: float
    max_chances: int
    clear_chance_probability: float


@dataclass
class WorldLeague:
    country: str
    name: str
    tier: int
    clubs: list[CareerClub]
    round_index: int = 0
    scorer_goals: dict[str, int] = field(default_factory=dict)
    schedule_version: int = 4
    format_key: str = ""
    format_groups: Optional[list] = None
    schedule_variant: int = 0


    @property
    def key(self) -> str:
        return f"{self.country}|{self.tier}"


    @property
    def total_rounds(self) -> int:
        if self.format_key:
            from domestic_formats import total_rounds
            return total_rounds(self)
        count = len(self.clubs)
        if count < 2:
            return 0
        return (count if self.schedule_version >= 2 and count % 2 else count - 1) * 2


    def table(self) -> list[CareerClub]:
        if self.format_key:
            from domestic_formats import table
            return table(self)
        return sorted(
            self.clubs,
            key=lambda club: (
                club.points, club.goal_difference, club.goals_for, club.rating
            ),
            reverse=True,
        )


    def pairings(self, round_number: Optional[int] = None) -> list[tuple[CareerClub, CareerClub]]:
        if self.format_key:
            from domestic_formats import pairings
            return pairings(self,self.round_index if round_number is None else round_number)
        count = len(self.clubs)
        requested = self.round_index if round_number is None else round_number
        if self.schedule_version>=4:
            from mirrored_schedule import supported
            from alternating_schedule import pairings
            if supported(count):return pairings(self.clubs,requested,variant=self.schedule_variant)
        if self.schedule_version>=3:
            from mirrored_schedule import supported,pairings
            if supported(count):return pairings(self.clubs,requested)
        if count < 2 or requested < 0 or requested >= self.total_rounds:
            return []
        indexes = list(range(count))
        if count % 2:
            # A fixed bye leaves odd-sized leagues alternating between played
            # fixtures too. Preserve the old rotating bye in legacy seasons.
            indexes = [-1] + indexes if self.schedule_version >= 2 else indexes + [-1]
            count += 1
        phase, rotation = divmod(requested, count - 1)
        if self.schedule_version >= 2 and phase:
            # Reverse and offset return rounds by two. This also limits breaks
            # counted across the leg boundary, without an immediate rematch
            # in leagues with at least four clubs.
            rotation = (count - 4 - rotation) % (count - 1)
        rotating = indexes[1:]
        rotating = rotating[-rotation:] + rotating[:-rotation] if rotation else rotating
        ordered = [indexes[0]] + rotating
        matches = []
        for index in range(count // 2):
            left, right = ordered[index], ordered[count - 1 - index]
            if left < 0 or right < 0:
                continue
            flip = ((rotation % 2 if index == 0 else index % 2)
                    if self.schedule_version >= 2 else (rotation + index) % 2)
            if flip:
                left, right = right, left
            if phase:
                left, right = right, left
            matches.append((self.clubs[left], self.clubs[right]))
        return matches


    def advance_round(self):
        self.round_index += 1
        if self.format_key:
            from domestic_formats import prepare_split
            prepare_split(self)


    def simulate_fixture(
        self,
        home: CareerClub,
        away: CareerClub,
        rng: random.Random,
        forced_score: Optional[tuple[int, int]] = None,
        *, player_club: str = "", player_goals: int = 0,
    ) -> tuple[int, int]:
        if forced_score is None:
            home_mean, away_mean = realistic_goal_means(home.rating, away.rating)
            home_goals = poisson_goal(rng, home_mean)
            away_goals = poisson_goal(rng, away_mean)
        else:
            home_goals, away_goals = forced_score
        home.add_result(home_goals, away_goals)
        away.add_result(away_goals, home_goals)
        self._add_scorers(home, max(0, home_goals - (player_goals if home.name == player_club else 0)), rng)
        self._add_scorers(away, max(0, away_goals - (player_goals if away.name == player_club else 0)), rng)
        return home_goals, away_goals


    @staticmethod
    def squad_names(club_name: str) -> tuple[str, ...]:
        # Local stable RNG: roster generation never changes match randomness.
        seed = int.from_bytes(hashlib.sha256(club_name.encode('utf-8')).digest()[:8], 'big')
        rng = random.Random(seed)
        first = ("Alden", "Bren", "Callen", "Darin", "Ellis", "Finn", "Galen", "Hugo",
                 "Ilan", "Joren", "Kellan", "Lenn", "Milo", "Nolan", "Orin", "Perrin",
                 "Quinn", "Ronan", "Soren", "Tobin", "Vian", "Wren", "Yann", "Zev")
        last = ("Ashwick", "Bexley", "Corven", "Dunmere", "Eastwell", "Fenwick", "Glenford",
                "Harrowby", "Iverton", "Jarrow", "Kestrel", "Loxley", "Merrick", "Norwyn",
                "Oakden", "Penrose", "Quenby", "Ravel", "Stannard", "Thorne", "Veylan",
                "Westmere", "Yardley", "Zelland")
        return tuple(f"{given} {family}" for given, family in
                     zip(rng.sample(first, 12), rng.sample(last, 12)))

    def migrate_scorer_names(self, protected_name: str = '') -> None:
        legacy = ("Silva", "Smith", "Garcia", "Martin", "Costa", "Muller",
                  "Rossi", "Santos", "Brown", "Novak", "Kaya", "Andersson")
        for club in self.clubs:
            for old, new in zip(legacy, self.squad_names(club.name)):
                source, target = f"{old} ({club.name})", f"{new} ({club.name})"
                if source in self.scorer_goals and source != protected_name:
                    goals = self.scorer_goals.pop(source)
                    self.scorer_goals[target] = self.scorer_goals.get(target, 0) + goals

    def _add_scorers(self, club: CareerClub, goals: int, rng: random.Random) -> None:
        names = self.squad_names(club.name)
        for _ in range(goals):
            scorer = f"{rng.choices(names, weights=(32,18,12,8,7,6,5,4,3,2,2,1), k=1)[0]} ({club.name})"
            self.scorer_goals[scorer] = self.scorer_goals.get(scorer, 0) + 1




from two_divisions import TwoDivisionCareer
from player_development import DevelopmentCareer, fresh as fresh_development, clean as clean_development

class CareerMode(DevelopmentCareer, CoachCareer, TwoDivisionCareer):
    """Carreira persistente e simulação leve do futebol mundial."""


    SAVE_VERSION = 2
    LEGACY_SAVE_VERSION = 1


    def __init__(self, entitlement_provider: Optional[EntitlementProvider] = None, *, autoload: bool = True, starter_country: str = "England", save_slot: str = "legacy", domestic_formats: bool = True) -> None:
        if save_slot not in ("legacy", "free", "world"):
            raise ValueError("Unknown career slot")
        self._save_slot = save_slot
        if save_slot == "free":
            entitlement_provider = None  # Owning World never turns the Free slot into World.
        self.entitlements = EntitlementManager(entitlement_provider)
        self._locked_world_career: Optional[dict[str, object]] = None
        self.completed_records = []
        self.season_review = None
        self.division_stats = None
        self.player_name = "Alex Silva"
        self.nationality = "Portugal"
        self.season = 2026
        self.week = 0
        self.stamina = 10.0
        self.morale = 10.0
        self.morale_ad_week = -1
        self.morale_ad_token = ""
        self.club_name = ""
        self.league_key = FREE_LEAGUE_KEY
        self.free_start_key = FREE_LEAGUE_KEY
        self.suggested_country = starter_country if self.world_unlocked and starter_country in WORLD_COUNTRIES else "England"
        if self.world_unlocked:
            self.nationality = self.suggested_country
        self.display_aliases = {"version": 1, "clubs": {}, "leagues": {}, "players": {}}
        self._alias_pattern = None
        self.alias_revision = 0
        self._active_world_countries = set()
        self.matches = 0
        self.goals = 0
        self.missed_chances = 0
        self.form_goals: list[int] = []
        self.international_caps = 0
        self.international_goals = 0
        self.called_up = False
        self.world_competitions = None
        self.competition_archive = []
        self.qualification_snapshot = None
        self.world_membership = None
        self.world_run_in = False
        self.last_result = ""
        self.message = 'Choose the first contract of your career.'
        self.press_state = newspaper.fresh_state()
        self.coach_appearance = clean_appearance(None)
        self.coach_state = fresh_state()
        self.national_coach_state = fresh_state()
        self.preparation_token = ""
        self.development = fresh_development(self.season)
        self.last_training_week = -1
        self.training_session_week = -1
        self.training_shots_taken = 0
        self.training_session_goals = 0
        self.cup_active = True
        self.cup_round_index = 0
        self.honours = honours.fresh()
        self.post_match_stage = ""
        from title_events import fresh as fresh_title_events
        self.title_events=fresh_title_events()
        from career_life import fresh as fresh_life
        self.life=fresh_life(self)
        self.fixture_history: list[dict[str, object]] = []
        self.cup_history: list[str] = []
        self.national_cup_winners: dict[str, str] = {}
        self.last_offer_week = -99
        self.world_seed = random.randrange(1_000_000, 99_999_999)
        self.rng = random.Random(self.world_seed)
        self.leagues: dict[str, WorldLeague] = {}
        self.international_status: dict[str, str] = {}
        self.offers: list[str] = []
        self.agent_offers: list[tuple[str, str]] = []
        self.free_agent=False;self.released_club=None;self.relegation_pools={};self._needs_two_division_backup=False
        self.domestic_format_version=1 if self.world_unlocked and domestic_formats else 0
        self._build_world()
        if self.world_unlocked:
            from league_status import club_rating
            for league in self.leagues.values():
                for team in league.clubs:team.rating=club_rating(team)
        if self.world_unlocked:
            self._ensure_reserves()
            from domestic_formats import initialize_world
            initialize_world(self)
        self.choose_start_country(self.suggested_country)

        self._migrate_legacy_save()
        if autoload:
            self.load()


    @property
    def save_path(self) -> Path:
        override = os.environ.get("STRIKER_SAVE_DIR")
        if override:
            base = Path(override)
        elif sys.platform == "android" or "ANDROID_ARGUMENT" in os.environ:
            from kivy.app import App
            app = App.get_running_app()
            if app is None:
                raise RuntimeError("Android career requires a running Kivy App")
            base = Path(app.user_data_dir)
        else:
            base = Path(__file__).resolve().parent
        return base / ("striker_world_career.json" if self._save_slot == "world" else "striker_career.json")

    def _migrate_legacy_save(self) -> None:
        """Copy compatible legacy JSON once; never delete or overwrite a save."""
        if self._save_slot == "world":
            return  # World never imports the Free slot.
        target = self.save_path
        legacy = Path(__file__).resolve().parent / "striker_career.json"
        if target == legacy or target.exists() or not legacy.is_file():
            return
        try:
            content = legacy.read_text(encoding="utf-8")
            data = json.loads(content)
            if not isinstance(data, dict):
                return
            version = data.get("save_version", self.LEGACY_SAVE_VERSION)
            if version not in (self.LEGACY_SAVE_VERSION, self.SAVE_VERSION):
                return
            if version == self.SAVE_VERSION and not isinstance(data.get("career"), dict):
                return
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("x", encoding="utf-8") as destination:
                destination.write(content)
        except (OSError, ValueError):
            return


    @property
    def world_unlocked(self) -> bool:
        """Fail closed: provider errors or missing ownership always mean FREE."""
        return self.entitlements.world_unlocked


    def restore_world_access(self) -> bool:
        """Re-query ownership without mutating or deleting career save data."""
        return self.entitlements.restore_world_access()


    def new_world_career(self, provider, starter_country="England"):
        """Unlock a separate World slot; never copy or reset the Free career."""
        if not EntitlementManager(provider).world_unlocked:
            raise ValueError('Verified World ownership required')
        return CareerMode(provider, autoload=False, starter_country=starter_country, save_slot='world')

    @property
    def product_mode(self) -> str:
        return "WORLD" if self.world_unlocked else "FREE"


    def is_league_playable(self, league_key: str) -> bool:
        if not self.world_unlocked:
            return league_key == self.free_start_key
        league = self.leagues.get(league_key)
        return bool(league and league.tier in (1,2))

    def domestic_leagues(self, country=None):
        return [league for league in self.leagues.values()
                if (country is None or league.country==country)
                and (not self.world_unlocked or league.tier in (1,2))]


    @property
    def current_league(self) -> WorldLeague:
        return self.leagues[self.league_key]


    @property
    def club(self) -> Optional[CareerClub]:
        for club in self.current_league.clubs:
            if club.name == self.club_name:
                return club
        return None


    @property
    def current_date(self) -> date:
        return date(self.season, 7, 12) + timedelta(weeks=self.week)


    @staticmethod
    def format_date(value: date) -> str:
        months = (
            "JAN", 'FEB', "MAR", 'APR', 'MAY', "JUN",
            "JUL", 'AUG', 'SEP', 'OCT', "NOV", 'DEC',
        )
        return f"{value.day:02d} {months[value.month - 1]} {value.year}"


    @property
    def transfer_window_open(self) -> bool:
        from contract_negotiation import expired
        return self.free_agent or self.current_date.month in (1,2,7,8) or (hasattr(self,'life') and expired(self))


    @property
    def trained_this_week(self) -> bool:
        return self.last_training_week == self.week


    @property
    def cup_name(self) -> str:
        return national_cup_name(self.current_league.country)

    def set_player_name(self, requested_name: object) -> bool:
        """Rename the player and their scorer entry without changing career progress."""
        name = sanitize_local_display_name(capitalise_player_initials(
            sanitize_local_display_name(requested_name, limit=32)), limit=32)
        old = self.player_name
        scorers = self.current_league.scorer_goals
        if name != old and name in scorers:
            raise ValueError('A scorer already has that name. Choose another name.')
        previous = dict(scorers)
        self.player_name = name
        if old in scorers:
            scorers[name] = scorers.pop(old)
        if not self.save():
            self.player_name = old
            scorers.clear()
            scorers.update(previous)
            return False
        self.message = f"Player: {name}."
        return True

    def configure_new_player(self, requested_name, nationality, country):
        """Commit World creation choices together; never edit an established career."""
        if not self.world_unlocked or self.club_name or self.matches or self.week:
            raise ValueError('Player creation is only available for a new World career.')
        if not isinstance(nationality, str) or nationality not in WORLD_COUNTRIES or not isinstance(country, str) or country not in WORLD_COUNTRIES:
            raise ValueError('Choose a valid nationality and starting country.')
        name = sanitize_local_display_name(capitalise_player_initials(
            sanitize_local_display_name(requested_name, limit=32)), limit=32)
        keys = ('player_name', 'nationality', 'league_key', 'free_start_key', 'offers')
        previous = {key: getattr(self, key) for key in keys}
        active = set(self._active_world_countries)
        rng = self.rng.getstate()
        self.player_name, self.nationality = name, nationality
        self.choose_start_country(country)
        if not self.save():
            for key, value in previous.items():setattr(self, key, value)
            self._active_world_countries = active
            self.rng.setstate(rng)
            return False
        self.message = 'Choose the first contract of your career.'
        return True

    def rename_current_club(self, requested_name: object) -> str:
        """Rename only the user's current club locally; never fetch external assets."""
        new_name = sanitize_local_display_name(requested_name)
        club = self.club
        if club is None:
            raise ValueError("no active club")
        old_name = club.name
        club.name = new_name
        if self.club_name == old_name:
            self.club_name = new_name
        self.message = f"Local club name changed to {new_name}."
        self.save()
        return new_name

    def rename_current_competition(self, requested_name: object) -> str:
        """Rename the current league locally and persist it in the career save."""
        new_name = sanitize_local_display_name(requested_name, limit=56)
        self.current_league.name = new_name
        self.message = f"Local competition name changed to {new_name}."
        self.save()
        return new_name


    @property
    def cup_round_label(self) -> str:
        if self.world_unlocked and self.world_competitions is not None:
            cup=self.world_competitions.tournaments.get('domestic:'+self.current_league.country)
            if cup:return 'Winner' if self.club and cup.champion==self.club.uid else 'Eliminated' if not self.cup_active else cup.stage
        index = min(self.cup_round_index, len(CUP_ROUNDS) - 1)
        return CUP_ROUNDS[index]


    def difficulty_profile(self, international: bool = False) -> tuple[float, float]:
        """Tempo de remate e velocidade da mira para o nível competitivo."""
        if international:
            base_time, aim_speed = 3.75, 3.65 if self.world_unlocked else 3.18
        else:
            tier = self.club.tier if self.club else 4
            profiles = {
                1: (4.35, 2.82),
                2: (4.95, 2.48),
                3: (5.55, 2.16),
                4: (6.15, 1.86),
                5: (6.65, 1.72),
            }
            base_time, aim_speed = profiles.get(tier, (6.65, 1.72))
            if self.world_unlocked:
                aim_speed = {1: 3.25, 2: 2.75, 3: 2.30, 4: 1.90, 5: 1.55}.get(tier, 1.55)
        if not self.trained_this_week:
            base_time -= 1.20
        return max(2.70, base_time), aim_speed


    def _cup_fixture_for_week(
        self, requested_week: Optional[int] = None
    ) -> Optional[tuple[CareerClub, CareerClub]]:
        player = self.club
        if player is None:
            return None
        if self.world_unlocked and self.world_competitions is None and self.club:self._ensure_competitions()
        if self.world_unlocked and self.world_competitions is not None:
            cup=self.world_competitions.tournaments.get('domestic:'+self.current_league.country)
            if cup and self.club:
                pending=[f for f in cup.fixtures if f['score'] is None and self.club.uid in (f['home'],f['away'])]
                if pending:
                    f=min(pending,key=lambda f:(f['week'],f['id']))
                    if requested_week is None or requested_week==f['week']:return self._competition_club(cup.teams[f['home']]),self._competition_club(cup.teams[f['away']])
            return None
        if self.cup_round_index >= len(self.cup_weeks) or not self.cup_active:
            return None
        week_number = self.cup_weeks[self.cup_round_index]
        if requested_week is not None and requested_week != week_number:
            return None
        eliminated = {
            str(entry.get(side, ''))
            for entry in self.fixture_history
            if entry.get('competition') == self.cup_name
            and str(entry.get('date', '')) >= date(self.season, 7, 12).isoformat()
            for side in ('home', 'away') if entry.get(side) != self.club_name
        }
        cup_rng = random.Random(
            self.world_seed + self.season * 1009 + week_number * 7919
        )


        # Em Inglaterra, a carreira começa na League Two e segue a lógica da
        # FA Cup: L1/L2 na 1.ª ronda proper e PL/Championship a partir da 3.ª.
        # Use the bundled fictional club identities, excluding defeated opponents.
        if self.current_league.country == "England":
            round_index = self.cup_round_index
            names = list(FA_CUP_EARLY_REAL_CLUBS)
            if round_index >= 2:
                names.extend(FA_CUP_BIG_REAL_CLUBS)
            names = [name for name in names if name != self.club_name and name not in eliminated]
            if not names:
                return None
            opponent_name = cup_rng.choice(names)
            existing = next(
                (club for league in self.leagues.values()
                 if league.country == "England"
                 for club in league.clubs if club.name == opponent_name),
                None,
            )
            if existing is None:
                rating = 82.0 if opponent_name in FA_CUP_BIG_REAL_CLUBS else 66.0
                tier = 1 if opponent_name in FA_CUP_BIG_REAL_CLUBS else 3
                existing = CareerClub(
                    opponent_name, "England", division_name("England", tier), tier,
                    rating + cup_rng.uniform(-5.0, 5.0),
                )
            opponent = existing
        else:
            # Nos restantes países, usa apenas clubes que tenham nome próprio.
            # Isto elimina entradas como "Portugal 1-04 FC" das taças.
            prefix = f"{self.current_league.country} "
            candidates = [
                club
                for league in self.leagues.values()
                if league.country == self.current_league.country
                for club in league.clubs
                if club.name != self.club_name and club.name not in eliminated
                and not (club.name.startswith(prefix) and club.name.endswith(" FC"))
            ]
            if not candidates:
                return None
            opponent = cup_rng.choice(candidates)


        return (player, opponent) if cup_rng.random() < 0.5 else (opponent, player)


    def next_match(self) -> Optional[tuple[str, CareerClub, CareerClub]]:
        if self.life['retired']:return None
        if self.free_agent:return None
        if self.world_unlocked and self.club:
            self._ensure_competitions()
            for _ in range(200):
                from domestic_formats import player_finished
                ended=self.current_league.round_index>=self.current_league.total_rounds or player_finished(self.current_league,self.club.uid)
                if ended:self._prepare_world_run_in()
                from club_calendar import league_date
                day=league_date(self)if not ended else None
                horizon=max(self.week,(day-date(self.season,7,12)).days//7)if day else(200 if ended else self.week)
                pending=self.world_competitions.next_fixture(horizon,self.club.uid,self.nationality,self.national_team_eligible,until=day.isoformat()if day else None)
                if pending:
                    key,f,home,away,national=pending
                    from club_calendar import set_week
                    token = 'world|' + key + '|' + f['id']
                    set_week(self, max(self.week, f['week']), token)
                    self.called_up=national
                    return (token,self._competition_club(home,key),self._competition_club(away,key))
                if ended:
                    self._finish_season()
                    if self.free_agent:self.save();return None
                    self._ensure_competitions();continue
                for home,away in self.current_league.pairings():
                    if self.club_name in (home.name,away.name):
                        if day:
                            from club_calendar import set_week
                            set_week(self,(day-date(self.season,7,12)).days//7,'league')
                        else:
                            self.preparation_token = 'league'
                        self.called_up = False
                        return 'league',home,away
                raise ValueError('No personal league fixture')
            raise ValueError('Competition calendar could not progress')
        if (
            self.cup_active
            and self.cup_round_index < len(self.cup_weeks)
            and self.week == self.cup_weeks[self.cup_round_index]
        ):
            cup_fixture = self._cup_fixture_for_week()
            if cup_fixture:
                return "cup", cup_fixture[0], cup_fixture[1]
        fixture = self.next_fixture()
        if fixture:
            return "league", fixture[0], fixture[1]
        return None


    def _competition_club(self,team,competition=''):
        if not team['uid'].startswith('nation:'):
            current = next((club for league in self.leagues.values() for club in league.clubs
                            if club.uid == team['uid']), None)
            if current:
                return current
        from national_strength import euro_rating
        rating=euro_rating(competition,team)
        return CareerClub(team['name'],team['country'],'World competition',int(team.get('tier',1)),float(rating),uid=team['uid'])

    @property
    def national_team_eligible(self):
        if not (self.world_unlocked and self.club and self.club.tier==1 and self.nationality in WORLD_COUNTRIES):return False
        goals=self.current_league.scorer_goals.get(self.player_name,0)
        # Competition rank: ties at third qualify; zero-goal opening tables do not.
        return goals>0 and sum(value>goals for name,value in self.current_league.scorer_goals.items() if name!=self.player_name)<3

    def _ensure_competitions(self):
        if self.world_competitions is None:
            from world_competitions import CompetitionBook
            entries=self.qualification_snapshot['entries'] if self.qualification_snapshot and self.qualification_snapshot['season']==self.season else None
            self.world_competitions=CompetitionBook(self.season,self.world_seed,self.leagues,entries,national_state=self.qualification_snapshot.get('national')if self.qualification_snapshot else None)
            self.world_competitions.legacy_actor=self.club.uid if self.club else ''
            self.world_competitions.add_domestic(self.current_league.country,self.leagues,self.cup_weeks,legacy_round=min(self.cup_round_index,7),exclude=self.club.uid if self.club and not self.cup_active else '')
            # Legacy saves simulate elapsed external matches without adding personal statistics.
            for cup in self.world_competitions.tournaments.values():
                cup.advance(max(0,self.week-1),[self.club.uid] if cup.key.startswith('domestic:') and self.club and self.cup_active else [])
        else:
            self.world_competitions.add_missing_continental(self.leagues,self.week)
            key='domestic:'+self.current_league.country
            new=key not in self.world_competitions.tournaments
            cup=self.world_competitions.add_domestic(self.current_league.country,self.leagues,self.cup_weeks)
            if new:cup.advance(max(0,self.week-1))
        from national_campaigns import upgrade
        upgrade(self)
        from club_calendar import ensure,schedule
        ensure(self);schedule(self.world_competitions)
        self._refresh_competition_status()

    def _prepare_world_run_in(self):
        if self.world_run_in:return
        from domestic_playoffs import build_tournament
        for league in self.domestic_leagues():
            while league.round_index<league.total_rounds:
                rng=random.Random(f'{self.world_seed}:{self.season}:{league.key}:{league.round_index}')
                for home,away in league.pairings():league.simulate_fixture(home,away,rng)
                league.advance_round()
        start=self.week+1 if getattr(self.world_competitions,'league_dates',None)else max(self.week+1,max(l.total_rounds for l in self.domestic_leagues())+1)
        for country in WORLD_COUNTRIES:
            upper,lower=self.leagues[country+'|1'],self.leagues[country+'|2']
            for reserve in (False,True):
                cup=build_tournament(country,upper,lower,f'{self.world_seed}:{self.season}',start,reserve=reserve,queue=self.reserve_clubs(country))
                if cup:self.world_competitions.tournaments[cup.key]=cup
        self.world_run_in=True

    def world_fixture_goal_means(self,token,home,away):
        means=realistic_goal_means(home.rating,away.rating)
        if token.startswith('world|'):
            from national_strength import euro_goal_means
            european=euro_goal_means(token.split('|',2)[1],home.country,away.country)
            if european is not None:
                return european
        if self.world_competitions and token.startswith('world|'):
            _,key,fixture_id=token.split('|',2)
            cup=self.world_competitions.tournaments.get(key)
            fixture=next((f for f in cup.fixtures if f['id']==fixture_id),None) if cup else None
            if fixture and fixture.get('neutral'):
                reverse=realistic_goal_means(away.rating,home.rating)
                return ((means[0]+reverse[1])/2,(means[1]+reverse[0])/2)
        return means

    def _finish_world_fixture(self,token,home,away,player_goals,player_misses,score,moments=None,coach_context="",report_events=None,absent=False):
        from world_competitions import fixture_day
        _,key,fixture_id=token.split('|',2)
        self._ensure_competitions()
        cup=None if key=='friendly' else self.world_competitions.tournaments[key]
        expected=self.world_competitions.friendlies[fixture_id] if cup is None else next(f for f in cup.fixtures if f['id']==fixture_id)
        if expected['home']!=home.uid or expected['away']!=away.uid or expected['score'] is not None or expected['week']>self.week:raise ValueError('Fixture does not match the scheduled game')
        national=key=='friendly' or cup.national
        actor='nation:'+self.nationality if national else self.club.uid
        if actor not in (home.uid,away.uid):raise ValueError('Player does not participate in this fixture')
        if score is None:
            means=self.world_fixture_goal_means(token,home,away)
            player_home=home.uid==actor
            opponent=away if player_home else home
            personal=self._fallback_highlight_mean(opponent,player_goals,player_misses)
            score=tuple(
                poisson_goal(self.rng,teammate_goal_mean(mean,personal,world=True))+player_goals
                if (i==0)==player_home else poisson_goal(self.rng,mean)
                for i,mean in enumerate(means)
            )
        if player_goals<0 or player_misses<0 or score[0 if home.uid==actor else 1]<player_goals:raise ValueError('Personal goals exceed the team score')
        f=self.world_competitions.record(key,fixture_id,score)
        score=tuple(f['score'])
        title='International friendly' if key=='friendly' else self.world_competitions.tournaments[key].title
        self.preparation_token = ''
        if national:self.called_up=False
        if national and not absent:
            self.international_caps+=1;self.international_goals+=player_goals
            state = self.national_coach_state
            if state['club'] != actor:
                state = self.national_coach_state = fresh_state(actor)
            state['games'] += 1
            state['drought'] = 0 if player_goals else state['drought'] + 1
            state['recent'] = (state['recent'] + [player_goals])[-8:]
        elif not absent:
            self.matches+=1;self.goals+=player_goals;self.missed_chances+=player_misses
            self.form_goals=(self.form_goals+[player_goals])[-8:]
        if not national and not absent:
            own=0 if home.uid==actor else 1
            self.record_coach_performance(player_goals,player_misses,moments,score[own]>=score[1-own],coach_context in ("final","playoff","derby","survival"))
        if not absent:self._update_attributes(player_goals,player_misses)
        decision=' (aet)' if f.get('extra_time') is not None else ''
        decision+= '' if not f.get('penalties') else f" (pen. {f['penalties'][0]}-{f['penalties'][1]})"
        self.last_result=f'{home.name} {score[0]}-{score[1]} {away.name}{decision}'
        self.message=self.last_result
        from international_calendar import match_date
        self.fixture_history.append({'date':match_date(self.season,cup,f).isoformat(),'competition':title,'country':self.current_league.country,
                                     'home':home.name,'away':away.name,'home_uid':home.uid,'away_uid':away.uid,'status':f'{score[0]}-{score[1]}{decision}','played':True,'moments':clean_moments(moments)})
        self.fixture_history[-1]['player_played']=not absent
        self.fixture_history[-1].update(season=self.season,player_club=self.club_name,club_match=not national)
        self.press_state=newspaper.make_report(self.press_state,self.fixture_history[-1],home,away,actor,score,player_goals,player_misses,moments,report_events)
        self.fixture_history=self.fixture_history[-128:]
        if key.startswith('domestic:'):
            self.cup_history=(self.cup_history+[f["stage"]+': '+self.last_result])[-8:]
        if not absent:honours.participate(self,key,title,actor,home.name if home.uid==actor else away.name,self.nationality if national else self.current_league.country)
        honours.collect(self,self.world_competitions)
        self.post_match_stage='newspaper'
        self._consume_match_training()
        import injuries
        injuries.complete(self,absent)
        self._refresh_competition_status();self.save()
        return tuple(score)

    def _refresh_competition_status(self):
        if self.world_competitions is not None:
            self.international_status={cup.title:(('Qualified: '+str(len(cup.qualified))) if cup.kind=='qualifying' and cup.champion else 'Winner: '+cup.teams[cup.champion]['name'] if cup.champion else cup.stage) for cup in self.world_competitions.tournaments.values()}
            cup=self.world_competitions.tournaments.get('domestic:'+self.current_league.country)
            if cup and cup.champion:self.national_cup_winners[self.current_league.country]=cup.teams[cup.champion]['name']
            if cup and self.club:
                alive={x for f in cup.fixtures if f['id'] in cup.active for x in (f['home'],f['away'])}|set(cup.direct)
                self.cup_active=not cup.champion and self.club.uid in alive
                self.cup_round_index=min(len(CUP_ROUNDS)-1,max(0,cup.stage_number-1))

    def _skip_reserved_cup_breaks(self) -> None:
        if self.world_unlocked:return
        while self.week in self.cup_weeks and not (
            self.cup_active and self.cup_round_index < len(self.cup_weeks)
            and self.week == self.cup_weeks[self.cup_round_index]
        ):
            self.week += 1

    def calendar_entries(self) -> list[dict[str, object]]:
        """Full league run-in; only the current cup round has a drawn opponent.

        Cup dates are reserved even after elimination, so league dates never
        move when a cup result changes. Pagination keeps the full list usable.
        """
        from international_calendar import is_national_friendly
        if self.world_unlocked and self.club:self._ensure_competitions()
        start = date(self.season, 7, 12)
        entries = [dict(e) for e in self.fixture_history
                   if str(e.get('date', '')) >= start.isoformat() and not is_national_friendly(e)]
        future_week = self.week
        future_round = self.current_league.round_index
        while future_round < self.current_league.total_rounds:
            from club_calendar import league_date
            mapped=league_date(self,future_round)if self.world_unlocked else None
            match_date = mapped or start + timedelta(weeks=future_week)
            if not self.world_unlocked and future_week in self.cup_weeks:
                if (not self.world_unlocked and self.cup_active and self.cup_round_index < len(self.cup_weeks)
                        and future_week == self.cup_weeks[self.cup_round_index]):
                    fixture = self._cup_fixture_for_week(future_week)
                    if fixture:
                        entries.append({
                            "date": match_date.isoformat(), "competition": self.cup_name,
                            "home": fixture[0].name, "away": fixture[1].name,
                            "status": CUP_ROUNDS[self.cup_round_index], "played": False,
                        })
            else:
                fixture = next((pair for pair in self.current_league.pairings(future_round)
                                if self.club_name in (pair[0].name, pair[1].name)), None)
                if fixture:
                    entries.append({
                        "date": (match_date+timedelta(days=4 if self.world_unlocked and not mapped else 0)).isoformat(), "competition": self.current_league.name,
                        "home": fixture[0].name, "away": fixture[1].name,
                        "status": f"Matchweek {future_round + 1}", "played": False,
                    })
                elif self.current_league.format_key and self.current_league.format_groups is None:
                    from domestic_formats import specification,phase_rounds
                    phases=specification(self.current_league)['phases']
                    if len(phases)==2 and future_round>=phase_rounds(phases[0]):
                        entries.append({'date':(match_date+timedelta(days=0 if mapped else 4)).isoformat(),'competition':self.current_league.name,'home':'—','away':'—','status':'League phase','played':False,'pending':True})
                future_round += 1
            future_week += 1
        if self.world_unlocked and self.club:
            from world_competitions import fixture_day
            from international_calendar import match_date,selection_label
            self._ensure_competitions()
            for cup in self.world_competitions.tournaments.values():
                actor='nation:'+self.nationality if cup.national else self.club.uid
                for f in cup.fixtures:
                    if f['score'] is not None or actor not in (f['home'],f['away']):continue
                    day = match_date(self.season, cup, f)
                    selection = selection_label(self.world_competitions, self.nationality, day) if cup.national else None
                    entries.append({
                        'date': day.isoformat(), 'competition': cup.title, 'competition_key': cup.key,
                        'country': self.current_league.country, 'national': cup.national, 'selection': selection,
                        'home': cup.teams[f['home']]['name'], 'away': cup.teams[f['away']]['name'],
                        'home_uid': f['home'], 'away_uid': f['away'],
                        'status': f['stage'] + ' · ' + selection if selection else f['stage'], 'played': False,
                    })
        return sorted(entries, key=lambda entry: str(entry.get('date', '')))


    def _build_world(self, legacy_depths=None, legacy_layout=False) -> None:
        for country in WORLD_COUNTRIES:
            depth = (division_depth(country, EUROPE_PYRAMID_DEPTH) if self.world_unlocked
                     else EUROPE_PYRAMID_DEPTH.get(country, 1))
            if self.world_unlocked:
                historical=EUROPE_PYRAMID_DEPTH.get(country,4 if country in ('Brazil','Argentina','Mexico') else 2)
                depth=(legacy_depths or {}).get(country,historical) if legacy_layout else max(3,historical,depth)
            depth = max(depth, (legacy_depths or {}).get(country, 0))
            for tier in range(1, depth + 1):
                if f'{country}|{tier}' in self.leagues:
                    continue
                name = "England Division 4" if self.world_unlocked and country == "England" and tier == 4 else division_name(country, tier)
                if country == "England" and tier == 4:
                    names = list(LEAGUE_TWO_2026)
                else:
                    count = 18 if country in EUROPE_PYRAMID_DEPTH else 12
                    if country == "England" and tier in (2, 3):
                        count = 24
                    elif country == "England" and tier == 1:
                        count = 20
                    famous = list(FAMOUS_CLUBS.get(country, ())) if tier == 1 else []
                    names = famous + fictional_club_names(country, tier, count - len(famous))
                base = 88.0 - (tier - 1) * 8.0
                if country not in ("England", "Spain", "Germany", "Italy", "France", "Portugal"):
                    base -= 4.0
                clubs = [
                    CareerClub(
                        club_name,
                        country,
                        name,
                        tier,
                        clamp(base + (random.Random(f"rating:{country}:{tier}:{club_name}").uniform(-7.0, 7.0) if self.world_unlocked else self.rng.uniform(-7.0, 7.0)), 35.0, 96.0),
                    )
                    for club_name in names
                ]
                for club in clubs:
                    ensure_club_uid(club)
                if self.world_unlocked:
                    clubs.sort(key=lambda club: club.uid)
                random.Random(f"{self.world_seed}:{self.season}:{country}|{tier}" if self.world_unlocked else f"{self.world_seed}:{self.season}:{country}:{tier}").shuffle(clubs)
                league = WorldLeague(country, name, tier, clubs)
                for club in clubs:
                    ensure_club_uid(club)
                self.leagues[league.key] = league


        if legacy_depths is not None:
            return
        self.international_status = {} if self.world_unlocked else {
            "UEFA Champions League": "League phase - 36 clubs",
            "UEFA Europa League": "League phase - 36 clubs",
            "UEFA Conference League": "League phase - 36 clubs",
            "UEFA Nations League": "League phase - 54 nations",
            "European Championship": "Qualifying",
            "FIFA World Cup": "Qualifying - 6 confederations",
        }


    def _new_starting_offers(self) -> None:
        amount = self.rng.randint(1, 5)
        self.offers = self.rng.sample([club.name for club in self.current_league.clubs], amount)


    def choose_start_country(self, country: str) -> bool:
        if self.club_name or country not in WORLD_COUNTRIES:
            return False
        if not self.world_unlocked and country != 'England':
            return False
        tiers = [league.tier for league in self.domestic_leagues(country)]
        tier = 2 if self.world_unlocked else 4 if country == 'England' else max(tiers)
        self.free_start_key = self.league_key = f"{country}|{tier}"
        if not self.world_unlocked:
            self.current_league.name = 'Scorer League'
            for club in self.current_league.clubs:
                club.league = 'Scorer League'
        self._active_world_countries.add(country)
        self._new_starting_offers()
        return True

    def activate_world_country(self, country: str) -> None:
        if not self.world_unlocked or country not in WORLD_COUNTRIES:
            return
        target = self.current_league.round_index
        for league in self.leagues.values():
            if league.country != country or league.key == self.league_key or (self.world_unlocked and uses_simplified_model(country, EUROPE_PYRAMID_DEPTH) and league.tier > 2):
                continue
            if country not in self._active_world_countries:
                league.clubs.sort(key=lambda club: club.uid)
                random.Random(f'{self.world_seed}:{self.season}:{league.key}').shuffle(league.clubs)
            while league.round_index < min(target, league.total_rounds):
                rng = random.Random(f"{self.world_seed}:{self.season}:{league.key}:{league.round_index}")
                for home, away in league.pairings():
                    league.simulate_fixture(home, away, rng)
                league.advance_round()
        self._active_world_countries.add(country)

    @property
    def cup_weeks(self):
        if self.current_league.total_rounds == 46:
            return CUP_WEEKS
        scale = (self.current_league.total_rounds + len(CUP_WEEKS)) / 54
        result = []
        for week in CUP_WEEKS:
            result.append(max(round(week * scale), result[-1] + 1 if result else 1))
        return tuple(result)

    def display_club(self, club):
        if not self.world_unlocked:
            return club.name
        from world_clubs import display_name
        return self.display_aliases['clubs'].get(club.uid, display_name(club))

    def preparation_team(self):
        from match_preparation import national_camp
        cup = national_camp(self)
        if cup:
            team = cup.teams.get('nation:' + self.nationality)
            if team:
                return self._competition_club(team, cup.key)
        return self.club

    def preparation_kit(self):
        team = self.preparation_team()
        return self.kit_for_club(team) if team else club_kit(self.club_name)

    def kit_for_club(self, club):
        if self.world_unlocked:
            from club_kits import home_colours,HomeKit,shirt_pattern
            colours = home_colours(club)
            if colours:
                return HomeKit(tuple(hex_rgba(value) for value in colours),shirt_pattern(club))
            from world_clubs import catalogue
            row = catalogue().get(club.uid)
            if row and row.get('colours'):
                return tuple(hex_rgba(value) for value in row['colours'])
        return club_kit(club.name)

    def display_league(self, league):
        return self.display_aliases['leagues'].get(league.key, league.name) if self.world_unlocked else league.name

    def display_text(self, text, country=None):
        text = str(text)
        if not self.world_unlocked:
            return text
        import re
        country = country or self.current_league.country
        if self._alias_pattern is None:
            self._alias_pattern = {}
        if country not in self._alias_pattern:
            mapping = {}
            for key, league in self.leagues.items():
                if league.country != country:
                    continue
                if key in self.display_aliases['leagues']:
                    mapping[league.name] = self.display_aliases['leagues'][key]
                for club in league.clubs:
                    display = self.display_club(club)
                    if display != club.name:
                        mapping[club.name] = display
            pattern = re.compile('|'.join(re.escape(k) for k in sorted(mapping, key=len, reverse=True))) if mapping else None
            self._alias_pattern[country] = (pattern, mapping, {})
        pattern, mapping, cache = self._alias_pattern[country]
        if text not in cache:
            if len(cache) >= 2048:
                cache.clear()
            cache[text] = pattern.sub(lambda match: mapping[match.group()], text) if pattern else text
        return cache[text]

    def display_scorer(self, name):
        if not self.world_unlocked or name == self.player_name:
            return name
        for club in self.current_league.clubs:
            suffix = f" ({club.name})"
            if name.endswith(suffix):
                base = name[:-len(suffix)]
                roster = self.current_league.squad_names(club.name)
                if base in roster:
                    base = self.display_aliases['players'].get(f"{club.uid}:{roster.index(base)}", base)
                return f"{base} ({self.display_club(club)})"
        return name

    def names_template(self, league_key=None):
        if not self.world_unlocked:
            raise ValueError('The names editor requires World.')
        league = self.leagues[league_key or self.league_key]
        return {'version': 1,
                'leagues': {league.key: self.display_aliases['leagues'].get(league.key, league.name)},
                'clubs': {c.uid: self.display_club(c) for c in league.clubs},
                'players': {f'{c.uid}:{i}': self.display_aliases['players'].get(f'{c.uid}:{i}', name)
                            for c in league.clubs for i, name in enumerate(league.squad_names(c.name))}}

    def preview_names(self, raw):
        if not self.world_unlocked:
            raise ValueError('The names editor requires World.')
        from name_packs import validate_pack
        return validate_pack(raw, self.leagues)

    def apply_names(self, pack):
        clean = self.preview_names(pack)
        previous = copy.deepcopy(self.display_aliases)
        # A failed backup must prevent changing the current save.
        if self.save_path.exists():
            backup = self.save_path.with_suffix('.names-backup.json')
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(dir=self.save_path.parent, prefix='.names-', delete=False) as handle:
                    temporary = handle.name
                    handle.write(self.save_path.read_bytes())
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temporary, backup)
            except OSError:
                if temporary:
                    try:
                        Path(temporary).unlink(missing_ok=True)
                    except OSError:
                        pass
                raise ValueError('Could not back up the career. No names changed.') from None
        for section in ('clubs', 'leagues', 'players'):
            self.display_aliases[section].update(clean[section])
        self._alias_pattern = None
        self.alias_revision += 1
        if not self.save():
            self.display_aliases = previous
            raise ValueError('Could not save names. Previous names were kept.')
        return clean

    def accept_starting_offer(self, club_name: str, contract_terms=None) -> bool:
        if self.life['retired'] or self.club_name or club_name not in self.offers:return False
        from contract_negotiation import apply,terms
        from career_life import quote,sync
        team=next(t for t in self.current_league.clubs if t.name==club_name)
        offer=terms(contract_terms) if contract_terms is not None else dict(years=2,salary=quote(self,team),home='',car='',squad=False)
        if offer is None:return False
        before=(self.club_name,copy.deepcopy(self.life),copy.deepcopy(self.development),copy.deepcopy(self.coach_appearance),self.rng.getstate())
        previous_rating=team.rating
        sync(self);self.club_name=club_name
        self._ensure_development()
        apply(self,team,offer)
        self.message=f"Contract signed with {club_name}."
        self._select_coach_appearance()
        if self.save() is False:
            self.club_name,self.life,self.development,self.coach_appearance,state=before
            self.rng.setstate(state);team.rating=previous_rating
            self.message='Unable to save your career. Please try again.'
            return False
        return True


    def next_fixture(self) -> Optional[tuple[CareerClub, CareerClub]]:
        league = self.current_league
        if league.round_index >= league.total_rounds:
            return None
        for home, away in league.pairings():
            if home.name == self.club_name or away.name == self.club_name:
                return home, away
        return None


    def opponent_chance_profile(self, opponent: Optional[CareerClub] = None) -> OpponentChanceProfile:
        """Combine opponent quality with its own league position, once at kick-off."""
        if opponent is None:
            return OpponentChanceProfile(0.0, 3, 0.22)
        quality = clamp((opponent.rating - 45.0) / 45.0, 0.0, 1.0)
        rank_strength, rank_weight, played = 0.0, 0.0, 0
        for league in self.leagues.values():
            if league.country != opponent.country or league.tier != opponent.tier:
                continue
            table = league.table()
            match = next(((index, club) for index, club in enumerate(table)
                          if club.name == opponent.name), None)
            if match is not None:
                index, listed_club = match
                played = listed_club.played
                rank_strength = 1.0 - index / max(1, len(table) - 1)
                # Early tables carry little evidence; an unplayed table has none.
                rank_weight = 0.45 * min(max(0, played) / 5.0, 1.0)
                break
        pressure = quality * (1.0 - rank_weight) + rank_strength * rank_weight
        # An elite squad or an established top-15% side is a very strong opponent.
        if quality >= 0.88 or (played >= 5 and rank_strength >= 0.85):
            pressure = max(0.80, pressure)
        if pressure >= 0.72:
            return OpponentChanceProfile(pressure, 1, 0.08)
        if pressure >= 0.50:
            return OpponentChanceProfile(pressure, 2, 0.16)
        return OpponentChanceProfile(pressure, 3, 0.28 - 0.10 * pressure / 0.72)

    def chance_count(self, opponent: Optional[CareerClub] = None) -> int:
        from injuries import active
        if active(self):return 0
        profile = self.opponent_chance_profile(opponent)
        trained = self.trained_this_week
        training_goals = self.training_session_goals if trained and self.training_session_week == self.week else 0
        training_bonus = clamp(training_goals, 0, 3) * 0.15
        role_bonus=0. if opponent and (opponent.uid.startswith('nation:') or opponent.league=='National Team') else self.opportunity_role_bonus
        if self.world_unlocked:
            from career_life import decline

            # Reuse saved club form. A short, recent window makes runs of goals and blanks matter.
            form = sum(
                weight * (min(goals, 2) - 0.8)
                for weight, goals in zip((4, 3, 2, 1), reversed(self.form_goals[-4:]))
            ) / 10.0
            morale_bonus = self.morale * 0.055 - max(0.0, self.morale - 12.0) * 0.025
            stamina_bonus = self.stamina * 0.065 - max(0.0, self.stamina - 14.0) * 0.035
            centre = (0.92 + morale_bonus + stamina_bonus
                      + form * 0.85 + training_bonus - profile.pressure * 1.55 + role_bonus)
            ceiling = 4
            if profile.max_chances == 1:
                ceiling = 3
            elif profile.max_chances == 3 and min(self.morale, self.stamina) >= 19:
                ceiling = 5
            amount = round(self.rng.gauss(centre / decline(self), 0.95))
            return int(clamp(amount, int(trained), ceiling))

        # Legacy Free morale floors can supersede opponent quantity caps.
        factor = clamp((self.stamina + self.morale) / 40.0, 0.05, 1.0)
        centre = 0.4 + factor * 2.5 + training_bonus - profile.pressure * 1.5 + role_bonus
        floor = 3 if self.morale > 15 else 2 if self.morale > 10 else 1 if trained else 0
        ceiling = max(floor, profile.max_chances)
        amount=int(clamp(round(self.rng.gauss(centre, 0.70)), floor, ceiling))
        from career_life import decline
        return max(1 if trained else 0,round(amount/decline(self)))


    def _fallback_highlight_mean(self, opponent, goals, misses):
        if not self.world_unlocked:
            return max(float(goals),.65)
        profile=self.opponent_chance_profile(opponent)
        return expected_highlight_goals(goals+misses,profile.clear_chance_probability)


    def fixture_goal_means(
        self, home: CareerClub, away: CareerClub
    ) -> tuple[float, float]:
        """Golos esperados segundo qualidade, classificação e forma atual."""
        league = self.current_league
        table = league.table()
        positions = {club.name: index for index, club in enumerate(table)}
        team_count = max(2, len(table))


        def competitive_strength(club: CareerClub) -> float:
            position = positions.get(club.name, team_count - 1)
            evidence=min(1.,club.played/8.)
            table_score = .5+(1.0-position/(team_count-1)-.5)*evidence
            rating_score = clamp((club.rating - 40.0) / 55.0, 0.0, 1.0)
            if club.played:
                points_score = clamp(club.points / (club.played * 3.0), 0.0, 1.0)
                goal_form = clamp(
                    0.5 + club.goal_difference / max(4.0, club.played * 3.0),
                    0.0,
                    1.0,
                )
            else:
                points_score = table_score
                goal_form = 0.5
            return (
                table_score * 0.46
                + rating_score * 0.26
                + points_score * 0.18
                + goal_form * 0.10
            )


        difference = competitive_strength(home) - competitive_strength(away)
        advantage = math.log(MATCH_HOME_GOALS / MATCH_AWAY_GOALS) + (home.rating-away.rating)/18. + difference*(.30 if self.world_unlocked else .65)
        share = 1.0 / (1.0 + math.exp(-advantage))
        total = MATCH_HOME_GOALS + MATCH_AWAY_GOALS
        return total * share, total * (1.0 - share)


    def finish_match(
        self,
        home: CareerClub,
        away: CareerClub,
        player_goals: int,
        player_misses: int,
        is_international: bool = False,
        forced_score: Optional[tuple[int, int]] = None,
        competition: str = "league",
        moments=None,
        coach_context="",
        report_events=None,
    ) -> tuple[int, int]:
        import injuries
        absent=injuries.active(self)
        if absent:
            if player_goals or player_misses:raise ValueError('An injured player cannot participate')
            if forced_score is None:
                means=self.world_fixture_goal_means(competition,home,away) if competition.startswith('world|') else self.fixture_goal_means(home,away)
                forced_score=tuple(poisson_goal(self.rng,m) for m in means)
        from title_events import match_scene
        self._title_match_scene=match_scene(self,home,away)
        if competition.startswith('world|'):
            return self._finish_world_fixture(competition,home,away,player_goals,player_misses,forced_score,moments,coach_context,report_events,absent)
        from club_calendar import league_date
        match_date = (league_date(self)if self.world_unlocked else None)or self.current_date+timedelta(days=4 if self.world_unlocked else 0)
        if is_international:
            if forced_score is None:
                home_mean, away_mean = realistic_goal_means(home.rating, away.rating)
                portugal_goals = poisson_goal(self.rng, max(0.0, home_mean-max(float(player_goals),.65))) + player_goals
                opponent_goals = poisson_goal(self.rng, away_mean)
            else:
                portugal_goals, opponent_goals = forced_score
            if not absent:
                self.international_caps += 1
                self.international_goals += player_goals
            self.last_result = f"Portugal {portugal_goals}-{opponent_goals} {away.name}"
            if not absent:self._update_attributes(player_goals, player_misses)
            self.fixture_history.append({
                "date": match_date.isoformat(),
                "competition": "Portugal",
                "home": home.name,
                "away": away.name,
                "status": self.last_result,
                "moments": clean_moments(moments),
                "played": True,
            })
            self.fixture_history[-1]['player_played']=not absent
            self.fixture_history[-1].update(season=self.season,player_club=self.club_name,club_match=False)
            self.press_state=newspaper.make_report(self.press_state,self.fixture_history[-1],home,away,home.uid,(portugal_goals,opponent_goals),player_goals,player_misses,moments,report_events)
            self.fixture_history = self.fixture_history[-128:]
            self.post_match_stage='newspaper'
            self._consume_match_training()
            injuries.complete(self,absent)
            self.save()
            return portugal_goals, opponent_goals


        league = self.current_league
        if not absent:honours.participate(self,'domestic:'+league.country if competition=='cup' else 'league:'+league.key,self.cup_name if competition=='cup' else league.name,self.club.uid,self.club.name,league.country)
        previous_league_goals = league.scorer_goals.get(self.player_name, 0)
        if forced_score is not None:
            score = forced_score
        else:
            player_home = home.name == self.club_name
            home_mean, away_mean = self.fixture_goal_means(home, away)
            player_mean = home_mean if player_home else away_mean
            opponent_mean = away_mean if player_home else home_mean
            personal_mean = self._fallback_highlight_mean(away if player_home else home,player_goals,player_misses)
            player_base = poisson_goal(self.rng, teammate_goal_mean(player_mean,personal_mean,world=self.world_unlocked))
            opponent_base = poisson_goal(self.rng, opponent_mean)
            if player_home:
                score = (player_base + player_goals, opponent_base)
            else:
                score = (opponent_base, player_base + player_goals)


        decision = ""
        if competition == "cup":
            home_goals, away_goals = score
            player_home = home.name == self.club_name
            if home_goals == away_goals:
                shootout_chance = clamp(
                    0.50
                    + (self.morale - 10.0) * 0.015
                    + (self.stamina - 10.0) * 0.010,
                    0.34,
                    0.68,
                )
                player_won = self.rng.random() < shootout_chance
                if player_home == player_won:
                    penalties = (self.rng.randint(4, 6), self.rng.randint(2, 3))
                else:
                    penalties = (self.rng.randint(2, 3), self.rng.randint(4, 6))
                decision = f" (pen. {penalties[0]}-{penalties[1]})"
            else:
                player_won = (
                    home_goals > away_goals if player_home else away_goals > home_goals
                )
            self.cup_active = player_won and self.cup_round_index + 1 < len(CUP_ROUNDS)
            round_name = self.cup_round_label
            self.cup_history.append(
                f"{round_name}: {home.name} {score[0]}-{score[1]} {away.name}{decision}"
            )
            self.cup_history = self.cup_history[-8:]
            self.cup_round_index += 1
            if player_won and self.cup_round_index >= len(CUP_ROUNDS):
                row=next(r for r in self.honours['campaigns'] if r['season']==self.season and r['competition']=='domestic:'+league.country and r['team_uid']==self.club.uid)
                honours.award(self,row)
        else:
            for fixture_home, fixture_away in league.pairings():
                if {fixture_home.name, fixture_away.name} == {home.name, away.name}:
                    league.simulate_fixture(fixture_home, fixture_away, self.rng, score,
                                            player_club=self.club_name, player_goals=player_goals)
                else:
                    league.simulate_fixture(fixture_home, fixture_away, self.rng)
            league.advance_round()
            honours.collect(self,league=league)


        self.week += 1
        if self.world_unlocked:
            from club_calendar import league_date
            day=league_date(self)
            if day:self.week=(day-date(self.season,7,12)).days//7
        self._skip_reserved_cup_breaks()
        if not absent:
            self.matches += 1
            self.goals += player_goals
            self.missed_chances += player_misses
            self.form_goals.append(player_goals)
            self.form_goals = self.form_goals[-8:]
            if competition != "cup":
                league.scorer_goals[self.player_name] = previous_league_goals + player_goals
            self.record_coach_performance(player_goals,player_misses,moments,
                score[0 if home.name==self.club_name else 1]>=score[1 if home.name==self.club_name else 0],coach_context in ("final","playoff","derby","survival"))
            self._update_attributes(player_goals, player_misses)


        home_goals, away_goals = score
        self.last_result = (
            f"{home.name} {home_goals}-{away_goals} {away.name}{decision}"
        )
        self.message = self.last_result
        self.fixture_history.append({
            "date": match_date.isoformat(),
            "competition": self.cup_name if competition == "cup" else league.name,
            "country": league.country,
            "home": home.name,
            "away": away.name,
            "status": f"{home_goals}-{away_goals}{decision}",
            "moments": clean_moments(moments),
            "played": True,
        })
        self.fixture_history[-1]['player_played']=not absent
        self.fixture_history[-1].update(season=self.season,player_club=self.club_name,club_match=True)
        self.press_state=newspaper.make_report(self.press_state,self.fixture_history[-1],home,away,self.club.uid,score,player_goals,player_misses,moments,report_events)
        self.fixture_history = self.fixture_history[-128:]
        if competition == "league" and not absent:
            from division_records import record_match as record_division_match
            record_division_match(self,player_goals)
        if competition == "league":
            self._simulate_world_round()
        self.post_match_stage='newspaper'
        self._consume_match_training()
        injuries.complete(self,absent)
        self._check_national_team()
        self._maybe_generate_transfer_offers()
        if competition == "league" and league.round_index >= league.total_rounds:
            if self.world_unlocked:
                self._ensure_competitions();self._prepare_world_run_in()
            else:self._finish_season()
        self.save()
        return score


    def _update_attributes(self, goals: int, misses: int) -> None:
        morale_change = goals * 1.20 - misses * 0.25
        stamina_change = -0.65 - misses * 0.08 + goals * 0.22
        if self.world_unlocked:
            if goals:
                morale_change = goals * 1.05 - misses * 0.25 + (20.0 - self.morale) * 0.085
            else:
                # Blanks compound poor form. Ease physical losses near exhaustion.
                morale_change = -1.25 - self.morale * 0.13 - misses * 0.20
                stamina_change -= 0.40 + self.stamina * 0.050
        self.morale = clamp(self.morale + morale_change, 0.0, 20.0)
        self.stamina = clamp(self.stamina + stamina_change, 0.0, 20.0)



    def morale_ad_context(self) -> str:
        payload = f"scorer-morale-v1:{self.world_seed}:{self.season}:{self.week}"
        return hashlib.sha256(payload.encode()).hexdigest()

    @property
    def morale_ad_available(self) -> bool:
        return bool(self.club_name) and self.morale_ad_week != self.week and self.morale < 20

    def claim_morale_ad_reward(self, token: str, context: str) -> str:
        if not isinstance(token, str) or not 1 <= len(token) <= 80 or not all(
            char.isascii() and (char.isalnum() or char == '-') for char in token
        ):
            return 'invalid'
        if context != self.morale_ad_context() or not self.club_name:
            return 'stale'
        if token == self.morale_ad_token or self.morale_ad_week == self.week:
            return 'duplicate'
        if self.morale >= 20:
            return 'full'
        previous = self.morale, self.morale_ad_week, self.morale_ad_token
        self.morale = min(20.0, self.morale + 1.0)
        self.morale_ad_week, self.morale_ad_token = self.week, token
        if not self.save():
            self.morale, self.morale_ad_week, self.morale_ad_token = previous
            return 'save_failed'
        return 'applied'

    @property
    def training_used_this_week(self) -> bool:
        return self.trained_this_week or self.training_session_week == self.week

    def begin_training(self) -> bool:
        """Reserve the career week's sole session before opening its first shot."""
        from injuries import active
        if active(self):return False
        if self.life['retired']:return False
        if not self.club_name:
            self.message = 'Choose a club before training.'
            return False
        if self.coach_meeting_required:
            self.message = COACH_REQUIRED
            return False
        if self.trained_this_week:
            self.message = 'Training is complete. Play the next match to train again.'
            return False
        if self.training_session_week == self.week:
            previous=copy.deepcopy(self.development)
            if self.development['session'] is None:
                self._reserve_development_training()
                if self.save() is False:self.development=previous;return False
            self.message = 'Resume your weekly training session.'
            return True
        previous = (self.training_session_week, self.training_shots_taken, self.training_session_goals,copy.deepcopy(self.development))
        self._reserve_development_training()
        self.training_session_week = self.week
        self.training_shots_taken = self.training_session_goals = 0
        self.message = 'Weekly training started.'
        if self.save() is False:
            self.training_session_week, self.training_shots_taken, self.training_session_goals,self.development = previous
            return False
        return True

    def record_training_shot(self, scored: bool, on_focus: bool = False) -> bool:
        from injuries import active
        if active(self):return False
        if self.coach_meeting_required or self.training_session_week != self.week or self.trained_this_week or self.training_shots_taken >= 3:
            return False
        previous = (self.training_shots_taken, self.training_session_goals,copy.deepcopy(self.development))
        self.training_shots_taken += 1
        self.training_session_goals += int(bool(scored))
        if self.development['session'] is not None:
            self.development['session']['on_focus']+=int(bool(scored) and bool(on_focus))
        if self.save() is False:
            self.training_shots_taken, self.training_session_goals,self.development = previous
            return False
        return True

    def _consume_match_training(self):
        """Each completed appearance consumes its practice, even within a week."""
        self.last_training_week = -1
        self.training_session_week = -1
        self.training_shots_taken = self.training_session_goals = 0
        self.development['session']=None

    def complete_training(self, goals: int) -> float:
        from injuries import active
        if active(self):return 0.0
        if self.coach_meeting_required:
            self.message = COACH_REQUIRED
            return 0.0
        if self.trained_this_week:
            self.message = 'Training is already complete for the next match.'
            return 0.0
        if self.training_session_week != self.week or self.training_shots_taken != 3:
            self.message = 'Complete three shots to unlock the next match.'
            return 0.0
        # Use persisted shots, never a caller-supplied score or an abandoned session.
        goals = self.training_session_goals
        previous = (self.stamina, self.morale, self.last_training_week, self.training_session_week,copy.deepcopy(self.development))
        stamina_gain = 1.25 + goals * 0.25
        morale_change = max(0, goals - 1) * 0.20
        if self.world_unlocked:
            stamina_gain = (-1.0, -0.35, 2.6, 3.6)[goals]
            morale_change = (-3.25, -1.75, 1.0, 2.15)[goals]
        self.stamina = clamp(self.stamina + stamina_gain, 0.0, 20.0)
        self.morale = clamp(self.morale + morale_change, 0.0, 20.0)
        self.last_training_week = self.week
        self.training_session_week = self.week
        self._reward_development_training()
        self.message = f"Training complete: {goals}/3 goals."
        if self.save() is False:
            self.stamina, self.morale, self.last_training_week, self.training_session_week,self.development = previous
            return 0.0
        return self.stamina - previous[0]


    def _simulate_world_round(self) -> None:
        for key, league in self.leagues.items():
            if self.world_unlocked and league.country not in self._active_world_countries:
                continue
            if self.world_unlocked and uses_simplified_model(league.country, EUROPE_PYRAMID_DEPTH) and league.tier > 2:
                continue
            if key == self.league_key or league.round_index >= league.total_rounds:
                continue
            round_rng = random.Random(f'{self.world_seed}:{self.season}:{key}:{league.round_index}') if self.world_unlocked else self.rng
            for home, away in league.pairings():
                league.simulate_fixture(home, away, round_rng)
            league.advance_round()


        if self.world_unlocked:
            self._ensure_competitions()
            self.world_competitions.next_fixture(self.week,self.club.uid if self.club else '',self.nationality,self.national_team_eligible)
            self._refresh_competition_status()

    def _check_national_team(self):
        if self.world_unlocked:
            self._ensure_competitions()
            from international_calendar import window_key
            self.called_up=bool(self.world_competitions.callups.get(self.nationality+':'+window_key(self.season,self.current_date),False))
        else:
            self.called_up=False  # Legacy Free has no official national competition.
        if self.called_up:self.message='You have been called up to the national team!'

    def generate_agent_offers(
        self, guaranteed: bool = False
    ) -> list[tuple[str, str]]:
        if self.life['retired']:self.agent_offers=[];return []
        if self.free_agent:
            result=self._free_agent_offers();self.save();return result
        if not self.transfer_window_open:
            self.agent_offers.clear()
            self.message = (
                "The transfer window is closed. "
                "It opens in July/August and January/February."
            )
            return []
        performance = self.goals / max(1, self.matches)
        current_tier = self.club.tier if self.club else 4
        rise = 0
        if performance >= 0.45 and self.morale >= 11.0:
            rise = 1
        if performance >= 0.85 and self.morale >= 14.0:
            rise = 2
        best_tier = max(1, current_tier - rise)
        maximum = min(5, 1 + int(performance * 4.0) + int(self.morale >= 14.0))
        amount = self.rng.randint(1 if guaranteed else 0, max(1, maximum))
        candidates: list[tuple[str, str]] = []
        leagues = [
            league for league in self.domestic_leagues()
            if (self.world_unlocked or league.country in EUROPE_PYRAMID_DEPTH)
            and best_tier <= league.tier <= min(5, current_tier + 1)
        ]
        # Clubes do mesmo país surgem com maior frequência, mas boas épocas
        # podem abrir portas noutros campeonatos europeus.
        domestic = [league for league in leagues if league.country == self.current_league.country]
        from league_status import league_band,standout
        current_status=league_band(self.current_league.country,current_tier)
        leagues=[l for l in leagues if league_band(l.country,l.tier)>=current_status]
        domestic=[l for l in leagues if l.country==self.current_league.country]
        leagues=domestic+[l for l in leagues if l not in domestic] if not standout(self) else leagues
        if not standout(self) and domestic:leagues=domestic
        if not self.world_unlocked:
            # FREE has exactly one playable division.
            leagues = [self.current_league]
        self.rng.shuffle(leagues)
        seen: set[tuple[str, str]] = set()
        current_rating = self.club.rating if self.club else 60.0
        rating_ceiling = current_rating + 5.0 + performance * 12.0
        for league in (leagues if amount else []):
            clubs = [
                club for club in league.clubs
                if club.name != self.club_name and club.rating <= rating_ceiling
            ]
            if clubs:
                club = self.rng.choice(clubs)
                offer = (club.name, league.key)
                if offer not in seen:
                    candidates.append(offer)
                    seen.add(offer)
            if len(candidates) >= amount:
                break
        if standout(self) and self.life.get('favourite'):
            favourite=next(((t,l) for l in self.domestic_leagues() for t in l.clubs if t.uid==self.life['favourite']),None)
            if favourite:
                t,l=favourite
                if t.uid!=self.club.uid and league_band(l.country,l.tier)>=current_status:
                    offer=(t.name,l.key);candidates=[offer]+[x for x in candidates if x!=offer];candidates=candidates[:max(1,amount)]
        self.agent_offers = candidates
        if candidates:
            import hashlib
            key=hashlib.sha256(repr(candidates).encode()).hexdigest()[:24]
            if self.life.get('offer_talk')!=key:self.life.update(private_meeting='offer',offer_talk=key)
        self.last_offer_week = self.week
        self.message = (
            f"Your agent found {len(candidates)} offer(s)."
            if candidates else 'No offers yet. Score goals and try again.'
        )
        self.save()
        return candidates


    def _maybe_generate_transfer_offers(self) -> None:
        if not self.transfer_window_open:
            self.agent_offers.clear()
            return
        if self.agent_offers:
            return
        performance = self.goals / max(1, self.matches)
        probability = clamp(
            0.10 + performance * 0.30 + max(0.0, self.morale - 10.0) * 0.018,
            0.08,
            0.68,
        )
        if self.rng.random() < probability:
            self.generate_agent_offers(guaranteed=True)
            if self.agent_offers:
                self.message = (
                    f"Your agent received {len(self.agent_offers)} new offer(s)!"
                )


    def accept_transfer(self, club_name: str, league_key: str, contract_terms=None) -> bool:
        if self.life['retired']:return
        same=self.club is not None and self.club.name==club_name and self.league_key==league_key
        from contract_negotiation import renewal
        if same and not renewal(self):return False
        if not self.transfer_window_open and not same:
            self.message = 'Transfers can only be completed during an open window.'
            return
        if not self.is_league_playable(league_key):
            self.message = 'That league requires Scorer World.'
            return
        if (not same and (club_name, league_key) not in self.agent_offers) or not any(c.name==club_name for c in self.leagues[league_key].clubs):
            return
        from contract_negotiation import apply,terms
        from career_life import quote,sync
        team=next(t for t in self.leagues[league_key].clubs if t.name==club_name)
        offer=terms(contract_terms) if contract_terms is not None else dict(years=2,salary=quote(self,team),home='',car='',squad=False)
        if offer is None:return False
        previous_rating=team.rating;previous_rng=self.rng.getstate()
        self.activate_world_country(self.leagues[league_key].country)
        old_uid=self.club.uid if self.club else ''
        previous_development=copy.deepcopy(self.development)
        previous_life=copy.deepcopy(self.life)
        previous_contract=(self.club_name,self.league_key,self.free_agent,list(self.agent_offers),self.cup_active,copy.deepcopy(self.coach_appearance))
        sync(self)
        new_season_contract=self.free_agent and self.week==0 and self.world_competitions is None
        self.club_name = club_name
        self.league_key = league_key
        self.free_agent=False
        self.agent_offers.clear()
        self.cup_active = previous_contract[4] if same else new_season_contract
        self.message = f"Transfer completed to {club_name}."
        if not same:self._select_coach_appearance()
        self._ensure_development()
        if self.club.uid!=old_uid:self.development['transfers']+=1
        apply(self,team,offer)
        if self.save() is False:
            team.rating=previous_rating;self.rng.setstate(previous_rng)
            self.life=previous_life
            self.development=previous_development
            self.club_name,self.league_key,self.free_agent,self.agent_offers,self.cup_active,self.coach_appearance=previous_contract
            self.message='Unable to save your career. Please try again.'
            return False
        return True


    def _finish_world_season(self):
        from season_records import completed_snapshot,keep_best
        from season_transitions import exchange_pyramid
        self._ensure_competitions();self._prepare_world_run_in();book=self.world_competitions;book.complete()
        from season_review import capture
        capture(self)
        self.completed_records=keep_best(self.completed_records,completed_snapshot(self))
        honours.collect_season(self,book)
        self.finish_development_season()
        league=self.current_league;club=self.club;old_tier=club.tier
        position=next(i+1 for i,c in enumerate(league.table()) if c.uid==club.uid)
        # Simulate unvisited national cups as real knockout fixtures, storing only winners.
        for country in WORLD_COUNTRIES:
            cup=book.add_domestic(country,self.leagues,self.cup_weeks);cup.finish()
            self.national_cup_winners[country]=cup.teams[cup.champion]['name']
        from national_campaigns import carried
        self.qualification_snapshot={'season':self.season+1,'entries':book.entrants_for_next_season(self.leagues),'national':carried(book)}
        from domestic_playoffs import movements,reserve_movements
        from two_divisions import rotate_reserve,RELEGATED_MESSAGE
        # Freeze both boundaries from final tables before any club changes division.
        boundaries={}
        for country in WORLD_COUNTRIES:
            upper,lower=self.leagues[country+'|1'],self.leagues[country+'|2']
            up,down=movements(upper,lower,book)
            reserve_down,reserve_up=reserve_movements(lower,self.reserve_clubs(country),book)
            boundaries[country]=(up,down,reserve_down,reserve_up)
        moves=[]
        for country,(up,down,reserve_down,reserve_up) in boundaries.items():
            upper,lower=self.leagues[country+'|1'],self.leagues[country+'|2']
            up_ids={c.uid for c in up};down_ids={c.uid for c in down}
            upper.clubs=[c for c in upper.clubs if c.uid not in down_ids]+up
            lower.clubs=[c for c in lower.clubs if c.uid not in up_ids]+down
            for source,target,clubs in ((lower,upper,up),(upper,lower,down)):
                moves.extend({'uid':c.uid,'from':source.key,'to':target.key} for c in clubs)
            for target_league in (upper,lower):
                for c in target_league.clubs:c.tier,c.league=target_league.tier,target_league.name
            queue,reserve_moves=rotate_reserve(lower,self.leagues[country+'|3'],self.relegation_pools[country],reserve_down,reserve_up)
            self.relegation_pools[country]=queue;moves.extend(reserve_moves)
        self._repair_qualifiers()
        released=club.tier>2
        if not released:self.league_key=league.country+'|'+str(club.tier)
        champions={k:cup.teams[cup.champion] for k,cup in book.tournaments.items() if cup.champion and cup.kind!='qualifying' and not k.startswith('domestic:')}
        self.competition_archive=(self.competition_archive+[{'season':self.season,'winners':champions,'movements':moves,'domestic_winners':dict(self.national_cup_winners)}])[-5:]
        self.world_membership={k:[c.uid for c in l.clubs] for k,l in self.leagues.items()}
        self.world_competitions=None;self.world_run_in=False;self.season+=1
        latest=max((date.fromisoformat(e['date'])for e in self.fixture_history if e.get('played')),default=date(self.season,7,12))
        self.week=max(0,((latest-date(self.season,7,12)).days+6)//7)
        self.morale_ad_week=-1;self.morale_ad_token='';self.last_training_week=-1;self.training_session_week=-1;self.training_shots_taken=0;self.training_session_goals=0
        self.cup_active=True;self.cup_round_index=0;self.cup_history.clear();self.agent_offers.clear();self.last_offer_week=-99
        self.morale=clamp(self.morale+(2 if club.tier<old_tier else -1 if club.tier>old_tier else 0),0,20);self.stamina=clamp(self.stamina+3,0,20)
        self.message=f'Season finished in position {position}. New season {self.season}/{str(self.season+1)[-2:]}.'
        self.international_status={}
        for l in self.leagues.values():
            random.Random(f'{self.world_seed}:{self.season}:{l.key}').shuffle(l.clubs);l.schedule_version=4;l.schedule_variant=0;l.round_index=0;l.scorer_goals.clear();l.format_groups=None
            for c in l.clubs:c.played=c.won=c.drawn=c.lost=c.goals_for=c.goals_against=c.points=0
        self.matches=self.goals=self.missed_chances=0;self.form_goals.clear()
        if released:self._release_contract(RELEGATED_MESSAGE,club)
        from season_review import finalize
        finalize(self)

    def _finish_season(self) -> None:
        if self.world_unlocked:
            self._finish_world_season();return
        from season_review import capture
        capture(self)
        from season_records import completed_snapshot,keep_best
        self.completed_records=keep_best(self.completed_records,completed_snapshot(self))
        league = self.current_league
        honours.collect_season(self)
        self.finish_development_season()
        table = league.table()
        position = next(
            (index + 1 for index, club in enumerate(table) if club.name == self.club_name),
            len(table),
        )
        simplified = self.world_unlocked and uses_simplified_model(league.country, EUROPE_PYRAMID_DEPTH)
        promoted = (league.tier == 2 and position <= 3) if simplified else (position <= 3 or (4 <= position <= 7 and self.rng.random() < 0.35))
        relegated = (league.tier == 1 and position > len(table) - 3) if simplified else position > len(table) - 2
        old_club = self.club
        target_tier = league.tier - 1 if promoted else league.tier + 1 if relegated else league.tier
        target_key = f"{league.country}|{target_tier}"
        if not self.world_unlocked:
            # FREE never crosses the single playable division boundary.
            promoted = relegated = False
            target_tier = league.tier
            target_key = self.league_key
        # Move all three ranked clubs, rather than only the hero against a
        # rating-selected replacement. Hidden legacy tiers are preserved until
        # their current season ends, then the hero continues in division two.
        if self.world_unlocked:
            for country in sorted(self._active_world_countries):
                if not uses_simplified_model(country, EUROPE_PYRAMID_DEPTH):
                    continue
                upper, lower = self.leagues[country+'|1'], self.leagues[country+'|2']
                exchange_three(upper, lower)
        if simplified and old_club:
            if league.tier > 2:
                lower = self.leagues[league.country+'|2']
                displaced = lower.table()[-1]
                lower.clubs.remove(displaced)
                league.clubs.remove(old_club)
                lower.clubs.append(old_club)
                league.clubs.append(displaced)
                old_club.tier, old_club.league = 2, lower.name
                displaced.tier, displaced.league = league.tier, league.name
            self.league_key = league.country+'|'+str(old_club.tier)
        elif not simplified and old_club and target_key in self.leagues and target_key != self.league_key:
            target = self.leagues[target_key]
            displaced = min(target.clubs, key=lambda club: club.rating)
            target.clubs.remove(displaced)
            league.clubs.remove(old_club)
            league.clubs.append(CareerClub(displaced.name, league.country, league.name, league.tier, displaced.rating, uid=displaced.uid))
            target.clubs.append(
                CareerClub(old_club.name, league.country, target.name, target_tier, old_club.rating + (2 if promoted else -2), uid=old_club.uid)
            )
            self.league_key = target_key
        if self.world_competitions is not None:
            winners={}
            for key,cup in self.world_competitions.tournaments.items():
                winner=cup.finish();winners[key]=cup.teams[winner]
            self.competition_archive=(self.competition_archive+[{'season':self.season,'winners':winners}])[-5:]
            self.world_competitions=None
        self.season += 1
        self.morale_ad_week = -1
        self.morale_ad_token = ""
        self.week = 0
        self.last_training_week = -1
        self.training_session_week = -1
        self.training_shots_taken = 0
        self.training_session_goals = 0
        self.cup_active = True
        self.cup_round_index = 0
        self.cup_history.clear()
        self.agent_offers.clear()
        self.last_offer_week = -99
        self.morale = clamp(self.morale + (2 if promoted else -1 if relegated else 0), 0, 20)
        self.stamina = clamp(self.stamina + 3.0, 0, 20)
        self.message = f"Season finished in position {position}. New season {self.season}/{str(self.season + 1)[-2:]}."
        self.international_status={}
        self.national_cup_winners={}
        for world_league in self.leagues.values():
            random.Random(f"{self.world_seed}:{self.season}:{world_league.key}").shuffle(world_league.clubs)
            world_league.schedule_version = 4
            world_league.schedule_variant = 0
            world_league.round_index = 0
            world_league.scorer_goals.clear()
            for club in world_league.clubs:
                club.played = club.won = club.drawn = club.lost = 0
                club.goals_for = club.goals_against = club.points = 0
        self.goals = 0
        self.matches = 0
        self.missed_chances = 0
        self.form_goals.clear()
        from season_review import finalize
        finalize(self)


    def save(self) -> bool:
        from career_life import sync
        previous_life=copy.deepcopy(self.life)
        sync(self)
        if self._save_slot == 'world' and not self.world_unlocked:
            return False
        if not self.club_name and not self.free_agent:
            return True
        if self.world_unlocked and self._needs_two_division_backup and self.save_path.exists():
            backup=self.save_path.with_suffix('.two-divisions-backup.json')
            if not backup.exists():
                temporary=None
                try:
                    with tempfile.NamedTemporaryFile(dir=backup.parent,prefix='.two-divisions-',delete=False) as output:
                        temporary=Path(output.name);output.write(self.save_path.read_bytes());output.flush();os.fsync(output.fileno())
                    os.replace(temporary,backup)
                except OSError:
                    if temporary is not None:temporary.unlink(missing_ok=True)
                    return False
            self._needs_two_division_backup=False
        league = self.current_league
        archived_depths = {}
        if self.world_unlocked:
            for other in self.leagues.values():
                if other.tier > 2 and uses_simplified_model(other.country, EUROPE_PYRAMID_DEPTH):
                    archived_depths[other.country] = max(archived_depths.get(other.country, 0), other.tier)
        data = {
            "save_version": self.SAVE_VERSION,
            "edition": self.product_mode,
            "domestic_format_version": self.domestic_format_version if self.world_unlocked else 0,
            "domestic_schedule": __import__("domestic_formats").state(league),
            "domestic_model_version": 2 if self.world_unlocked else 1,
            "relegation_pools": self.relegation_pools if self.world_unlocked else {},
            "free_agent": self.free_agent,
            "released_club": self.released_club,
            "legacy_domestic_depths": archived_depths,
            "free_start_key": self.free_start_key,
            "display_aliases": self.display_aliases if self.world_unlocked else {},
            "world_state": {k: {'clubs': [asdict(c) for c in v.clubs], 'round': v.round_index,
                                 'scorers': v.scorer_goals, 'name': v.name, 'schedule': v.schedule_version, 'schedule_variant': v.schedule_variant, 'domestic_schedule': __import__('domestic_formats').state(v)}
                            for k, v in self.leagues.items()
                            if self.world_unlocked and (v.country in self._active_world_countries or self.world_run_in) and k != self.league_key},
            "completed_records": self.completed_records,
            "season_review": self.season_review,
            "division_stats": self.division_stats,
            "player_name": self.player_name,
            "nationality": self.nationality,
            "season": self.season,
            "week": self.week,
            "stamina": self.stamina,
            "morale": self.morale,
            "morale_ad_week": self.morale_ad_week,
            "morale_ad_token": self.morale_ad_token,
            "club_name": self.club_name,
            "league_key": self.league_key,
            "matches": self.matches,
            "goals": self.goals,
            "missed_chances": self.missed_chances,
            "form_goals": self.form_goals,
            "international_caps": self.international_caps,
            "international_goals": self.international_goals,
            "called_up": self.called_up,
            "world_seed": self.world_seed,
            "last_result": self.last_result,
            "message": self.message,
            "post_match_stage": self.post_match_stage,
            "honours": self.honours,
            "title_events": self.title_events,
            "life": self.life,
            "press_state": self.press_state,
            "coach_appearance": self.coach_appearance,
            "coach_state": self.coach_state,
            "national_coach_state": self.national_coach_state,
            "development": self._ensure_development(),
            "training_gate_version": 2,
            "last_training_week": self.last_training_week,
            "training_session_week": self.training_session_week,
            "training_shots_taken": self.training_shots_taken,
            "training_session_goals": self.training_session_goals,
            "cup_active": self.cup_active,
            "cup_round_index": self.cup_round_index,
            "cup_history": self.cup_history,
            "national_cup_winners": self.national_cup_winners,
            "fixture_history": self.fixture_history,
            "agent_offers": self.agent_offers,
            "last_offer_week": self.last_offer_week,
            "league_round": league.round_index,
            "schedule_version": league.schedule_version,
            "schedule_variant": league.schedule_variant,
            "league_name": league.name,
            "clubs": [asdict(club) for club in league.clubs],
            "scorers": league.scorer_goals,
            "international_status": self.international_status,
            "world_competitions": self.world_competitions.to_dict() if self.world_unlocked and self.world_competitions is not None else None,
            "competition_archive": self.competition_archive if self.world_unlocked else [],
            "qualification_snapshot": self.qualification_snapshot if self.world_unlocked else None,
            "world_membership": self.world_membership if self.world_unlocked else None,
            "world_run_in": self.world_run_in if self.world_unlocked else False,
            "active_world_countries": sorted(self._active_world_countries) if self.world_unlocked else [],
        }
        try:
            envelope = {
                "save_version": self.SAVE_VERSION,
                "career": data,
                "locked_world_career": self._locked_world_career,
            }
            target = self.save_path
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8", dir=target.parent,
                    prefix=".striker-", suffix=".tmp", delete=False,
                ) as output:
                    temporary = Path(output.name)
                    json.dump(envelope, output, ensure_ascii=False)
                    output.flush()
                    os.fsync(output.fileno())
                os.replace(temporary, target)
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
        except OSError:
            self.life=previous_life
            self.message = 'Unable to save your career. Please try again.'
            return False
        return True


    def backup_before_new_game(self) -> bool:
        """Preserve the current save atomically before the user starts a new career."""
        temporary = None
        try:
            source = self.save_path
            if not source.exists():
                return True
            content = source.read_bytes()
            with tempfile.NamedTemporaryFile(dir=source.parent, prefix=".striker-backup-",
                                             suffix=".tmp", delete=False) as output:
                temporary = Path(output.name)
                output.write(content)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, source.with_suffix(".previous.json"))
            return True
        except OSError:
            self.message = 'Unable to back up your previous career. New game cancelled.'
            return False
        finally:
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass  # Cleanup failure must not allow a new career to replace the save.

    def load(self) -> bool:
        # Work on isolated state: a damaged save must not partially replace a career.
        candidate = object.__new__(type(self))
        candidate.__dict__ = {key: (value if key == "entitlements" else copy.deepcopy(value))
                              for key, value in self.__dict__.items()}
        if candidate._load_saved_state():
            self.__dict__.update(candidate.__dict__)
            return bool(self.club_name) or self.free_agent
        return False

    def _load_saved_state(self, document=None) -> bool:
        try:
            if document is None and not self.save_path.exists():
                return
            data = json.loads(self.save_path.read_text(encoding="utf-8") if document is None else document)
            if not isinstance(data, dict):
                return
            raw = data
            version = int(raw.get("save_version", self.LEGACY_SAVE_VERSION))
            if version == self.LEGACY_SAVE_VERSION:
                active = dict(raw)
                active["save_version"] = self.SAVE_VERSION
                locked = None
            elif version == self.SAVE_VERSION:
                candidate = raw.get("career")
                locked_candidate = raw.get("locked_world_career")
                active = dict(candidate) if isinstance(candidate, dict) else None
                locked = dict(locked_candidate) if isinstance(locked_candidate, dict) else None
            else:
                return


            self._locked_world_career = locked
            if self.world_unlocked and self._locked_world_career is not None:
                active = self._locked_world_career
                self._locked_world_career = None
            if active is None:
                return
            if self._save_slot == "world" and active.get("edition") != "WORLD":
                return False  # No automatic or file-based Free-to-World conversion.
            if self.world_unlocked and active.get('edition') == 'WORLD':
                self.domestic_format_version=active.get('domestic_format_version',0)
                if type(self.domestic_format_version)is not int or self.domestic_format_version not in (0,1):raise ValueError('Unsupported domestic formats')
                self.world_seed=int(active.get('world_seed',self.world_seed));self.season=int(active.get('season',self.season))
                self.leagues={};self._build_world()
                self.world_competitions=None;self.qualification_snapshot=None;self.world_membership=None;self.world_run_in=False
                saved_states=active.get('world_state',{})
                if not isinstance(saved_states,dict):raise ValueError('Invalid saved World state')
                model_version=active.get('domestic_model_version')
                if model_version is not None and (type(model_version)is not int or model_version not in (1,2)):raise ValueError('Unsupported domestic model')
                saved_depths=active.get('legacy_domestic_depths',{})
                if not isinstance(saved_depths,dict) or any(c not in WORLD_COUNTRIES or type(d)is not int or d not in (3,4,5) for c,d in saved_depths.items()):raise ValueError('Invalid archived domestic divisions')
                depths={c:EUROPE_PYRAMID_DEPTH.get(c,4 if c in ('Brazil','Argentina','Mexico') or model_version is None else 2) for c in WORLD_COUNTRIES}
                if model_version==2:depths={c:max(3,d) for c,d in depths.items()}
                for c,d in saved_depths.items():depths[c]=max(depths[c],d)
                for saved_key in [active.get('league_key','')]+list(saved_states):
                    c,sep,t=str(saved_key).partition('|')
                    if sep and c in WORLD_COUNTRIES and t in ('3','4','5'):depths[c]=max(depths[c],int(t))
                self.leagues={};self._build_world(depths,legacy_layout=True);self.relegation_pools={}
                self._ensure_reserves()
                from domestic_formats import initialize_world
                initialize_world(self)
            membership=active.get('world_membership')
            if membership is not None and self.world_unlocked:
                if not isinstance(membership,dict) or set(membership)!=set(self.leagues):raise ValueError('Invalid World membership')
                pool={c.uid:c for l in self.leagues.values() for c in l.clubs}
                flat=[uid for ids in membership.values() for uid in ids]
                if len(flat)!=len(set(flat)) or set(flat)!=set(pool):raise ValueError('Invalid global club identity')
                for key,ids in membership.items():
                    l=self.leagues[key]
                    if len(ids)!=len(l.clubs) or any(pool[uid].country!=l.country for uid in ids):raise ValueError('Invalid league membership')
                    l.clubs=[pool[uid] for uid in ids]
                    for c in l.clubs:c.tier,c.league=l.tier,l.name
                self.world_membership=membership
            key_for_access = str(active.get("league_key", FREE_LEAGUE_KEY))
            chosen = str(active.get('free_start_key', FREE_LEAGUE_KEY))
            valid_starts = {f'{c}|{4 if c == "England" else EUROPE_PYRAMID_DEPTH.get(c, 1)}' for c in WORLD_COUNTRIES}
            self.free_start_key = chosen if chosen in valid_starts or (self.world_unlocked and chosen in self.leagues) else FREE_LEAGUE_KEY
            saved_country, _, saved_tier = key_for_access.partition('|')
            legacy_active = (self.world_unlocked and active.get('edition') == 'WORLD'
                             and saved_country in WORLD_COUNTRIES
                             and uses_simplified_model(saved_country, EUROPE_PYRAMID_DEPTH)
                             and saved_tier in ('3', '4','5') and key_for_access in self.leagues)
            if (active.get('edition') == 'WORLD' and not self.world_unlocked) or (not self.is_league_playable(key_for_access) and not legacy_active):
                self._locked_world_career = active
                self.message = (
                    'WORLD career preserved. Restore World access to continue it.'
                )
                return True
            data = active
            for name in ("national_cup_winners", "scorers", "international_status"):
                if not isinstance(data.get(name, {}), dict):
                    raise ValueError("Invalid saved mapping")
            for name in ("form_goals", "cup_history", "fixture_history", "agent_offers", "clubs"):
                if not isinstance(data.get(name, []), list):
                    raise ValueError("Invalid saved list")
            for name in ("player_name", "club_name", "nationality", "message", "last_result"):
                if name in data and not isinstance(data[name], str):
                    raise ValueError("Invalid saved text")
            for name in ("morale", "stamina"):
                value = float(data.get(name, 10))
                if not math.isfinite(value) or not 0 <= value <= 20:
                    raise ValueError("Invalid saved player state")
            if data.get("save_version") != self.SAVE_VERSION:
                return
            key = data.get("league_key", "England|4")
            if key not in self.leagues:
                return
            self.world_seed = int(data.get("world_seed", self.world_seed))
            self.rng = random.Random(self.world_seed + int(data.get("week", 0)))
            from season_records import valid_record
            raw_records=data.get("completed_records",[])
            self.completed_records=[dict(r) for r in raw_records if valid_record(r)][-256:] if isinstance(raw_records,list) else []
            self.player_name = data.get("player_name", self.player_name)
            self.nationality = data.get("nationality", self.nationality)
            self.season = int(data.get("season", 2026))
            self.week = int(data.get("week", 0))
            self.stamina = float(data.get("stamina", 10.0))
            self.morale = float(data.get("morale", 10.0))
            self.morale_ad_week = int(data.get("morale_ad_week", -1))
            self.morale_ad_token = str(data.get("morale_ad_token", ""))[:80]
            self.club_name = data.get("club_name", "")
            self.free_agent=data.get('free_agent',False)
            if type(self.free_agent)is not bool:raise ValueError('Invalid contract state')
            self.released_club=data.get('released_club')
            if self.released_club is not None and (not isinstance(self.released_club,dict) or set(self.released_club)!={'uid','name','country','season'} or any(not isinstance(self.released_club[x],str) for x in ('uid','name','country')) or type(self.released_club['season'])is not int):raise ValueError('Invalid release history')
            self.league_key = key
            self.matches = int(data.get("matches", 0))
            self.goals = int(data.get("goals", 0))
            self.missed_chances = int(data.get("missed_chances", 0))
            self.form_goals = [int(value) for value in data.get("form_goals", [])][-8:]
            self.international_caps = int(data.get("international_caps", 0))
            self.international_goals = int(data.get("international_goals", 0))
            self.called_up = bool(data.get("called_up", False))
            self.last_result = data.get("last_result", "")
            self.message = 'Career loaded.'
            self.last_training_week = int(data.get("last_training_week", -1))
            self.training_session_week = int(data.get("training_session_week", self.last_training_week))
            self.training_shots_taken = int(data.get("training_shots_taken", 0))
            self.training_session_goals = int(data.get("training_session_goals", 0))
            if not 0 <= self.training_session_goals <= self.training_shots_taken <= 3:
                raise ValueError("Invalid saved training state")
            if data.get('training_gate_version') != 2 and self.last_training_week == self.week:
                self._consume_match_training()
            self.honours = honours.clean(data.get('honours'))
            from title_events import clean as clean_title_events
            self.title_events=clean_title_events(data.get('title_events'),self.honours)
            from career_life import clean as clean_life
            self.life=clean_life(data.get('life'),self)
            self.post_match_stage = data.get('post_match_stage','')
            if self.post_match_stage not in ('','newspaper','coach'):self.post_match_stage=''
            self.press_state = newspaper.clean_state(data.get('press_state'))
            from international_calendar import is_national_friendly
            if self.post_match_stage=='newspaper' and is_national_friendly(self.press_state.get('report') or {}):self.post_match_stage=''
            self.coach_appearance = clean_appearance(data.get('coach_appearance'))
            self._select_coach_appearance()
            self.coach_state = clean_state(data.get('coach_state'))
            self.national_coach_state = clean_state(data.get('national_coach_state'))
            self.preparation_token = ''
            if 'coach_state' not in data:
                # Adopt only known recent club form. Keep partial training
                # intact; require the meeting before it resumes.
                self.coach_state = fresh_state(self.club.uid if self.club else '', self.form_goals)
            migrated_cup_round = sum(
                1 for cup_week in self.cup_weeks if cup_week < self.week
            )
            self.cup_active = bool(data.get("cup_active", True))
            self.cup_round_index = int(
                data.get("cup_round_index", migrated_cup_round)
            )
            self.cup_history = [
                str(value) for value in data.get("cup_history", [])
            ][-8:]
            self.national_cup_winners = {
                str(country): str(winner)
                for country, winner in data.get("national_cup_winners", {}).items()
            }
            self.fixture_history = [
                dict(value) for value in data.get("fixture_history", [])
                if isinstance(value, dict)
            ][-128:]
            for entry in self.fixture_history:
                if entry.get('played') is False and entry.get('absence') in __import__('injuries').NAMES:
                    entry['played']=True;entry['player_played']=False
                if "moments" in entry:
                    entry["moments"] = clean_moments(entry["moments"])
                if key == FREE_LEAGUE_KEY and entry.get("competition") == "Liga Scorer":
                    entry["competition"] = "Scorer League"
                status = entry.get("status")
                if isinstance(status, str) and status.startswith("Jornada "):
                    entry["status"] = "Matchweek " + status[len("Jornada "):]
            self.agent_offers = [
                (str(value[0]), str(value[1]))
                for value in data.get("agent_offers", [])
                if isinstance(value, (list, tuple)) and len(value) == 2
                and str(value[1]) in self.leagues
                and self.is_league_playable(str(value[1]))
                and any(c.name==str(value[0]) for c in self.leagues[str(value[1])].clubs)
            ][:5]
            self.last_offer_week = int(data.get("last_offer_week", -99))
            schedule_version = int(data.get("schedule_version", 1))
            if schedule_version not in (1, 2, 3, 4):
                raise ValueError("Unsupported saved schedule")
            for world_league in self.leagues.values():
                world_league.schedule_version = schedule_version
            league = self.current_league
            saved_league_name = data.get("league_name")
            if not self.world_unlocked and key == FREE_LEAGUE_KEY and saved_league_name in (
                "England Division 4", "Divisão Striker", "Divisão Scorer", "Liga Scorer"
            ):
                saved_league_name = "Scorer League"
            if saved_league_name:
                try:
                    league.name = sanitize_local_display_name(saved_league_name, limit=56)
                except ValueError:
                    pass
            saved_clubs = data.get("clubs", [])
            if saved_clubs:
                league.clubs = [CareerClub(**club) for club in saved_clubs]
            if not self.world_unlocked:
                for club in league.clubs:
                    club.league = league.name
            for club in league.clubs:
                ensure_club_uid(club)
            league.round_index = int(data.get("league_round", 0))
            league.schedule_variant=data.get("schedule_variant",0)
            from alternating_schedule import valid_variant
            if not valid_variant(len(league.clubs),league.schedule_version,league.schedule_variant):raise ValueError("Invalid schedule variant")
            from domestic_formats import restore
            restore(league,data.get("domestic_schedule"))
            if schedule_version == 1:
                # Upgrade only if every completed fixture retains its opponent
                # and venue. Never silently rewrite past home/away results.
                played = range(min(max(0, league.round_index), league.total_rounds))
                old_fixtures = [[(h.name, a.name) for h, a in league.pairings(r)] for r in played]
                league.schedule_version = 2
                compatible = all(old == [(h.name, a.name) for h, a in league.pairings(r)]
                                 for r, old in enumerate(old_fixtures))
                for world_league in self.leagues.values():
                    world_league.schedule_version = 2 if compatible else 1
            league.scorer_goals = {
                str(name): int(goals) for name, goals in data.get("scorers", {}).items()
            }
            league.migrate_scorer_names(protected_name=self.player_name)
            # Migrate the active player's spelling and scorer key together.
            # Do not overwrite another scorer if an older save has a collision.
            formatted_name = capitalise_player_initials(self.player_name)
            if formatted_name != self.player_name and formatted_name not in league.scorer_goals:
                if self.player_name in league.scorer_goals:
                    league.scorer_goals[formatted_name] = league.scorer_goals.pop(self.player_name)
                self.player_name = formatted_name
            if self.world_unlocked:
                states = data.get('world_state', {})
                if not isinstance(states, dict):
                    raise ValueError('Invalid saved World state')
                for state_key, state in states.items():
                    if state_key not in self.leagues or not isinstance(state, dict):
                        raise ValueError('Invalid World league')
                    other = self.leagues[state_key]
                    other.clubs = [CareerClub(**c) for c in state['clubs']]
                    for club in other.clubs:
                        ensure_club_uid(club)
                    other.round_index = int(state['round'])
                    restore(other,state.get('domestic_schedule'))
                    other.scorer_goals = {str(k): int(v) for k, v in state['scorers'].items()}
                    other.name = str(state.get('name', other.name))
                    other.schedule_version = int(state.get('schedule', 2))
                    other.schedule_variant=state.get('schedule_variant',0)
                    if not valid_variant(len(other.clubs),other.schedule_version,other.schedule_variant):raise ValueError('Invalid schedule variant')
                    if not 0 <= other.round_index <= other.total_rounds or other.schedule_version not in (1, 2, 3, 4):
                        raise ValueError('Invalid World progress')
            from mirrored_schedule import upgrade_if_compatible
            for scheduled_league in self.leagues.values():upgrade_if_compatible(scheduled_league)
            from alternating_schedule import upgrade_if_compatible as improve_alternation
            active_uid=self.club.uid if self.club else None
            for scheduled_league in self.leagues.values():
                improve_alternation(scheduled_league,active_uid if scheduled_league is self.current_league else None)
            aliases = data.get('display_aliases', {})
            if self.world_unlocked and aliases and any(aliases.get(k) for k in ('clubs', 'leagues', 'players')):
                from name_packs import validate_pack
                self.display_aliases = validate_pack(aliases, self.leagues, max_names=sum(len(v.clubs)*13+1 for v in self.leagues.values()))
                self._alias_pattern = None
                self.alias_revision += 1
            self._active_world_countries = {self.current_league.country} | ({self.leagues[k].country for k in data.get("world_state", {})} if self.world_unlocked else set())
            if self.world_unlocked and 'active_world_countries' in data:
                countries=data['active_world_countries']
                if not isinstance(countries,list) or len(countries)>220 or any(c not in WORLD_COUNTRIES for c in countries):raise ValueError('Invalid active countries')
                self._active_world_countries=set(countries)|{self.current_league.country}
            self._skip_reserved_cup_breaks()
            self.international_status.update(data.get("international_status", {}))
            if self.world_unlocked and data.get('world_competitions') is not None:
                from world_competitions import CompetitionBook
                self.world_competitions=CompetitionBook.from_dict(data['world_competitions'])
                if self.world_competitions.season!=self.season or self.world_competitions.seed!=self.world_seed:
                    raise ValueError('World competition season mismatch')
                pool={c.uid for l in self.leagues.values() for c in l.clubs}
                for cup in self.world_competitions.tournaments.values():
                    if not cup.national and not set(cup.teams)<=pool:raise ValueError('Unknown competition club')
                    if cup.national and not set(cup.teams)<=set(self.world_competitions.nations):raise ValueError('Unknown competition nation')
            archive=data.get('competition_archive',[])
            if not isinstance(archive,list) or len(archive)>5:raise ValueError('Invalid competition archive')
            for item in archive:
                if not isinstance(item,dict) or type(item.get('season'))is not int or not isinstance(item.get('winners'),dict) or len(item['winners'])>256:raise ValueError('Invalid season history')
                for team in item['winners'].values():
                    if not isinstance(team,dict) or not isinstance(team.get('name'),str) or not 1<=len(team['name'])<=100:raise ValueError('Invalid archived winner')
                if not isinstance(item.get('movements',[]),list) or len(item.get('movements',[]))>4096:raise ValueError('Invalid movement history')
            self.competition_archive=archive if self.world_unlocked else []
            self.world_run_in=data.get('world_run_in',False) if self.world_unlocked else False
            if type(self.world_run_in)is not bool:raise ValueError('Invalid run-in state')
            snapshot=data.get('qualification_snapshot')
            if snapshot is not None and self.world_unlocked:
                if not isinstance(snapshot,dict) or set(snapshot)-{'national'}!={'season','entries'} or snapshot['season']!=self.season or not isinstance(snapshot['entries'],dict) or len(snapshot['entries'])>16:raise ValueError('Invalid qualification snapshot')
                if any(not isinstance(v,list) or len(v)>36 for v in snapshot['entries'].values()):raise ValueError('Invalid qualified entrants')
                from world_competitions import CLUB_FIELDS,LEGACY_CLUB_FIELDS
                expected=CLUB_FIELDS
                if not LEGACY_CLUB_FIELDS<=set(snapshot['entries']):raise ValueError('Missing qualification fields')
                pool={c.uid for l in self.leagues.values() for c in l.clubs}
                seen=set()
                for key,teams in snapshot['entries'].items():
                    if key not in expected and key not in ('nations_a','nations_b','nations_c','nations_d'):raise ValueError('Unknown qualification')
                    if key in expected and len(teams)!=expected[key]:raise ValueError('Invalid entrant count')
                    ids=[]
                    for team in teams:
                        if not isinstance(team,dict) or not isinstance(team.get('uid'),str) or not isinstance(team.get('name'),str) or not isinstance(team.get('country'),str) or type(team.get('rating'))not in (int,float) or not math.isfinite(team['rating']) or not 0<=team['rating']<=100:raise ValueError('Invalid qualified team')
                        if key in expected and team['uid'] not in pool:raise ValueError('Unknown qualified club')
                        ids.append(team['uid'])
                    if len(ids)!=len(set(ids)):raise ValueError('Duplicate qualifiers')
                    if key in ('ucl','uel','uecl'):
                        if seen.intersection(ids):raise ValueError('Club qualified twice in Europe')
                        seen.update(ids)
                if 'national'in snapshot:
                    from national_campaigns import validate
                    snapshot['national']=validate(snapshot['national'],self.season)
                self.qualification_snapshot=snapshot
            if self.world_unlocked:self._restore_two_divisions(data)

            # Mantém todos os outros campeonatos na mesma semana da carreira
            # depois de fechar e voltar a abrir o jogo.
            for other_key, other_league in self.leagues.items():
                if self.world_unlocked and other_league.tier>2:continue
                if other_key == self.league_key or (self.world_unlocked and (other_league.country not in self._active_world_countries or other_key in data.get('world_state', {}))):
                    continue
                target_round = min(league.round_index, other_league.total_rounds)
                while other_league.round_index < target_round:
                    for home, away in other_league.pairings():
                        other_league.simulate_fixture(home, away, self.rng)
                    other_league.advance_round()
            from season_review import clean as clean_review
            self.season_review=clean_review(data.get('season_review'))
            from division_records import clean as clean_divisions
            self.division_stats=clean_divisions(data.get('division_stats'),self)
            self.development=clean_development(data.get('development'),self.season,self.goals,self.matches)
            self._ensure_development();self._recognise_development()
            if self.training_session_week!=self.week:self.development['session']=None
            if self.world_unlocked:
                from league_status import club_rating
                for league in self.leagues.values():
                    for team in league.clubs:
                        baseline=club_rating(team)
                        bonus=self.life['squad_investments'].get(team.uid,0)
                        team.rating=max(baseline,min(99.,baseline+bonus))
            return True
        except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
            # Keep both the original file and all pre-load state intact.
            return False




