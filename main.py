"""Striker — jogo de carreira de um avançado em Python/Kivy.


Controlos
---------
Os menus controlam a carreira, treino, agente e jogos completos.
ESPAÇO / clique na zona inferior durante uma oportunidade: rematar.
Clique/toque dentro da baliza: apontar diretamente e rematar.
Setas ou WASD: mover manualmente a mira.
C: voltar à mira automática.
R: repor as estatísticas.
ESC: sair.


A partida e o estádio usam o Canvas do Kivy. Os menus usam layouts Kivy
responsivos sem ficheiros KV. A carreira é guardada automaticamente.
"""


from __future__ import annotations
from match_moments import match_stakes, late_opportunity, chance_moment
from opportunity_sequences import plan_opportunities, make_delivery, TEXT as OPPORTUNITY_TEXT, TIMING as OPPORTUNITY_TIMING
from coach import REQUIRED as COACH_REQUIRED
from finishing_balance import PENALTY_PROBABILITY


import json
import math
import random
import struct
import urllib.parse
import urllib.request
import wave
from datetime import date
from pathlib import Path
from typing import Iterable, Optional


from kivy.config import Config




Config.set("graphics", "minimum_width", "320")
Config.set("graphics", "minimum_height", "240")
Config.set("graphics", "width", "1280")
Config.set("graphics", "height", "720")
Config.set("graphics", "resizable", "1")




import release_settings
if getattr(release_settings,"DESKTOP_WINDOWS",False):
    Config.set("graphics","fullscreen","auto")

from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.core.image import Image as CoreImage
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import (
    ClearBuffers,
    ClearColor,
    Color,
    Ellipse,
    Fbo,
    Line,
    Mesh,
    PopMatrix,
    PushMatrix,
    Rectangle,
    RoundedRectangle,
    Translate,
    Triangle,
)
from kivy.graphics.texture import Texture
from kivy.uix.widget import Widget
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label as UiLabel
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.metrics import dp
import edition
from device_locale import phone_country, phone_locale_tag
from anonymous_stats import create_statistics
from localization import Localizer, using
from ui_localization import localized_call, LocalizedPopup as Popup, LocalizedInput as TextInput
from advertising import create_ad_breaks
from menu_ui import CareerMenu, MENU_VIEWS, FlowLabel, TouchButton, MatchNotice
from kivy.utils import platform




Window.clearcolor = (0.025, 0.055, 0.075, 1.0)




from career import realistic_goal_means, expected_highlight_goals, teammate_goal_mean, GRAVITY, GOAL_WIDTH, GOAL_HEIGHT, GOAL_DEPTH, VEIL_TOP_DEPTH, VEIL_TOUCH_DEPTH, VEIL_SAG, VEIL_SLOPE_LENGTH, VEIL_PATH_LENGTH, NET_RIPPLE_DURATION, PHYSICS_STEP, POST_RADIUS, BALL_RADIUS, START_Y, GOALKEEPER_Y, GOALKEEPER_SCALE, PLAYER_SCALE, FIELD_PLAYER_SCALE, HEADER_BALL_HEIGHT, STAND_CONCRETE, STAND_RISER, STAND_TREAD, STAND_EDGE, STAND_RAIL, STAND_ROOF, STAND_ROWS, STAND_CORNER_X, STAND_FRONT_Y, STAND_ROW_DEPTH, STAND_TREAD_DEPTH, STAND_ROW_RISE, SHOT_ORIGINS, HEADER_ORIGINS, PENALTY_ORIGIN, FREE_KICK_ORIGINS, CAMERA_POSITION, CAMERA_VERTICAL_FOV, clamp, length3, dot3, subtract3, normalize3, CAMERA_FORWARD, CAMERA_RIGHT, CAMERA_UP, Ball, NetRipple, FieldPlayer, EUROPE_PYRAMID_DEPTH, EUROPE_COUNTRIES, WORLD_COUNTRIES, club_kit, poisson_goal, CareerClub, CareerMode

def force_android_landscape() -> None:
    """Pede landscape ao Android, tanto em APK como no Pydroid/Kivy Launcher."""
    if platform != "android":
        return


    # python-for-android expõe normalmente a Activity por este caminho.
    try:
        from android import mActivity


        mActivity.setRequestedOrientation(6)  # SENSOR_LANDSCAPE
        return
    except (ImportError, AttributeError):
        pass


    # Fallback para distribuições Android que só expõem a Activity via PyJNIus.
    try:
        from jnius import autoclass


        activity_info = autoclass("android.content.pm.ActivityInfo")
        python_activity = autoclass("org.kivy.android.PythonActivity")
        python_activity.mActivity.setRequestedOrientation(
            activity_info.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
        )
    except Exception:
        # O desenho mostra uma indicação para rodar o equipamento se o host
        # bloquear alterações de orientação.
        pass




class StrikerGame(Widget):
    """Widget principal: simulação, controlos e renderização."""


    STATE_BUILDUP = "buildup"
    STATE_AIMING = "aiming"
    STATE_SHOT = "shot"
    STATE_RESULT = "result"


    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        import release_settings
        from shot_geometry import GoalGeometry
        self.desktop_windows=bool(getattr(release_settings,'DESKTOP_WINDOWS',False))
        self.goal_geometry=GoalGeometry.for_profile(self.desktop_windows)


        self.ball = Ball()
        self.shot_origin_x = 0.0
        self.shot_origin_y = START_Y
        self.last_origin_index = -1
        self.player_kick_progress = 0.0
        self.shot_type = "kick"
        self.match_opportunities = ()
        self.current_opportunity = None
        self.buildup_progress = 0.0
        self.buildup_actors = []
        self.buildup_blocker = None
        self.onside_defender = None
        self.frozen_scene_time = None
        self.one_on_one = False
        self.field_players: list[FieldPlayer] = []
        self.last_field_collision: Optional[tuple[str, float, float]] = None
        self.state = self.STATE_AIMING
        self.state_age = 0.0
        self.elapsed = 0.0


        self.aim_x = 0.0
        self.aim_z = 1.15
        self.aim_phase = 0.0
        self.power_phase = math.pi / 2.0
        self.power = 0.82
        self.auto_aim = True
        self.aim_direction = 1.0
        self.aim_horizontal_mix = 1.73
        self.aim_vertical_ratio = 0.67
        self.aim_vertical_mix = 1.31
        self.aim_horizontal_offset = 0.0
        self.aim_vertical_offset = 0.8
        self.aim_center_x = 0.0
        self.aim_center_z = self.goal_height * 0.50
        self.aim_amplitude_x = self.goal_half_width + 0.48
        self.aim_amplitude_z = (self.goal_height + 0.40) * 0.50
        self.aim_speed_pulse = 0.0


        self.goalkeeper_x = 0.0
        self.goalkeeper_target_x = 0.0
        self.goalkeeper_reaction = 0.0
        self.goalkeeper_dive_start_x = 0.0
        self.goalkeeper_dive_progress = 0.0
        self.goalkeeper_dive_sign = 1.0
        self.goalkeeper_dive_amount = 0.0
        self.goalkeeper_is_diving = False
        self.goalkeeper_should_dive = False
        self.goalkeeper_high_reach = 0.0
        self.goalkeeper_low_reach = 0.0
        self.goalkeeper_save_height = None
        self.goalkeeper_save_x = None
        self.goalkeeper_dive_age = 0.0
        self.goalkeeper_holding = False
        self.goalkeeper_catch_age = 0.0
        self.goalkeeper_tip_age = -1.0
        self.goalkeeper_tip_contact = None
        self.goalkeeper_dive_speed = 2.2
        self.goalkeeper_read_error = 0.0
        self.penalty_dive_target = None
        self.goalkeeper_vertical_error = 0.0
        self.goalkeeper_vx = 0.0
        self.shot_distance_factor = 0.5


        self.attempts = 0
        self.goals = 0
        self.saves = 0
        self.misses = 0
        self.result_text = ""
        self.result_color = (1.0, 1.0, 1.0, 1.0)
        self.outcome_registered = False
        self.last_goal_line_point: Optional[tuple[float, float]] = None


        self.ripples: list[NetRipple] = []
        self._crowd_specs: Optional[list[tuple[float, float, float, int]]] = None
        self._crowd_mesh_cache_key: Optional[tuple[float, float, float, float]] = None
        self._crowd_mesh_cache: list[
            tuple[tuple[float, float, float, float], list[float], list[int], int]
        ] = []
        self._stand_mesh_cache_key: Optional[
            tuple[float, float, float, float]
        ] = None
        self._stand_mesh_cache: list[
            tuple[tuple[float, float, float, float], list[float], list[int]]
        ] = []
        self._stand_mesh_builders: Optional[
            dict[
                tuple[str, tuple[float, float, float, float]],
                tuple[list[float], list[int]],
            ]
        ] = None
        self._stand_cache_section = ""
        self._static_layer_key: Optional[tuple[float, float, float, float]] = None
        self._static_fbo: Optional[Fbo] = None
        self._fbo_disabled = False
        self._text_texture_cache: dict[
            tuple[str, int, tuple[float, float, float, float]], object
        ] = {}
        self.crowd_total = 0
        self.crowd_visible = 0


        self._menu = None
        self._match_notice = None
        self._records_popup = None
        self._exit_popup = None
        self._new_game_popup = None
        self.ads = create_ad_breaks(android=False)
        self.reward_ad_status = ""
        self._next_reward_poll = 0.0
        self.help_page = 0
        self._context_help = None
        self._game_help = None
        self.standings_key = ""
        self.standings_group = 0
        self.standings_tab = "auto"
        self.help_origin = "start"
        self.editor_key = "England|4"
        self.editor_club_index = 0
        self.world_country = "England"
        self.world_league_key = "England|4"
        self.competition_key='';self.competition_group=0;self.competition_page=0;self.competition_tab='fixtures';self.competition_list_page=0
        self._names_picker = None
        self._world_available = edition.is_world()
        self._career_mode = edition.product_mode()
        self._promotion_textures = {}
        self._privacy_return = "start"
        self._career_started = False
        self._player_draft = None
        self._country_popup = None
        self._profile_return = "offers"
        self.career = self._make_career(self._career_mode)
        self.i18n = Localizer(edition.is_world(), phone_locale_tag(platform == 'android') if edition.is_world() else '', self.career.save_path.parent)
        self.usage = create_statistics(edition.is_world(),self.career.save_path.parent)
        from online_leaderboard import Leaderboard
        from online_config import ORIGIN
        self.leaderboard = Leaderboard(self.career.save_path.parent,ORIGIN)
        from online_safety import FamilyControls
        self.family=FamilyControls(self.career.save_path.parent)
        self._safety_draft={};self._safety_notice='';self._safety_return='privacy';self._adult_unlocked_until=0
        self._career_documents=None;self._career_import_pending=None
        if not self.family.social:self.leaderboard.enabled=False
        self.usage_notice = ''
        self._language_return = 'start'
        self._language_error = ''
        if self._world_available:
            self.ads.entry_visible(False)
            self.ads = create_ad_breaks(android=False)
        self.view = "splash"
        self.shot_context = "career"
        self.ui_buttons: list[tuple[float, float, float, float, str, object]] = []
        self.table_page = 0
        self.world_page = 0
        self.training_shots_left = 0
        self.training_goals = 0
        self.training_completed = False
        self.training_stamina_before = self.career.stamina
        self.training_gain = 0.0
        self.training_summary = ""
        self.match_minute = 0.0
        self.match_stoppage = 1
        self.match_first_stoppage = 1
        self.match_half = 1
        self.match_halftime = False
        self.scoreboard_flash_until = 0.0
        self._match_shot_goal_counted = False
        self.match_chance_minutes: list[int] = []
        self.match_chance_index = 0
        self.match_penalty_chance_index = -1
        self.match_easy_chance_index = -1
        self.match_opportunity_seed=()
        self.current_chance_difficulty = "standard"
        self.match_player_goals = 0
        self.hattrick_until=0
        self.match_player_misses = 0
        self.match_home_score = 0
        self.match_away_score = 0
        self.match_goal_events: list[tuple[int, str]] = []
        self.match_goal_event_index = 0
        self.match_home: Optional[CareerClub] = None
        self.match_away: Optional[CareerClub] = None
        self.match_is_international = False
        self.match_is_cup = False
        self.match_competition = "league"
        self.match_finished = False
        self.match_summary = ""
        self.match_moment = ""
        self.match_moments = []
        self.match_report_events = []
        self.match_stakes = {}
        self.awaiting_chance = False
        self.shot_time_limit = 0.0
        self.shot_time_left = 0.0
        self.current_aim_speed = 2.20
        self._chance_sound = None
        self._chance_sound_attempted = False
        self._ai_goal_sound = None
        self._ai_goal_sound_attempted = False
        self._goal_crowd_sound = None
        self._goal_crowd_sound_attempted = False
        self._club_badge_textures: dict[str, object] = {}
        self._club_badge_loading: set[str] = set()
        self._choose_shot_origin()


        Window.bind(on_key_down=self._on_key_down)
        self.bind(pos=lambda *_: self.draw(), size=lambda *_: self.draw())
        # Zero significa uma chamada por frame gráfico. A física continua com
        # o seu passo próprio e não fica dependente da taxa do ecrã.
        Clock.schedule_interval(self.update, 0.0)


    # ------------------------------------------------------------------
    # Geometria e projeção 2.5D
    # ------------------------------------------------------------------
    @property
    def goal_width(self):return self.goal_geometry.width

    @property
    def goal_height(self):return self.goal_geometry.height

    @property
    def goal_half_width(self) -> float:
        return self.goal_width / 2.0


    @property
    def goal_net_style(self):
        from goal_nets import stadium_style
        return stadium_style(self)

    @property
    def goal_net_depth(self):return self.goal_net_style.depth

    @property
    def veil_touch_depth(self):return self.goal_net_depth-(GOAL_DEPTH-VEIL_TOUCH_DEPTH)

    @property
    def veil_slope_length(self):
        if self.goal_net_style.structure=='rounded':
            from goal_nets import geometry_for
            return geometry_for(self).slope
        return math.hypot(self.veil_touch_depth-VEIL_TOP_DEPTH,self.goal_height)

    @property
    def veil_path_length(self):
        if self.goal_net_style.structure=='rounded':
            from goal_nets import geometry_for
            return geometry_for(self).path
        return VEIL_TOP_DEPTH+self.veil_slope_length+(GOAL_DEPTH-VEIL_TOUCH_DEPTH)

    def _veil_profile(self, amount: float) -> tuple[float, float]:
        """Perfil do teto curto e da queda do véu, medido pela malha."""
        if self.goal_net_style.structure=='rounded':
            from goal_nets import geometry_for
            return geometry_for(self).profile(amount)
        if self.goal_net_style.structure=="box":
            from goal_nets import box_profile
            return box_profile(amount,self.goal_height,self.goal_net_depth)
        distance = clamp(amount, 0.0, 1.0) * self.veil_path_length
        if distance <= VEIL_TOP_DEPTH:
            return -distance, self.goal_height


        if distance <= VEIL_TOP_DEPTH + self.veil_slope_length:
            slope_amount = (distance - VEIL_TOP_DEPTH) / self.veil_slope_length
            return (
                -VEIL_TOP_DEPTH
                - (self.veil_touch_depth - VEIL_TOP_DEPTH) * slope_amount,
                self.goal_height * (1.0 - slope_amount)
                - VEIL_SAG * math.sin(math.pi * slope_amount),
            )


        # A malha não termina esticada no primeiro contacto com o relvado:
        # sobra uma faixa pousada no chão, como tecido com folga.
        ground_amount = distance - VEIL_TOP_DEPTH - self.veil_slope_length
        return -self.veil_touch_depth - ground_amount, 0.0


    def _veil_height_at_y(self, y: float) -> float:
        """Altura superior da rede num corte lateral da baliza."""
        depth = clamp(-y, 0.0, self.goal_net_depth)
        if self.goal_net_style.structure=="box":return self.goal_height
        if self.goal_net_style.structure=='rounded':
            from goal_nets import geometry_for
            geometry=geometry_for(self)
            if depth<=geometry.top_depth:return self.goal_height
            if depth>=geometry.touch:return 0.
            angle=math.acos(1-(depth-geometry.top_depth)/(geometry.touch-geometry.top_depth))
            return self.goal_height*(1-math.sin(angle))
        if depth <= VEIL_TOP_DEPTH:
            return self.goal_height
        if depth >= self.veil_touch_depth:
            return 0.0
        slope_amount = (depth - VEIL_TOP_DEPTH) / (
            self.veil_touch_depth - VEIL_TOP_DEPTH
        )
        return (
            self.goal_height * (1.0 - slope_amount)
            - VEIL_SAG * math.sin(math.pi * slope_amount)
        )


    def _veil_amount_at_y(self, y: float) -> float:
        """Converte profundidade física na coordenada contínua da malha."""
        depth = clamp(-y, 0.0, self.goal_net_depth)
        if self.goal_net_style.structure=='rounded':
            from goal_nets import geometry_for
            return geometry_for(self).uv_at('left',(0.,y,0.))[0]
        if depth <= VEIL_TOP_DEPTH:
            distance = depth
        elif depth >= self.veil_touch_depth:
            distance = (
                VEIL_TOP_DEPTH
                + self.veil_slope_length
                + depth
                - self.veil_touch_depth
            )
        else:
            slope_amount = (depth - VEIL_TOP_DEPTH) / (
                self.veil_touch_depth - VEIL_TOP_DEPTH
            )
            distance = VEIL_TOP_DEPTH + slope_amount * self.veil_slope_length
        return clamp(distance / self.veil_path_length, 0.0, 1.0)


    def _veil_depth_at_height(self, z: float) -> float:
        """Profundidade onde uma fiada horizontal encontra o véu curvo."""
        if z >= self.goal_height:
            return VEIL_TOP_DEPTH
        if z <= 0.0:
            return self.veil_touch_depth


        low = VEIL_TOP_DEPTH
        high = self.veil_touch_depth
        for _ in range(26):
            middle = (low + high) * 0.5
            if self._veil_height_at_y(-middle) > z:
                low = middle
            else:
                high = middle
        return (low + high) * 0.5


    def camera_values(self) -> tuple[float, float, float]:
        """Centro ótico e distância focal da câmara da bancada."""
        center_x = self.x + self.width * 0.50
        center_y = self.y + self.height * 0.52
        focal = self.height / (
            2.0 * math.tan(math.radians(CAMERA_VERTICAL_FOV) / 2.0)
        )
        return center_x, center_y, focal


    @staticmethod
    def camera_depth(x: float, y: float, z: float) -> float:
        relative = (
            x - CAMERA_POSITION[0],
            y - CAMERA_POSITION[1],
            z - CAMERA_POSITION[2],
        )
        return dot3(relative, CAMERA_FORWARD)


    def project(self, x: float, y: float, z: float) -> tuple[float, float]:
        """Projeção perspetiva vista da bancada central elevada."""
        from goal_projection import project_point
        return project_point(x,y,z,*self.camera_values())


    def unproject_goal(self, sx: float, sy: float) -> tuple[float, float]:
        """Converte um toque no ecrã num ponto do plano frontal da baliza."""
        center_x, center_y, focal = self.camera_values()
        horizontal = (sx - center_x) / focal
        vertical = (sy - center_y) / focal
        ray = (
            CAMERA_FORWARD[0]
            + CAMERA_RIGHT[0] * horizontal
            + CAMERA_UP[0] * vertical,
            CAMERA_FORWARD[1]
            + CAMERA_RIGHT[1] * horizontal
            + CAMERA_UP[1] * vertical,
            CAMERA_FORWARD[2]
            + CAMERA_RIGHT[2] * horizontal
            + CAMERA_UP[2] * vertical,
        )
        if abs(ray[1]) < 1e-8:
            return 0.0, 0.0
        distance = -CAMERA_POSITION[1] / ray[1]
        return (
            CAMERA_POSITION[0] + ray[0] * distance,
            CAMERA_POSITION[2] + ray[2] * distance,
        )


    def pixels_per_meter(self, x: float, y: float, z: float) -> float:
        """Escala aparente num ponto, usada para a bola, alvo e sombras."""
        _, _, focal = self.camera_values()
        return focal / max(0.05, self.camera_depth(x, y, z))


    @staticmethod
    def _is_generated_club(club_name: str) -> bool:
        return club_name.endswith(" FC") and "-" in club_name


    def _request_club_badge(self, club_name: str) -> None:
        """Official badge downloads are disabled in shipped builds.

        The renderer deliberately falls back to generated geometric markers so the
        app ships no third-party club logos or remote media.
        """
        return


    def _download_club_badge(self, club_name: str, cache_path: Path) -> None:
        try:
            search_name = (
                f"{club_name} national football team"
                if club_name in WORLD_COUNTRIES
                else f"{club_name} football club"
            )
            query = urllib.parse.urlencode({
                "action": "query",
                "generator": "search",
                "gsrsearch": search_name,
                "gsrnamespace": 0,
                "gsrlimit": 1,
                "prop": "pageimages",
                "piprop": "thumbnail",
                "pithumbsize": 160,
                "format": "json",
                "formatversion": 2,
            })
            request = urllib.request.Request(
                f"https://en.wikipedia.org/w/api.php?{query}",
                headers={"User-Agent": "StrikerCareerGame/1.0"},
            )
            with urllib.request.urlopen(request, timeout=7.0) as response:
                payload = json.loads(response.read().decode("utf-8"))
            pages = payload.get("query", {}).get("pages", [])
            image_url = (
                pages[0].get("thumbnail", {}).get("source") if pages else None
            )
            if not image_url:
                raise ValueError("badge not found")
            image_request = urllib.request.Request(
                str(image_url),
                headers={"User-Agent": "StrikerCareerGame/1.0"},
            )
            with urllib.request.urlopen(image_request, timeout=8.0) as response:
                image_data = response.read(1_500_001)
            if not 256 <= len(image_data) <= 1_500_000:
                raise ValueError("invalid badge size")
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path = cache_path.with_suffix(".tmp")
            temporary_path.write_bytes(image_data)
            temporary_path.replace(cache_path)
            Clock.schedule_once(
                lambda _dt: self._load_club_badge(club_name, cache_path), 0
            )
        except Exception:
            Clock.schedule_once(
                lambda _dt: self._club_badge_loading.discard(club_name), 0
            )


    def _load_club_badge(self, club_name: str, cache_path: Path) -> None:
        try:
            source_texture = CoreImage(str(cache_path)).texture
            self._club_badge_textures[club_name] = self._clean_badge_texture(
                source_texture
            )
        except Exception:
            pass
        self._club_badge_loading.discard(club_name)


    @staticmethod
    def _clean_badge_texture(source_texture):
        """Remove o fundo ligado às margens e recorta o emblema.


        Algumas miniaturas chegam como RGB sobre um quadrado branco, apesar de
        o símbolo original ser recortado. O algoritmo só torna transparentes
        píxeis semelhantes ao fundo que estejam ligados à borda da imagem; por
        isso, o branco que faça parte do interior do emblema é preservado.
        """
        width = int(getattr(source_texture, "width", 0))
        height = int(getattr(source_texture, "height", 0))
        raw = bytes(getattr(source_texture, "pixels", b""))
        if width < 2 or height < 2 or len(raw) != width * height * 4:
            return source_texture


        pixels = bytearray(raw)
        border_indices = []
        for x in range(width):
            border_indices.extend((x, (height - 1) * width + x))
        for y in range(1, height - 1):
            border_indices.extend((y * width, y * width + width - 1))


        # A cor dominante da moldura é o fundo mais provável.
        buckets: dict[tuple[int, int, int], list[int]] = {}
        for index in border_indices:
            offset = index * 4
            if pixels[offset + 3] < 20:
                continue
            key = (
                pixels[offset] // 16,
                pixels[offset + 1] // 16,
                pixels[offset + 2] // 16,
            )
            buckets.setdefault(key, []).append(index)


        if buckets:
            dominant = max(buckets.values(), key=len)
            coverage = len(dominant) / max(1, len(border_indices))
            if coverage >= 0.42:
                red = sum(pixels[index * 4] for index in dominant) / len(dominant)
                green = sum(pixels[index * 4 + 1] for index in dominant) / len(dominant)
                blue = sum(pixels[index * 4 + 2] for index in dominant) / len(dominant)
                visited = bytearray(width * height)
                pending = list(dict.fromkeys(border_indices))
                while pending:
                    index = pending.pop()
                    if visited[index]:
                        continue
                    visited[index] = 1
                    offset = index * 4
                    distance = (
                        abs(pixels[offset] - red)
                        + abs(pixels[offset + 1] - green)
                        + abs(pixels[offset + 2] - blue)
                    )
                    if pixels[offset + 3] < 20 or distance <= 58:
                        pixels[offset + 3] = 0
                        x = index % width
                        y = index // width
                        if x:
                            pending.append(index - 1)
                        if x + 1 < width:
                            pending.append(index + 1)
                        if y:
                            pending.append(index - width)
                        if y + 1 < height:
                            pending.append(index + width)


        visible = [
            index for index in range(width * height) if pixels[index * 4 + 3] >= 20
        ]
        if not visible:
            return source_texture
        min_x = max(0, min(index % width for index in visible) - 2)
        max_x = min(width - 1, max(index % width for index in visible) + 2)
        min_y = max(0, min(index // width for index in visible) - 2)
        max_y = min(height - 1, max(index // width for index in visible) + 2)
        crop_width = max_x - min_x + 1
        crop_height = max_y - min_y + 1
        if crop_width == width and crop_height == height and not buckets:
            return source_texture


        cropped = bytearray(crop_width * crop_height * 4)
        for row in range(crop_height):
            source_start = ((min_y + row) * width + min_x) * 4
            source_end = source_start + crop_width * 4
            target_start = row * crop_width * 4
            cropped[target_start:target_start + crop_width * 4] = pixels[
                source_start:source_end
            ]
        cleaned = Texture.create(size=(crop_width, crop_height), colorfmt="rgba")
        cleaned.blit_buffer(bytes(cropped), colorfmt="rgba", bufferfmt="ubyte")
        return cleaned


    def _draw_club_badge(
        self, club_name: str, center_x: float, center_y: float, size: float, display_name: Optional[str] = None, club: Optional[CareerClub] = None
    ) -> None:
        texture = self._club_badge_textures.get(club_name)
        if texture is not None:
            texture_width = max(1.0, float(getattr(texture, "width", size)))
            texture_height = max(1.0, float(getattr(texture, "height", size)))
            scale = min(size / texture_width, size / texture_height)
            width = texture_width * scale
            height = texture_height * scale
            Color(1.0, 1.0, 1.0, 1.0)
            Rectangle(
                texture=texture,
                pos=(center_x - width / 2, center_y - height / 2),
                size=(width, height),
            )
            return
        shirt, _shorts, _socks, trim = self.career.kit_for_club(club) if club is not None else club_kit(club_name)
        shield_width = size * 0.72
        shield_height = size * 0.82
        Color(*shirt)
        Rectangle(
            pos=(center_x - shield_width / 2, center_y - shield_height * 0.32),
            size=(shield_width, shield_height * 0.64),
        )
        Triangle(points=[
            center_x - shield_width / 2,
            center_y - shield_height * 0.32,
            center_x + shield_width / 2,
            center_y - shield_height * 0.32,
            center_x,
            center_y - shield_height * 0.58,
        ])
        Color(*trim)
        Line(
            rectangle=(
                center_x - shield_width / 2,
                center_y - shield_height * 0.32,
                shield_width,
                shield_height * 0.64,
            ),
            width=1.2,
        )
        initials = "".join(word[0] for word in (display_name or self.career.display_text(club_name)).split()[:3]).upper()
        self._draw_text(
            initials,
            center_x,
            center_y,
            max(7, int(size * 0.22)),
            trim,
            "center",
            max_width=shield_width - 4,
        localize=False)


    def _match_outfield_kits(self):
        if self.shot_context == "training":
            from training_opportunities import BIB_KITS
            from match_preparation import national_camp
            if national_camp(self.career):
                return self.career.preparation_kit(), BIB_KITS[1]
            return BIB_KITS
        # Training must not inherit the opponent/national team from the last match.
        training = self.shot_context == 'training'
        international = self.match_is_international and not training
        player_name = self.career.nationality if international else self.career.club_name
        player_club = self.career.club if player_name and not international else None
        opponent_club = None
        opponent_name = "Opponent"
        if not training and self.match_home and self.match_away:
            opponent_club = self.match_away if self.match_home.name == player_name else self.match_home
            opponent_name = opponent_club.name
        player_kit = self.career.kit_for_club(player_club) if player_club else club_kit(player_name)
        opponent_kit = self.career.kit_for_club(opponent_club) if opponent_club and not international else club_kit(opponent_name)
        colour_distance = sum(
            abs(player_kit[0][index] - opponent_kit[0][index])
            for index in range(3)
        )
        if colour_distance < 0.42:
            original_pattern=getattr(opponent_kit,'pattern',None)
            opponent_kit = (
                opponent_kit[3],
                opponent_kit[1],
                opponent_kit[2],
                opponent_kit[0],
            )
            if original_pattern:
                from club_kits import HomeKit
                opponent_kit=HomeKit(opponent_kit,original_pattern)
        return player_kit, opponent_kit


    @property
    def goalkeeper_scale(self):
        # Pose and save volumes share the same Windows-only scale.
        return GOALKEEPER_SCALE * (0.86 if self.desktop_windows else 1.0)

    def _shot_flight_time(self, distance, hard):
        speed = (17.0 if hard else 18.0) + self.power * 8.0
        low, high = (0.28, 0.82) if hard else (0.20, 1.15)
        duration = clamp(distance / speed, low, high)
        if self.shot_context=='match':
            from career_life import age
            duration*=1+max(0,age(self.career)-38)*.07
        return duration / 1.22 if self.desktop_windows else duration

    def _show_stadium_crowd(self):
        return self.shot_context != 'training'

    def _goalkeeper_kit(self):
        player_kit, opponent_kit = self._match_outfield_kits()
        candidates = (
            ((0.42, 0.88, 0.16, 1.0), (0.10, 0.22, 0.08, 1.0)),
            ((0.62, 0.22, 0.86, 1.0), (0.18, 0.06, 0.28, 1.0)),
            ((0.10, 0.78, 0.86, 1.0), (0.04, 0.20, 0.25, 1.0)),
            ((0.96, 0.46, 0.10, 1.0), (0.30, 0.10, 0.03, 1.0)),
        )
        outfield_colours = (player_kit[0], opponent_kit[0])
        return max(
            candidates,
            key=lambda candidate: min(
                sum(abs(candidate[0][index] - colour[index]) for index in range(3))
                for colour in outfield_colours
            ),
        )


    # ------------------------------------------------------------------
    # Ciclo de jogo
    # ------------------------------------------------------------------
    def start_career_match(self) -> None:
        from contract_negotiation import expired
        if expired(self.career):
            self.career.message='Contract expired. Hear offers or renew before playing.'
            self.view='agent';self.draw();return
        from title_events import view as title_view
        if title_view(self.career):
            self.view=title_view(self.career);self.draw();return
        if self.career.post_match_stage=='newspaper':
            self.view='newspaper';self.draw();return
        if self.career.life['retired']:self.view='profile';self.draw();return
        from injuries import active as injured
        self.ads.start()
        """Cria um jogo completo com relógio e oportunidades interativas."""
        if self.career.free_agent:
            self.view="agent";self.draw();return
        if self.career.coach_meeting_required:
            self.career.message=COACH_REQUIRED;self.view='coach';self.draw();return
        if not self.career.trained_this_week and not injured(self.career):
            self.career.message = 'Complete training to unlock Play.'
            self.view = 'hub'
            self.draw()
            return
        scheduled=self.career.next_match()
        if self.career.free_agent:self.view='agent';self.draw();return
        if self.career.coach_meeting_required:
            self.career.message=COACH_REQUIRED;self.view='coach';self.draw();return
        if not self.career.trained_this_week and not injured(self.career):
            self.career.message='Complete training to unlock Play.';self.view='hub';self.draw();return
        if scheduled is None:
            self.career.message='No scheduled match is available.';self.view='hub';return
        if injured(self.career):
            token,home,away=scheduled
            self.career.finish_match(home,away,0,0,is_international=token=='international',competition=token)
            self.view='newspaper';self.draw();return
        self.match_competition,self.match_home,self.match_away=scheduled
        self.match_is_international=self.match_competition=='international' or (self.match_competition.startswith('world|') and self.match_home.uid.startswith('nation:'))
        self.match_is_cup=self.match_competition=='cup' or self.match_competition.startswith('world|domestic:')

        self.match_minute = 0.0
        self.match_stoppage = self.career.rng.randint(1, 8)
        self.match_first_stoppage = self.career.rng.randint(1, 4)
        self.match_half = 1
        self.match_halftime = False
        self.scoreboard_flash_until = 0.0
        player_home = self._player_match_is_home()
        opponent = self.match_away if player_home else self.match_home
        chance_profile = self.career.opponent_chance_profile(opponent)
        chance_total = self.career.chance_count(opponent)
        final_minute = 90 + self.match_first_stoppage + self.match_stoppage
        self.match_stakes=match_stakes(self.career,self.match_competition,self.match_home,self.match_away)
        self.match_entry_minute,self.match_exit_minute=self.career.playing_window(self.match_is_international,bool(self.match_stakes['kind']))
        first=self.match_entry_minute+(self.match_first_stoppage if self.match_entry_minute>=45 else 0)
        last=self.match_exit_minute+(self.match_first_stoppage if self.match_exit_minute>45 else 0)+(self.match_stoppage if self.match_exit_minute==90 else 0)
        available=range(max(3,first+1),last)
        from goal_timing import spaced_minutes,goal_events as spaced_goal_events
        self.match_chance_minutes = spaced_minutes(self.career.rng,available,min(chance_total,len(available)))
        self.match_chance_index = 0
        self.match_easy_chance_index = self.career.rng.randrange(len(self.match_chance_minutes)) if self.match_chance_minutes and self.career.rng.random() < chance_profile.clear_chance_probability else -1
        penalty_slots=[i for i in range(chance_total) if i!=self.match_easy_chance_index] or list(range(chance_total))
        self.match_penalty_chance_index=self.career.rng.choice(penalty_slots) if penalty_slots and self.career.rng.random()<PENALTY_PROBABILITY else -1
        self._attendance_snapshot=None
        self.match_opportunity_seed=(self.career.world_seed,self.career.season,self.career.week,self.match_competition,self.match_home.uid,self.match_away.uid)
        self.match_opportunities=plan_opportunities(chance_total,self.match_easy_chance_index,self.match_penalty_chance_index,self.match_opportunity_seed,wide=self.career.world_unlocked)
        self.current_chance_difficulty = "standard"
        self.match_player_goals = 0
        self.hattrick_until=0
        self.match_player_misses = 0
        self.match_home_score = 0
        self.match_away_score = 0
        self.match_goal_event_index = 0
        player_home = self._player_match_is_home()
        if self.match_is_cup or self.match_is_international or self.match_competition.startswith('world|'):
            home_mean, away_mean = self.career.world_fixture_goal_means(self.match_competition,self.match_home,self.match_away)
        else:
            home_mean, away_mean = self.career.fixture_goal_means(self.match_home, self.match_away)
        # Reserve the expected personal contribution from the team budget,
        # rather than adding it on top of a full team's simulated goals.
        reserve_options = {'clear_conversion': .20} if 'angled_through_ball' in self.match_opportunities else {}
        personal_mean = expected_highlight_goals(chance_total, chance_profile.clear_chance_probability,
                                                 PENALTY_PROBABILITY, **reserve_options)
        if player_home:
            home_mean = teammate_goal_mean(home_mean,personal_mean,world=self.career.world_unlocked)
        else:
            away_mean = teammate_goal_mean(away_mean,personal_mean,world=self.career.world_unlocked)
        home_ai = poisson_goal(self.career.rng, home_mean)
        away_ai = poisson_goal(self.career.rng, away_mean)
        self.match_stakes = match_stakes(self.career, self.match_competition, self.match_home, self.match_away)
        if self.match_exit_minute==90:
            self.match_chance_minutes = late_opportunity(
                self.match_chance_minutes, self.match_first_stoppage, final_minute,
                (self.career.world_seed, self.career.season, self.career.week,
                 self.match_competition, self.match_home.uid, self.match_away.uid),
                bool(self.match_stakes['kind']))
        self.match_goal_events=spaced_goal_events(self.career.rng,home_ai,away_ai,final_minute,self.match_chance_minutes)
        self.match_finished = False
        self.match_summary = ""
        self.match_moment = ""
        self.match_moments = []
        self.match_report_events = []
        self._celebrating_side=None;self._crowd_celebrate_until=0.
        self.awaiting_chance = False
        self.view = "match"
        self.state = self.STATE_AIMING


    @property
    def match_clock_text(self) -> str:
        # Timeline includes both periods of added time; the second-half clock
        # resumes at 45:00 without counting first-half added time twice.
        minute = self.match_minute - (self.match_first_stoppage if self.match_half == 2 else 0)
        seconds = max(0, int(minute * 60 + 1e-6))
        whole, second = divmod(seconds, 60)
        boundary = 45 if self.match_half == 1 else 90
        return (f"{boundary}+{whole - boundary:02d}:{second:02d}"
                if whole >= boundary else f"{whole:02d}:{second:02d}")

    def _flash_scoreboard(self) -> None:
        self.scoreboard_flash_until = self.elapsed + 1.0

    def _player_match_is_home(self):
        if self.match_home is None:return False
        if self.match_competition.startswith('world|'):
            actor='nation:'+self.career.nationality if self.match_is_international else self.career.club.uid
            return self.match_home.uid==actor
        return self.match_home.name==('Portugal' if self.match_is_international else self.career.club_name)

    def _record_player_match_goal(self) -> None:
        if self._match_shot_goal_counted:
            return
        self._match_shot_goal_counted = True
        self.match_player_goals += 1
        if self._player_match_is_home():
            self.match_home_score += 1
        else:
            self.match_away_score += 1
        self._record_report_goal("home" if self._player_match_is_home() else "away", self.match_minute)
        self._record_match_moment(True)
        self._flash_scoreboard()
        if self.match_player_goals==3:
            from coach_feedback import HAT_TRICK_LIVE
            from coach import style_for
            self.hattrick_feedback=HAT_TRICK_LIVE[style_for('nation:'+self.career.nationality if self.match_is_international else self.career.club.uid)];self.hattrick_until=self.elapsed+8.
        from celebrations import start
        start(self)

    def _record_report_goal(self, side, timeline_minute):
        self._celebrating_side=side
        self._crowd_celebration_started=self.elapsed
        self._crowd_celebrate_until=self.elapsed+2.35
        half = 1 if timeline_minute <= 45 + self.match_first_stoppage else 2
        minute = int(timeline_minute - (self.match_first_stoppage if half == 2 else 0))
        self.match_report_events.append({'minute': minute, 'half': half, 'side': side})

    def _record_match_moment(self, scored):
        if self.match_moment and not self.match_moments:
            minute = int(self.match_minute - (self.match_first_stoppage if self.match_half == 2 else 0))
            self.match_moments.append({"kind": self.match_moment, "minute": minute, "outcome": "goal" if scored else "missed"})

    def _resume_second_half(self) -> None:
        if not self.match_halftime or self.match_finished:
            return
        self.match_halftime = False
        self.match_half = 2
        self.draw()

    def _update_career_match(self, dt: float) -> None:
        if self.match_finished or self.awaiting_chance or self.match_halftime:
            return
        final_minute = 90 + self.match_first_stoppage + self.match_stoppage
        boundary = 45 + self.match_first_stoppage if self.match_half == 1 else final_minute
        target = min(boundary, self.match_minute + max(0.0, dt) * 3.0)
        if self.match_chance_index < len(self.match_chance_minutes):
            target = min(target, float(self.match_chance_minutes[self.match_chance_index]))
        self.match_minute = target
        while self.match_goal_event_index < len(self.match_goal_events):
            event_minute, side = self.match_goal_events[self.match_goal_event_index]
            if event_minute > self.match_minute:
                break
            if side == "home":
                self.match_home_score += 1
            else:
                self.match_away_score += 1
            self._flash_scoreboard()
            self._play_ai_goal_sound()
            self._record_report_goal(side, event_minute)
            self.match_goal_event_index += 1
        if self.match_chance_index < len(self.match_chance_minutes):
            if self.match_minute >= self.match_chance_minutes[self.match_chance_index]:
                self.awaiting_chance = True
                minute = int(self.match_minute - (self.match_first_stoppage if self.match_half == 2 else 0))
                self.match_moment = chance_moment(self.match_stakes, minute,
                    self.match_home_score, self.match_away_score, self._player_match_is_home(), bool(self.match_moments))
                self._play_chance_sound()
                return
        if self.match_minute >= boundary:
            if self.match_half == 1:
                self.match_halftime = True
            else:
                self._finish_career_match()


    def _finish_career_match(self) -> None:
        if self.match_finished or self.match_home is None or self.match_away is None:
            return
        score = self.career.finish_match(
            self.match_home,
            self.match_away,
            self.match_player_goals,
            self.match_player_misses,
            self.match_is_international,
            (self.match_home_score, self.match_away_score),
            self.match_competition,
            moments=self.match_moments,
            coach_context=self.match_stakes.get("kind", ""),
            report_events=self.match_report_events,
        )
        self.match_finished = True
        # Public records are sent only after this completed season is approved by the player.
        self.usage.record('matches_completed')
        if self.match_player_goals:self.usage.record('goals_scored',self.match_player_goals)
        self.ads.match_completed((self.career.season, self.career.week, self.career.last_result, self.match_competition))
        self.awaiting_chance = False
        import re
        labels = {self.match_home.name: self.career.display_club(self.match_home), self.match_away.name: self.career.display_club(self.match_away)}
        result = re.sub('|'.join(re.escape(k) for k in sorted(labels, key=len, reverse=True)), lambda m: labels[m.group()], self.career.last_result)
        self.match_summary = f"FINAL  {result}"


    def _begin_pending_chance(self) -> None:
        if not self.awaiting_chance or self.match_finished or self.match_halftime:
            return
        self.awaiting_chance = False
        self.current_chance_difficulty = "penalty" if self.match_chance_index == self.match_penalty_chance_index else "easy" if self.match_chance_index == self.match_easy_chance_index else "hard"
        self.match_chance_index += 1
        self.shot_context = "match"
        self.view = "shot"
        self.shot_time_limit, self.current_aim_speed = self.career.difficulty_profile(
            self.match_is_international
        )
        if self.match_is_cup:
            self.shot_time_limit = max(3.0, self.shot_time_limit - 0.20)
            self.current_aim_speed += 0.10
        if self.current_chance_difficulty == "hard":
            self.shot_time_limit = max(2.7, self.shot_time_limit * 0.78)
            self.current_aim_speed *= 1.18
        self.shot_time_left = self.shot_time_limit
        self._prepare_next_shot()
        index=self.match_chance_index-1
        if index<len(self.match_opportunities):
            self._start_opportunity(self.match_opportunities[index],(self.match_opportunity_seed,index))

    def _start_opportunity(self,kind,seed):
        from heading_animation import reset as reset_heading
        reset_heading(self)
        delivery=make_delivery(kind,seed)
        # Keep both the receiver and the distant delivery source in view.
        def visibility(candidate):
            penalty=0.
            for point,weight in ((candidate.contact,3),(candidate.points[0],1)):
                px,py=self.project(*point)
                penalty+=weight*(max(0,self.x+self.width*.06-px,px-self.right+self.width*.06)+max(0,self.y+self.height*.06-py,py-self.top+self.height*.06))
            return penalty
        delivery=min((delivery,delivery.mirrored()),key=visibility)
        self.current_opportunity=delivery;self._pressure=None
        self.current_chance_difficulty='penalty' if kind=='penalty' else 'easy' if kind=='through_ball' else 'hard'
        self.shot_type=delivery.shot_type
        self.penalty_dive_target=None
        if kind=='penalty':self.goalkeeper_x=0.;self.goalkeeper_vx=0.;self.goalkeeper_target_x=0.
        self.shot_origin_x,self.shot_origin_y,z=delivery.contact
        self.one_on_one=kind in ('through_ball','angled_through_ball','penalty')
        self.ball.reset(self.shot_origin_x,self.shot_origin_y,z)
        self._generate_field_players()
        if kind=='penalty' and self.shot_context in ('match','training'):
            self.field_players=[FieldPlayer(x,17.,team,float(i)) for team,positions in (('attacker',(-12,-8,8,12)),('defender',(-10,-7.3,7.3,10))) for i,x in enumerate(positions)]
        elif self.shot_context in ('match','training') and kind in ('corner','long_cross','cross'):
            count=3 if kind=='corner' else 1
            self.field_players.extend(FieldPlayer(-5+i*3,7+i*.7,'attacker',float(i)) for i in range(count))
        self.shot_time_limit=max(2.7,self.shot_time_limit*OPPORTUNITY_TIMING[kind])
        bonus,steadiness=self.career.finishing_controls(self.shot_type)
        balance=self._finishing_balance()
        self.current_aim_speed*=steadiness*balance.aim_speed
        from career_life import decline
        self.shot_time_limit=max(1.3,self.shot_time_limit*.40/decline(self.career))*balance.decision_time+bonus
        self.shot_time_left=self.shot_time_limit
        self.buildup_progress=0.;self.frozen_scene_time=None
        self.buildup_actors=[];self.buildup_blocker=None;self.onside_defender=None
        if kind=='through_ball':
            x,y=delivery.chasing_defender(1.)
            self.onside_defender=FieldPlayer(x,y,'defender',0.)
            self.field_players.append(self.onside_defender)
        if kind=='angled_through_ball':
            for slot in range(4):
                x,y=delivery.high_line_defender(slot,1.)
                actor=FieldPlayer(x,y,'defender',float(slot))
                actor.high_line_slot=slot
                self.field_players.append(actor)
        if kind not in ('free_kick','penalty'):
            x,y,_=delivery.points[0]
            self.buildup_actors=[FieldPlayer(x,y,'attacker',0.)]
            if kind=='rebound':
                x,y,_=delivery.points[1]
                self.buildup_blocker=FieldPlayer(x,y,'defender',1.)
                self.field_players[-1]=self.buildup_blocker
        if self.shot_context=='training':
            from training_opportunities import add_training_teams
            add_training_teams(self)
        if delivery.duration:
            self.state=self.STATE_BUILDUP;self.state_age=0.
            self.ball.x,self.ball.y,self.ball.z=delivery.position(0)
            self.goalkeeper_x=self._aligned_goalkeeper_x()
        else:
            self.state=self.STATE_AIMING;self.state_age=0.
            self.frozen_scene_time=self.elapsed
        from defensive_pressure import assign
        assign(self)

    def _update_buildup(self,dt):
        delivery=self.current_opportunity
        self.buildup_progress=min(1.,self.buildup_progress+dt/delivery.duration)
        from shot_trajectory import delivery_ball_progress
        self.ball.x,self.ball.y,self.ball.z=delivery.position(delivery_ball_progress(self.buildup_progress))
        self._update_goalkeeper_idle(dt)
        if self.buildup_progress>=1.:
            self.ball.reset(*delivery.contact)
            self.state=self.STATE_AIMING;self.state_age=0.
            self.shot_time_left=self.shot_time_limit
            self.goalkeeper_x=self._aligned_goalkeeper_x();self.goalkeeper_vx=0.
            self.frozen_scene_time=self.elapsed


    def _play_chance_sound(self) -> None:
        """Toca Do-Re-Mi-Fa-Sol; falhas de áudio nunca bloqueiam o jogo."""
        try:
            if not self._chance_sound_attempted:
                self._chance_sound_attempted = True
                sound_path = Path(__file__).resolve().parent / "striker_chance.wav"
                if not sound_path.exists():
                    sample_rate = 22050
                    samples: list[int] = []
                    for frequency in (261.63, 293.66, 329.63, 349.23, 392.00):
                        tone_length = int(sample_rate * 0.105)
                        for index in range(tone_length):
                            envelope = min(1.0, index / 100.0) * min(
                                1.0, (tone_length - index) / 130.0
                            )
                            samples.append(
                                int(
                                    10500
                                    * envelope
                                    * math.sin(2.0 * math.pi * frequency * index / sample_rate)
                                )
                            )
                        samples.extend([0] * int(sample_rate * 0.025))
                    with wave.open(str(sound_path), "wb") as sound_file:
                        sound_file.setnchannels(1)
                        sound_file.setsampwidth(2)
                        sound_file.setframerate(sample_rate)
                        sound_file.writeframes(
                            struct.pack("<" + "h" * len(samples), *samples)
                        )
                self._chance_sound = SoundLoader.load(str(sound_path))
            if self._chance_sound is not None:
                self._chance_sound.stop()
                self._chance_sound.play()
        except Exception:
            self._chance_sound = None


    def _play_ai_goal_sound(self) -> None:
        """Beep curto para cada golo que não é marcado pelo jogador."""
        try:
            if not self._ai_goal_sound_attempted:
                self._ai_goal_sound_attempted = True
                sound_path = Path(__file__).resolve().parent / "striker_ai_goal.wav"
                if not sound_path.exists():
                    sample_rate = 22050
                    samples: list[int] = []
                    for frequency, duration in ((740.0, 0.12), (980.0, 0.16)):
                        count = int(sample_rate * duration)
                        for index in range(count):
                            envelope = min(1.0, index / 80.0) * min(
                                1.0, (count - index) / 120.0
                            )
                            samples.append(int(12500 * envelope * math.sin(
                                2.0 * math.pi * frequency * index / sample_rate
                            )))
                        samples.extend([0] * int(sample_rate * 0.035))
                    with wave.open(str(sound_path), "wb") as sound_file:
                        sound_file.setnchannels(1)
                        sound_file.setsampwidth(2)
                        sound_file.setframerate(sample_rate)
                        sound_file.writeframes(struct.pack("<" + "h" * len(samples), *samples))
                self._ai_goal_sound = SoundLoader.load(str(sound_path))
            if self._ai_goal_sound is not None:
                self._ai_goal_sound.stop()
                self._ai_goal_sound.play()
        except Exception:
            self._ai_goal_sound = None


    def _play_goal_crowd_sound(self) -> None:
        """Only play an already prepared sound; no synthesis/IO on goal crossing."""
        if self.shot_context=='training':return
        try:
            if self._goal_crowd_sound is not None:
                self._goal_crowd_sound.stop()
                self._goal_crowd_sound.volume=.9 if self._player_match_is_home() else .3
                self._goal_crowd_sound.play()
        except Exception:
            self._goal_crowd_sound=None


    def start_training(self) -> None:
        from contract_negotiation import expired
        if expired(self.career):
            self.career.message='Contract expired. Hear offers or renew before playing.'
            self.view='agent';self.draw();return
        from title_events import view as title_view
        if title_view(self.career):
            self.view=title_view(self.career);self.draw();return
        if self.career.post_match_stage=='newspaper':
            self.view='newspaper';self.draw();return
        if self.career.free_agent:
            self.view="agent";self.draw();return
        if self.view == "shot" and self.shot_context == "training":
            return
        if self.career.coach_meeting_required:
            self.career.message=COACH_REQUIRED;self.view="coach";self.draw();return
        if not self.career.begin_training():
            self.view = "training"
            self.draw()
            return
        self.training_completed = False
        self.training_stamina_before = self.career.stamina
        self.training_gain = 0.0
        self.training_summary = ""
        self.training_shots_left = 3 - self.career.training_shots_taken
        self.training_goals = self.career.training_session_goals
        if self.training_shots_left == 0:
            self.training_gain = self.career.complete_training(self.training_goals)
            self.training_completed = self.career.trained_this_week
            self.view = 'training'
            self.draw()
            return
        self.shot_context = "training"
        self.view = "shot"
        self.reset_statistics()


    def _advance_after_shot(self) -> None:
        scored = self.result_text == "GOAL!"
        if self.shot_context == "training":
            focus=self.career.training_focus
            on_focus=(self.aim_z<=.9 if focus=='low' else abs(self.aim_x)>=self.goal_half_width/3 if focus=='placed' else self.shot_type=='header' if focus=='heading' else self.shot_type=='penalty')
            if not self.career.record_training_shot(scored,on_focus):
                self.training_completed = False
                self.view = 'training'
                self.shot_context = 'career'
                return
            self.training_goals = self.career.training_session_goals
            self.training_shots_left = 3 - self.career.training_shots_taken
            if self.training_shots_left <= 0:
                self.training_gain = self.career.complete_training(self.training_goals)
                self.training_completed = self.career.trained_this_week
                if self.training_completed:self.usage.record('trainings_completed')
                self.training_summary = (
                    f"{self.training_goals}/3 goals  |  "
                    f"energy {self.training_gain:+.2f}"
                )
                self.view = "training"
                self.shot_context = "career"
                self._prepare_next_shot()
            else:
                self._prepare_next_shot()
            return


        if self.shot_context == "match":
            if scored:
                self._record_player_match_goal()
            else:
                self.match_player_misses += 1
                self._record_match_moment(False)
            self.view = "match"
            self.shot_context = "career"
            self._prepare_next_shot()
            return


        self._prepare_next_shot()


    def update(self, dt: float) -> None:
        if getattr(self,'_update_gate',None) is not None and self._update_gate.locked:return
        # Não deita fora tempo quando o desenho demora mais num telemóvel.
        # O limite evita saltos gigantes ao regressar de segundo plano; a
        # física continua dividida em passos de 1/60 s para não atravessar
        # jogadores, postes ou redes entre duas atualizações.
        if self._exit_popup is not None or self._context_help is not None:
            return
        from game_timing import simulation_dt
        frame_dt = simulation_dt(dt,self.view)
        self.elapsed += frame_dt
        self.state_age += frame_dt
        from net_presentation import advance as advance_net
        if self.view!='shot' or self.state in (self.STATE_AIMING,self.STATE_BUILDUP):
            advance_net(self,frame_dt)
        if self._career_started and self.elapsed >= self._next_reward_poll:
            self._next_reward_poll = self.elapsed + 1.0
            self._poll_ad_reward()


        if self.view == "match":
            self._update_career_match(frame_dt)
            self.draw()
            return
        if self.view != "shot":
            self.draw()
            return


        if self.state==self.STATE_BUILDUP:
            self._update_buildup(frame_dt)
            from defensive_pressure import advance as advance_pressure
            advance_pressure(self,frame_dt);self.draw();return

        from heading_animation import advance as advance_heading
        if advance_heading(self,frame_dt):
            from defensive_pressure import advance as advance_pressure
            advance_pressure(self,frame_dt)
            self.draw();return
        if self.state == self.STATE_AIMING:
            self.player_kick_progress = 0.0
            if self.shot_context == "match":
                self.shot_time_left = max(0.0, self.shot_time_left - frame_dt)
                if self.shot_time_left <= 0.0:
                    self._expire_shot()
        else:
            self.player_kick_progress = clamp(
                self.player_kick_progress + frame_dt * 3.4, 0.0, 1.0
            )


        if self.state == self.STATE_AIMING:
            from defensive_pressure import advance as advance_pressure
            advance_pressure(self,frame_dt)
            self._update_aim(frame_dt)
            if self.current_opportunity is None:self._update_goalkeeper_idle(frame_dt)
        else:
            remaining = frame_dt
            while remaining > 1e-8:
                physics_dt = min(PHYSICS_STEP, remaining)
                self._update_goalkeeper_shot(physics_dt)
                from defensive_pressure import advance as advance_pressure
                advance_pressure(self,physics_dt)
                if self.ball.active:
                    self._update_ball(physics_dt)
                advance_net(self,physics_dt)
                remaining -= physics_dt


        for ripple in self.ripples:
            ripple.age += frame_dt
        self.ripples = [
            ripple for ripple in self.ripples
            if ripple.age < NET_RIPPLE_DURATION
        ]


        from celebrations import advance as advance_celebration
        advance_celebration(self,frame_dt)
        if self.state == self.STATE_RESULT and self.state_age > 2.55 and self.shot_context!="training":
            from celebrations import active
            if not active(self):self._advance_after_shot()


        # O callback já ocorre uma vez por frame. Desenhar sempre evita o
        # padrão 60/30/60 fps causado por arredondamentos do relógio.
        self.draw()


    def _poll_ad_reward(self):
        if self.view == "training":
            self.reward_ad_status = self.ads.reward_status
        pending = self.ads.pending_reward
        if not pending:
            return
        token, context = pending
        outcome = self.career.claim_morale_ad_reward(token, context)
        if outcome != 'save_failed':
            self.ads.acknowledge_reward(token)
        if outcome == 'applied':
            self.career.message = 'Ad reward received: morale +1.'
        elif outcome == 'save_failed':
            self.career.message = 'Unable to save the morale boost. It will be retried.'

    def _randomize_aim_pattern(self) -> None:
        rng = self.career.rng
        self.aim_phase = rng.uniform(0.0, math.tau)
        self.aim_direction = rng.choice((-1.0, 1.0))
        self.aim_horizontal_mix = rng.uniform(1.35, 2.25)
        self.aim_vertical_ratio = rng.uniform(0.43, 1.17)
        self.aim_vertical_mix = rng.uniform(1.28, 2.05)
        self.aim_horizontal_offset = rng.uniform(0.0, math.tau)
        self.aim_vertical_offset = rng.uniform(0.0, math.tau)
        self.aim_center_x = rng.uniform(-0.34, 0.34)
        self.aim_center_z = rng.uniform(0.94, 1.38)
        self.aim_amplitude_x = self.goal_half_width + 0.40
        self.aim_amplitude_z = rng.uniform(0.80, 1.05)
        self.aim_speed_pulse = rng.uniform(0.0, math.tau)
        from unpredictable_aim import Aim
        self._stochastic_aim=Aim(rng.getrandbits(64),rng.uniform(-2.2,2.2),rng.uniform(.45,1.9))
        self.aim_x,self.aim_z=self._stochastic_aim.x,self._stochastic_aim.z


    def _apply_aim_pattern(self) -> None:
        phase = self.aim_phase
        # A complete sweep reaches both posts on every cycle, rather than
        # several mixed waves cancelling each other near the keeper.
        horizontal = math.sin(phase + self.aim_horizontal_offset)
        vertical = (
            0.58 * math.sin(
                phase * self.aim_vertical_ratio + self.aim_vertical_offset
            )
            + 0.28 * math.sin(
                phase * self.aim_vertical_mix - self.aim_horizontal_offset
            )
            + 0.14 * math.cos(phase * 0.51 + self.aim_horizontal_offset)
        )
        # Sweep slightly beyond each post; keep vertical targets below the bar.
        margin = self.ball.radius + 0.09
        self.aim_x = clamp(self.aim_center_x + horizontal * self.aim_amplitude_x,
                           -self.goal_half_width - 0.45, self.goal_half_width + 0.45)
        self.aim_z = clamp(self.aim_center_z + vertical * self.aim_amplitude_z,
                           margin, self.goal_height - margin)


    def _update_aim(self, dt: float) -> None:
        self.power_phase += dt * 2.15
        self.power = 0.58 + 0.42 * (0.5 + 0.5 * math.sin(self.power_phase))


        if self.auto_aim:
            aim_speed = (
                self.current_aim_speed
                if self.shot_context in ("match","training")
                else 2.20
            )
            pulse = 0.82 + 0.30 * (
                0.5 + 0.5 * math.sin(self.aim_phase * 0.61 + self.aim_speed_pulse)
            )
            self.aim_phase += dt * aim_speed * self.aim_direction * pulse
            if not hasattr(self,'_stochastic_aim'):
                from unpredictable_aim import Aim
                self._stochastic_aim=Aim(self.career.rng.getrandbits(64),self.aim_x,self.aim_z)
            self.aim_x,self.aim_z=self._stochastic_aim.advance(dt,aim_speed,self.goal_half_width,self.goal_height,self.ball.radius+.09)


    def _choose_shot_origin(self) -> None:
        if self.shot_context=='training':
            # The shared delivery is installed after the complete shot reset.
            self.shot_type='kick';self.one_on_one=False
            self.shot_origin_x,self.shot_origin_y=PENALTY_ORIGIN
            self.ball.reset(self.shot_origin_x,self.shot_origin_y)
            self.field_players=[];self.player_kick_progress=0.;self.last_field_collision=None
            return
        if self.shot_context=="match" and self.current_chance_difficulty=="penalty":
            self.one_on_one=True;self.shot_type="penalty";self.last_origin_index=-2
            self.shot_origin_x,self.shot_origin_y=PENALTY_ORIGIN
            self.ball.reset(self.shot_origin_x,self.shot_origin_y)
            self.player_kick_progress=0.0;self.last_field_collision=None
            self.field_players=[];self.goalkeeper_x=0.0;self.goalkeeper_vx=0.0
            return
        if self.shot_context == "training" or (self.shot_context == "match" and self.current_chance_difficulty in ("easy", "hard")):
            rng = self.career.rng
            practice = self.shot_context == "training"
            easy = not practice and self.current_chance_difficulty == "easy"
            self.one_on_one = easy
            self.shot_type = "kick"
            self.last_origin_index = -4 if easy else -5
            if easy:
                self.shot_type = rng.choices(("kick", "header"), weights=(90, 10), k=1)[0]
                self.shot_origin_x = rng.uniform(-1.8, 1.8)
                self.shot_origin_y = rng.uniform(8.0, 11.0)
                if self.shot_type == "penalty":
                    self.shot_origin_x, self.shot_origin_y = PENALTY_ORIGIN
                elif self.shot_type == "header":
                    self.one_on_one = False
                    self.shot_origin_y = rng.uniform(4.3, 5.1)
            else:
                self.shot_origin_x = rng.choice((-1, 1)) * (rng.uniform(3.0, 6.0) if practice else rng.uniform(4.0, 7.5))
                self.shot_origin_y = rng.uniform(13.0, 17.0) if practice else rng.uniform(15.5, 20.0)
                # The fixed stadium camera can crop the near touchline on
                # narrower landscape displays. Mirror the same difficult
                # angle to the visible side rather than hiding the shooter.
                screen_x, _ = self.project(self.shot_origin_x, self.shot_origin_y, 0)
                if not self.x + self.width * 0.08 <= screen_x <= self.right - self.width * 0.08:
                    self.shot_origin_x = -abs(self.shot_origin_x)
                if not practice and rng.random() < 0.20:
                    self.shot_type = "free_kick"
            self.ball.reset(self.shot_origin_x, self.shot_origin_y, HEADER_BALL_HEIGHT if self.shot_type == "header" else None)
            self.player_kick_progress = 0.0
            self.last_field_collision = None
            self._generate_field_players()
            self.goalkeeper_x = self._aligned_goalkeeper_x()
            self.goalkeeper_vx = 0.0
            return
        # Os cabeceamentos surgem apenas dentro da pequena área. Nos restantes
        # lances, o rematador pode aparecer em qualquer zona ou ângulo útil.
        if self.shot_context == "match" and random.random() < 0.035:
            self.one_on_one = True
            self.shot_type = "penalty"
            self.last_origin_index = -2
            self.shot_origin_x = PENALTY_ORIGIN[0]
            self.shot_origin_y = PENALTY_ORIGIN[1]
            self.ball.reset(self.shot_origin_x, self.shot_origin_y)
            self.player_kick_progress = 0.0
            self.last_field_collision = None
            self._generate_field_players()
            self.goalkeeper_x = 0.0
            self.goalkeeper_vx = 0.0
            return
        # Livres diretos fora da área. A barreira é sempre de quatro jogadores
        # e fica aproximadamente à distância regulamentar de 9,15 m da bola.
        if self.shot_context == "match" and random.random() < 0.12:
            self.one_on_one = False
            self.shot_type = "free_kick"
            self.last_origin_index = -3
            base_x, base_y = random.choice(FREE_KICK_ORIGINS)
            self.shot_origin_x = base_x + random.uniform(-0.45, 0.45)
            self.shot_origin_y = base_y + random.uniform(-0.35, 0.35)
            self.ball.reset(self.shot_origin_x, self.shot_origin_y)
            self.player_kick_progress = 0.0
            self.last_field_collision = None
            self._generate_field_players()
            self.goalkeeper_x = self._aligned_goalkeeper_x()
            self.goalkeeper_vx = 0.0
            return


        self.one_on_one = random.random() < 0.18
        use_header = not self.one_on_one and random.random() < 0.28
        if use_header:
            offset = len(SHOT_ORIGINS)
            choices = [
                i for i in range(len(HEADER_ORIGINS))
                if offset + i != self.last_origin_index
            ]
            index = random.choice(choices)
            self.last_origin_index = offset + index
            base_x, base_y = HEADER_ORIGINS[index]
            self.shot_type = "header"
            jitter_x, jitter_y = 0.38, 0.24
        else:
            choices = [
                i for i in range(len(SHOT_ORIGINS))
                if i != self.last_origin_index
            ]
            index = random.choice(choices)
            self.last_origin_index = index
            base_x, base_y = SHOT_ORIGINS[index]
            self.shot_type = "kick"
            jitter_x, jitter_y = 0.65, 0.45


        self.shot_origin_x = base_x + random.uniform(-jitter_x, jitter_x)
        self.shot_origin_y = base_y + random.uniform(-jitter_y, jitter_y)
        start_z = HEADER_BALL_HEIGHT if self.shot_type == "header" else None
        self.ball.reset(self.shot_origin_x, self.shot_origin_y, start_z)
        self.player_kick_progress = 0.0
        self.last_field_collision = None
        self._generate_field_players()
        self.goalkeeper_x = self._aligned_goalkeeper_x()
        self.goalkeeper_vx = 0.0


    def _generate_field_players(self) -> None:
        """Organiza defesa em duas linhas, preservando paredes e duelos isolados."""
        if self.current_chance_difficulty in ("easy","penalty") and self.shot_context in ("match","training"):
            self.field_players = []
            return
        defenders = (
            (-8.7, 3.0),
            (-5.5, 5.1),
            (-1.9, 4.2),
            (1.9, 4.4),
            (5.5, 5.0),
            (8.7, 3.1),
            (-3.8, 8.4),
            (3.8, 8.6),
        )
        attackers = (
            (-8.0, 6.4),
            (-4.4, 6.9),
            (-1.2, 5.8),
            (2.7, 6.4),
            (6.5, 5.9),
            (0.4, 9.5),
        )


        if self.shot_type == "free_kick":
            distance = max(0.1, math.hypot(self.shot_origin_x, self.shot_origin_y))
            to_goal_x = -self.shot_origin_x / distance
            to_goal_y = -self.shot_origin_y / distance
            wall_center_x = self.shot_origin_x + to_goal_x * 9.15
            wall_center_y = self.shot_origin_y + to_goal_y * 9.15
            perp_x, perp_y = -to_goal_y, to_goal_x
            spacing = 0.72
            self.field_players = [
                FieldPlayer(
                    wall_center_x + perp_x * spacing * offset,
                    wall_center_y + perp_y * spacing * offset,
                    "defender",
                    random.uniform(0.0, math.tau),
                )
                for offset in (-1.5, -0.5, 0.5, 1.5)
            ]
            return


        if not self.one_on_one:
            from defensive_shape import block
            self.field_players=[]
            for i,(x,y,line) in enumerate(block(self.shot_origin_x,self.shot_origin_y)):
                player=FieldPlayer(x,y,'defender',i*.83);player.formation_line=line
                self.field_players.append(player)
            return
        if self.one_on_one:
            # A genuine one-on-one contains only the shooter and goalkeeper.
            # _choose_shot_origin also forces these opportunities to be kicks.
            supporting_attacker_count = 0
            defender_count = 0
        else:
            # The shooter counts as one attacker. Smaller groups remain more
            # common, but every non-one-on-one play has at least as many
            # opponents as players from the shooter's team.
            supporting_attacker_count = random.choices(
                (0, 1, 2, 3, 4),
                weights=(42, 28, 17, 9, 4),
                k=1,
            )[0]
            attacking_team_count = 1 + supporting_attacker_count
            possible_defender_counts = tuple(range(attacking_team_count, 6))
            defender_count = random.choices(
                possible_defender_counts,
                weights=tuple(
                    max(1, 6 - 2 * offset)
                    for offset in range(len(possible_defender_counts))
                ),
                k=1,
            )[0]
        available_defenders = [
            position for position in defenders
            if math.hypot(
                position[0] - self.shot_origin_x,
                position[1] - self.shot_origin_y,
            ) >= 1.90
        ]
        available_attackers = [
            position for position in attackers
            if math.hypot(
                position[0] - self.shot_origin_x,
                position[1] - self.shot_origin_y,
            ) >= 1.90
        ]
        if len(available_defenders) < defender_count:
            available_defenders = list(defenders)
        if len(available_attackers) < supporting_attacker_count:
            available_attackers = list(attackers)
        team_selections = (
            (
                "defender",
                random.sample(
                    available_defenders,
                    min(defender_count, len(available_defenders)),
                ),
            ),
            (
                "attacker",
                random.sample(
                    available_attackers,
                    min(supporting_attacker_count, len(available_attackers)),
                ),
            ),
        )


        players: list[FieldPlayer] = []
        for team, formation in team_selections:
            for base_x, base_y in formation:
                x = base_x + random.uniform(-0.48, 0.48)
                y = base_y + random.uniform(-0.38, 0.38)
                # Deixa espaço para o gesto do rematador, sem abrir
                # artificialmente o corredor entre a bola e a baliza.
                players.append(
                    FieldPlayer(x, y, team, random.uniform(0.0, math.tau))
                )
        self.field_players = players


    def _finishing_balance(self):
        from finishing_balance import finishing_balance,NEUTRAL
        if self.shot_context not in ('match','training'):return NEUTRAL
        wide_duel=self.current_opportunity is not None and self.current_opportunity.kind=='angled_through_ball'
        return finishing_balance(self.shot_type,self.one_on_one and not wide_duel,math.hypot(self.shot_origin_x,self.shot_origin_y))

    def _defensive_profile(self):
        from defensive_difficulty import defensive_profile
        club=self.career.club
        opponent=None
        if self.shot_context=='match' and self.match_home is not None and self.match_away is not None and club is not None:
            opponent=self.match_away if self.match_home.uid==club.uid else self.match_home
        tier=(opponent or club).tier if (opponent or club) is not None else 4
        return defensive_profile(tier,self.match_is_international and self.shot_context=='match')

    def _aligned_goalkeeper_x(self) -> float:
        """Posição na linha entre a bola e o centro da baliza."""
        if self.ball.y > GOALKEEPER_Y + 0.05:
            aligned = self.ball.x * GOALKEEPER_Y / self.ball.y
        else:
            aligned = self.ball.x
        return clamp(
            aligned,
            -self.goal_half_width + 0.42,
            self.goal_half_width - 0.42,
        )


    def _update_goalkeeper_idle(self, dt: float) -> None:
        if self.shot_type=='penalty':self.goalkeeper_x=0.;self.goalkeeper_vx=0.
        # Pequenos passos laterais em vez de saltar diretamente para o eixo.
        self._move_goalkeeper_towards(
            self._aligned_goalkeeper_x(), dt, max_speed=1.65, acceleration=8.2
        )
        self.goalkeeper_dive_progress = 0.0
        self.goalkeeper_dive_amount = 0.0
        self.goalkeeper_is_diving = False
        self.goalkeeper_should_dive = False
        self.goalkeeper_high_reach = 0.0
        self.goalkeeper_low_reach = 0.0
        self.goalkeeper_save_height = None
        self.goalkeeper_save_x = None
        self.goalkeeper_dive_age = 0.0
        self.goalkeeper_tip_age = -1.0
        self.goalkeeper_tip_contact = None


    def _move_goalkeeper_towards(
        self,
        target: float,
        dt: float,
        max_speed: float,
        acceleration: float,
    ) -> None:
        """Deslocação lateral com aceleração, travagem e mudança de apoio."""
        low = -self.goal_half_width + 0.42
        high = self.goal_half_width - 0.42
        target = clamp(target, low, high)
        gap = target - self.goalkeeper_x
        desired_speed = clamp(gap * 7.0, -max_speed, max_speed)
        speed_change = acceleration * dt
        self.goalkeeper_vx += clamp(
            desired_speed - self.goalkeeper_vx,
            -speed_change,
            speed_change,
        )
        next_x = self.goalkeeper_x + self.goalkeeper_vx * dt
        if (target - self.goalkeeper_x) * (target - next_x) <= 0.0:
            next_x = target
            self.goalkeeper_vx *= 0.32
        self.goalkeeper_x = clamp(next_x, low, high)
        if abs(gap) < 0.012 and abs(self.goalkeeper_vx) < 0.08:
            self.goalkeeper_x = target
            self.goalkeeper_vx = 0.0


    def _update_goalkeeper_shot(self, dt: float) -> None:
        if self.goalkeeper_tip_age>=0:self.goalkeeper_tip_age+=dt
        if self.goalkeeper_holding:
            self.goalkeeper_catch_age += dt
            self._attach_held_ball()
            return
        prediction = self._predict_ball_at_y(GOALKEEPER_Y)


        # Depois do impulso, o GR já não muda de ideia no ar.
        if self.goalkeeper_is_diving:
            self.goalkeeper_dive_age += dt
            self.goalkeeper_dive_progress = clamp(
                self.goalkeeper_dive_progress + dt * self.goalkeeper_dive_speed,
                0.0,
                1.0,
            )
            progress = self.goalkeeper_dive_progress
            ease = 1.0 - math.pow(1.0 - progress, 3.0)
            self.goalkeeper_x = (
                self.goalkeeper_dive_start_x
                + (self.goalkeeper_target_x - self.goalkeeper_dive_start_x) * ease
            )
            self.goalkeeper_vx = 0.0
            return


        if self.goalkeeper_reaction > 0.0:
            # Enquanto lê a trajetória, ajusta os apoios e mantém-se alinhado
            # com a posição lateral atual da bola.
            reading_target = 0. if self.shot_type=='penalty' else self._aligned_goalkeeper_x()
            self._move_goalkeeper_towards(
                reading_target,
                dt,
                max_speed=1.55,
                acceleration=8.0,
            )
            self.goalkeeper_dive_start_x = self.goalkeeper_x
            self.goalkeeper_reaction -= dt
            return


        if prediction is None:
            self.goalkeeper_should_dive = False
            return


        time_to_keeper, intercept_x, intercept_z = prediction
        threatens_goal = (
            abs(intercept_x) <= self.goal_half_width + 0.20
            and -0.10 <= intercept_z <= self.goal_height + 0.20
        )
        perceived_x=self.penalty_dive_target if self.shot_type=='penalty' and self.penalty_dive_target is not None else intercept_x+self.goalkeeper_read_error
        horizontal_gap = perceived_x - self.goalkeeper_x


        # Uma bola exterior ou dirigida ao corpo não justifica um mergulho.
        # O GR acompanha-a com passos curtos, mantendo os pés no relvado.
        # Uma bola a cerca de meio metro do eixo já merece um gesto curto de
        # defesa; anteriormente algumas passavam rente ao braço sem mergulho.
        body_width = 0.49 if intercept_z < 1.65 else 0.39
        needs_high_jump = intercept_z > 1.68
        self.goalkeeper_should_dive = self.shot_type=='penalty' or threatens_goal and (
            abs(horizontal_gap) > body_width or needs_high_jump
        )
        if not self.goalkeeper_should_dive:
            target = clamp(
                perceived_x if threatens_goal else self._aligned_goalkeeper_x(),
                -self.goal_half_width + 0.42,
                self.goal_half_width - 0.42,
            )
            self._move_goalkeeper_towards(
                target,
                dt,
                max_speed=1.78,
                acceleration=10.0,
            )
            self.goalkeeper_dive_start_x = self.goalkeeper_x
            self.goalkeeper_dive_progress = 0.0
            self.goalkeeper_is_diving = False
            return


        # Competitive ability changes footwork and commitment, not save volumes.
        profile=self._defensive_profile()
        # Continua a ajustar os apoios antes do mergulho.
        # Em bolas cruzadas, este cálculo é feito no plano do GR, não no fundo
        # da baliza, evitando lançamentos precoces e deslocações impossíveis.
        if time_to_keeper > profile.commitment_time + .10*clamp((intercept_z-1.4)/.7,0.0,1.0):
            step_target = clamp(
                0. if self.shot_type=='penalty' else perceived_x,
                -self.goal_half_width + 0.42,
                self.goal_half_width - 0.42,
            )
            self._move_goalkeeper_towards(
                step_target,
                dt,
                max_speed=profile.step_speed if profile else 1.95,
                acceleration=profile.acceleration if profile else 10.5,
            )
            self.goalkeeper_dive_start_x = self.goalkeeper_x
            return


        self.goalkeeper_is_diving = True
        self.goalkeeper_vx = 0.0
        self.goalkeeper_dive_start_x = self.goalkeeper_x
        self.goalkeeper_dive_age = 0.0
        self.goalkeeper_high_reach = clamp(
            (intercept_z - 1.0) / 1.30,
            0.0,
            1.0,
        )
        self.goalkeeper_low_reach=clamp((.95-intercept_z)/.70,0.0,1.0)
        self.goalkeeper_save_height=clamp(intercept_z + self.goalkeeper_vertical_error,.18,self.goal_height+.15)
        self.goalkeeper_save_x = perceived_x
        dive_delta = perceived_x - self.goalkeeper_x
        # Um mergulho desloca o centro de massa no máximo cerca de 1,72 m.
        # A limitação é ainda mais importante nas trajetórias muito cruzadas.
        crossing_ratio = abs(self.ball.vx) / max(0.1, abs(self.ball.vy))
        maximum_reach = 1.72 - 0.25 * clamp(crossing_ratio / 1.2, 0.0, 1.0)
        dive_delta = clamp(dive_delta, -maximum_reach, maximum_reach)
        self.goalkeeper_target_x = clamp(
            self.goalkeeper_x + dive_delta * .68,
            -self.goal_half_width + 0.48,
            self.goal_half_width - 0.48,
        )
        self.goalkeeper_dive_sign = 1.0 if dive_delta >= 0.0 else -1.0
        lateral_dive = clamp((abs(dive_delta) - 0.18) / 1.10, 0.0, 1.0)
        if abs(dive_delta) > 0.42:
            lateral_dive = max(0.34, lateral_dive)
        self.goalkeeper_dive_amount = lateral_dive


    def _predict_ball_at_y(
        self,
        target_y: float,
    ) -> Optional[tuple[float, float, float]]:
        """Prevê tempo, posição lateral e altura no plano indicado."""
        ball = self.ball
        if ball.vy >= -0.01 or ball.y <= target_y:
            return None
        time = (ball.y - target_y) / -ball.vy
        return (
            time,
            ball.x + ball.vx * time,
            ball.z + ball.vz * time - 0.5 * GRAVITY * time * time,
        )


    def shoot(self, x: Optional[float] = None, z: Optional[float] = None) -> None:
        if self._context_help is not None or self.state!=self.STATE_AIMING:return
        if self.shot_type=='header':
            from heading_animation import queue
            queue(self,x,z);return
        self._launch_shot(x,z)

    def _launch_shot(self, x: Optional[float] = None, z: Optional[float] = None) -> None:
        if self._context_help is not None or self.state != self.STATE_AIMING:
            return


        if x is not None and z is not None:
            self.auto_aim = False
            self.aim_x = clamp(x, -self.goal_half_width + 0.16, self.goal_half_width - 0.16)
            self.aim_z = clamp(z, 0.18, self.goal_height - 0.10)


        self.attempts += 1
        self.state = self.STATE_SHOT
        self.state_age = 0.0
        self.outcome_registered = False
        self.result_text = ""
        self.last_goal_line_point = None


        start_z = HEADER_BALL_HEIGHT if self.shot_type == "header" else None
        self.ball.reset(self.shot_origin_x, self.shot_origin_y, start_z)
        self.ball.active = True
        self.goalkeeper_x = self._aligned_goalkeeper_x()
        self.player_kick_progress = 0.0
        self.last_field_collision = None
        self.goalkeeper_high_reach = 0.0
        self.goalkeeper_low_reach = 0.0
        self.goalkeeper_save_height = None
        self.goalkeeper_save_x = None
        self.goalkeeper_dive_age = 0.0
        self.goalkeeper_tip_age = -1.0
        self.goalkeeper_tip_contact = None


        # Distância medida à linha de golo: de perto o remate é mais preciso
        # e o GR tem menos tempo; de longe há mais dispersão e melhor leitura.
        self.shot_distance_factor = clamp(
            (self.shot_origin_y - 6.0) / 12.0, 0.0, 1.0
        )
        # The visible marker is the contact target; no hidden random offset.
        destination_x, destination_z = self.aim_x, self.aim_z

        # O tempo de voo adapta-se à distância e à potência do remate.
        horizontal_distance = math.hypot(
            destination_x - self.ball.x, self.ball.y
        )
        flight_time = self._shot_flight_time(horizontal_distance, self.shot_type == "header")
        if self.shot_context=='match':flight_time/=self.career.low_finish_speed(self.shot_type,destination_z)

        from shot_trajectory import opportunity_velocity
        self.ball.vx,self.ball.vy,self.ball.vz = opportunity_velocity(
            (self.ball.x,self.ball.y,self.ball.z),
            (destination_x,destination_z),flight_time)

        # Perto, o GR reage tarde e adivinha pior; de longe lê melhor a bola.
        goalkeeper_error = 0.88 - 0.76 * self.shot_distance_factor
        ability_error = random.gauss(0.0, goalkeeper_error)
        self.goalkeeper_read_error = ability_error
        self.goalkeeper_target_x = clamp(
            destination_x + ability_error,
            -self.goal_half_width + 0.62,
            self.goal_half_width - 0.62,
        )
        reaction_low = 0.22 - 0.06 * self.shot_distance_factor
        reaction_high = 0.34 - 0.09 * self.shot_distance_factor
        hard = self.shot_context == "match" and self.current_chance_difficulty == "hard"
        if hard:
            self.goalkeeper_read_error = random.gauss(0.0, 0.13)
            reaction_low, reaction_high = 0.18, 0.27
        if self.shot_context in ('match','training'):
            profile=self._defensive_profile()
            reaction_low,reaction_high=profile.reaction_low,profile.reaction_high
            # A close one-on-one stays harder to read than a distant shot.
            reading_error=profile.reading_error*(1.0 if hard else 1.8-.6*self.shot_distance_factor)
            self.goalkeeper_read_error=random.gauss(0.0,reading_error)
            self.goalkeeper_target_x=clamp(destination_x+self.goalkeeper_read_error,-self.goal_half_width+.62,self.goal_half_width-.62)
        balance=self._finishing_balance()
        self.goalkeeper_read_error*=balance.reading_error
        reaction_low+=balance.reaction_delay;reaction_high+=balance.reaction_delay
        from finishing_balance import placed_keeper_balance
        delay,spread,bias=placed_keeper_balance(self.shot_type,destination_x,self.goal_half_width)
        self.goalkeeper_read_error=self.goalkeeper_read_error*spread+bias
        reaction_low+=delay;reaction_high+=delay
        self.goalkeeper_target_x=clamp(destination_x+self.goalkeeper_read_error,-self.goal_half_width+.62,self.goal_half_width-.62)
        self.goalkeeper_vertical_error=random.gauss(0.0,.16)
        self.goalkeeper_reaction = random.uniform(reaction_low, reaction_high) * (1.0 - .25*clamp((destination_z-1.4)/.7,0.0,1.0))
        self.goalkeeper_dive_speed = profile.dive_speed + 1.2*clamp((destination_z-1.4)/.7,0.0,1.0) - .8*clamp((.8-destination_z)/.6,0.0,1.0)
        dive_delta = self.goalkeeper_target_x - self.goalkeeper_x
        self.goalkeeper_should_dive = (
            abs(destination_x - self.goalkeeper_x) > 0.58
        )
        self.goalkeeper_dive_start_x = self.goalkeeper_x
        self.goalkeeper_dive_progress = 0.0
        self.goalkeeper_dive_sign = 1.0 if dive_delta >= 0.0 else -1.0
        self.goalkeeper_dive_amount = (
            clamp((abs(dive_delta) - 0.18) / 1.30, 0.0, 1.0)
            if self.goalkeeper_should_dive
            else 0.0
        )
        self.goalkeeper_is_diving = False
        self.goalkeeper_vx = 0.0
        self.penalty_dive_target=None
        if self.shot_type=='penalty':
            from finishing_balance import penalty_dive_target
            self.goalkeeper_x=0.;self.goalkeeper_dive_start_x=0.
            self.penalty_dive_target=penalty_dive_target(random,destination_x,self.goal_half_width)
            self.goalkeeper_reaction=random.uniform(.08,.16)


    def _update_ball(self, dt: float) -> None:
        ball = self.ball
        if self.goalkeeper_holding:
            self._attach_held_ball()
            return
        old_x = ball.x
        old_y = ball.y
        old_z = ball.z


        ball.post_cooldown = max(0.0, ball.post_cooldown - dt)
        ball.player_cooldown = max(0.0, ball.player_cooldown - dt)
        ball.net_cooldown = max(0.0, ball.net_cooldown - dt)
        ball.vz -= GRAVITY * dt
        ball.x += ball.vx * dt
        ball.y += ball.vy * dt
        ball.z += ball.vz * dt


        # Resistência do ar suave.
        drag = math.pow(0.996, dt * 60.0)
        ball.vx *= drag
        ball.vy *= drag
        ball.vz *= drag


        self._collide_field_players(old_x, old_y, old_z)
        self._collide_goal_frame()
        saved = self._collide_goalkeeper()


        if (
            not ball.crossed_goal
            and not saved
            and old_y > 0.0 >= ball.y
        ):
            # Usa a interseção exata da trajetória com y=0. Verificar a posição
            # já atrás da linha podia transformar um remate exterior em golo.
            crossing = clamp(old_y / max(1e-9, old_y - ball.y), 0.0, 1.0)
            goal_line_x = old_x + (ball.x - old_x) * crossing
            goal_line_z = old_z + (ball.z - old_z) * crossing
            self.last_goal_line_point = (goal_line_x, goal_line_z)
            ball.crossed_goal = True
            # A decisão segue o centro da bola no instante em que cruza a linha.
            # Assim, um remate junto ao poste que entra visualmente conta como
            # golo, sem usar a posição posterior da bola para falsear o lance.
            if (
                abs(goal_line_x) < self.goal_half_width
                and 0.0 < goal_line_z < self.goal_height
            ):
                self._register_goal((goal_line_x,0.,goal_line_z),dt*(1.-crossing))
            else:
                self._register_non_goal()


        # A rede interior só prende bolas que entraram legalmente. Um remate
        # exterior junto ao poste não pode ser puxado para dentro pela malha e
        # parecer golo depois de já ter sido classificado como falhado.
        if (
            ball.y < 0.0
            and self.result_text == "GOAL!"
            and (abs(ball.x) <= self.goal_half_width + 0.35 or abs(old_x) <= self.goal_half_width + 0.35)
        ):
            self._collide_net(old_x, old_y, old_z)


        # Relvado: a bola perde energia a cada ressalto.
        if ball.z < ball.radius:
            ball.z = ball.radius
            if ball.vz < 0.0:
                inside_net = self.result_text == "GOAL!" and ball.y < 0.0
                ball.vz = -ball.vz * (0.27 if inside_net else 0.48)
                ground_drag = 0.74 if inside_net else 0.82
                ball.vx *= ground_drag
                ball.vy *= ground_drag


        # Bola que saiu claramente da zona útil.
        if not self.outcome_registered:
            if (
                ball.y < -self.goal_net_depth - 1.2
                or abs(ball.x) > 22.0
                or ball.y > self.shot_origin_y + 4.0
            ):
                self._register_non_goal()


        if ball.speed < 0.42 and ball.z <= ball.radius + 0.01:
            if not self.outcome_registered:
                self._register_non_goal()
            ball.active = False


        if self.outcome_registered and self.state == self.STATE_SHOT:
            self.state = self.STATE_RESULT
            self.state_age = 0.0


    # ------------------------------------------------------------------
    # Colisões
    # ------------------------------------------------------------------
    def _field_player_position(self, player: FieldPlayer) -> tuple[float, float]:
        """Pequenos ajustes de apoio, partilhados pelo desenho e colisões."""
        pressure=getattr(self,'_pressure',None)
        if pressure is not None and pressure.actor is player:return pressure.position
        elapsed = self.frozen_scene_time if self.state==self.STATE_AIMING and self.frozen_scene_time is not None else getattr(self, "elapsed", 0.0)
        if self.state==self.STATE_BUILDUP and hasattr(player,'high_line_slot'):
            return self.current_opportunity.high_line_defender(player.high_line_slot,self.buildup_progress)
        if self.state==self.STATE_BUILDUP and player is self.onside_defender:
            return self.current_opportunity.chasing_defender(self.buildup_progress)
        if self.state==self.STATE_BUILDUP and player is self.buildup_blocker:return (player.x,player.y)
        if player in self.buildup_actors:
            if self.current_opportunity.kind=='cutback' and player is self.buildup_actors[0]:
                a,b=self.current_opportunity.points[:2];t=min(1.,self.buildup_progress*2)
                return (a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t+.4)
            return (player.x,player.y+.4 if player.team=='attacker' else player.y)
        if getattr(player,'formation_line',None):
            if self.state==self.STATE_BUILDUP:
                from defensive_shape import shift
                dx,dy=shift(self.current_opportunity,self.buildup_progress)
                return player.x+dx,player.y+dy
            return player.x,player.y
        if self.state==self.STATE_BUILDUP:
            amount=1.-self.buildup_progress
            return (player.x+math.sin(player.phase)*.8*amount,player.y+1.2*amount)
        return player.x,player.y


    def _collide_field_players(
        self,
        old_x: float,
        old_y: float,
        old_z: float,
    ) -> bool:
        """Deteta o primeiro impacto varrido e desvia a bola nesse ponto."""
        ball = self.ball
        if ball.player_cooldown > 0.0:
            return False


        start = (old_x, old_y, old_z)
        movement = (ball.x - old_x, ball.y - old_y, ball.z - old_z)
        movement_size_sq = dot3(movement, movement)
        if movement_size_sq < 1e-9:
            return False


        # Três volumes representam pernas, tronco e cabeça. A interseção é
        # calculada ao longo de todo o passo para não atravessar jogadores em
        # remates rápidos num telemóvel que esteja a renderizar a 30 fps.
        body_parts = (
            (0.43 * FIELD_PLAYER_SCALE, 0.25 * FIELD_PLAYER_SCALE),
            (1.08 * FIELD_PLAYER_SCALE, 0.34 * FIELD_PLAYER_SCALE),
            (1.73 * FIELD_PLAYER_SCALE, 0.22 * FIELD_PLAYER_SCALE),
        )
        earliest: Optional[
            tuple[float, FieldPlayer, tuple[float, float, float]]
        ] = None


        for player in self.field_players:
            player_x, player_y = self._field_player_position(player)
            for center_z, body_radius in body_parts:
                center = (player_x, player_y, center_z)
                relative = subtract3(start, center)
                radius = ball.radius + body_radius
                quadratic_b = 2.0 * dot3(relative, movement)
                quadratic_c = dot3(relative, relative) - radius * radius
                discriminant = (
                    quadratic_b * quadratic_b
                    - 4.0 * movement_size_sq * quadratic_c
                )
                if discriminant < 0.0:
                    continue
                root = math.sqrt(discriminant)
                t0 = (-quadratic_b - root) / (2.0 * movement_size_sq)
                t1 = (-quadratic_b + root) / (2.0 * movement_size_sq)
                valid = [amount for amount in (t0, t1) if 0.0 <= amount <= 1.0]
                if quadratic_c <= 0.0:
                    valid.append(0.0)
                if not valid:
                    continue
                amount = min(valid)
                if earliest is None or amount < earliest[0]:
                    earliest = (amount, player, center)


        if earliest is None:
            return False


        amount, player, center = earliest
        impact = (
            old_x + movement[0] * amount,
            old_y + movement[1] * amount,
            old_z + movement[2] * amount,
        )
        normal = subtract3(impact, center)
        normal_size = length3(*normal)
        if normal_size < 1e-6:
            normal = normalize3((-ball.vx, -ball.vy, -ball.vz))
        else:
            normal = (
                normal[0] / normal_size,
                normal[1] / normal_size,
                normal[2] / normal_size,
            )


        approach = ball.vx * normal[0] + ball.vy * normal[1] + ball.vz * normal[2]
        if approach >= 0.0:
            return False


        # Reflexão amortecida: um bloco tira velocidade, mas conserva uma
        # trajetória suficientemente viva para haver ressaltos e autogolos.
        restitution = 1.34
        ball.vx = (ball.vx - restitution * approach * normal[0]) * 0.76
        ball.vy = (ball.vy - restitution * approach * normal[1]) * 0.76
        ball.vz = (ball.vz - restitution * approach * normal[2]) * 0.76
        ball.x = impact[0] + normal[0] * 0.008
        ball.y = impact[1] + normal[1] * 0.008
        ball.z = max(ball.radius, impact[2] + normal[2] * 0.008)
        ball.player_cooldown = 0.10
        self.last_field_collision = (player.team, ball.x, ball.y)
        return True


    def _collide_goal_frame(self) -> bool:
        if self.ball.post_cooldown > 0.0:
            return False


        hw = self.goal_half_width
        segments = (
            ((-hw, 0.0, 0.0), (-hw, 0.0, self.goal_height)),
            ((hw, 0.0, 0.0), (hw, 0.0, self.goal_height)),
            ((-hw, 0.0, self.goal_height), (hw, 0.0, self.goal_height)),
        )
        for start, end in segments:
            if self._collide_segment(start, end, POST_RADIUS):
                self.ball.post_cooldown = 0.055
                if not self.outcome_registered:
                    self.result_text = "OFF THE POST!"
                    self.result_color = (1.0, 0.78, 0.18, 1.0)
                return True
        return False


    def _collide_segment(
        self,
        start: tuple[float, float, float],
        end: tuple[float, float, float],
        segment_radius: float,
    ) -> bool:
        px, py, pz = self.ball.x, self.ball.y, self.ball.z
        ax, ay, az = start
        bx, by, bz = end
        abx, aby, abz = bx - ax, by - ay, bz - az
        apx, apy, apz = px - ax, py - ay, pz - az
        denom = abx * abx + aby * aby + abz * abz
        t = clamp((apx * abx + apy * aby + apz * abz) / denom, 0.0, 1.0)
        cx, cy, cz = ax + abx * t, ay + aby * t, az + abz * t
        nx, ny, nz = px - cx, py - cy, pz - cz
        distance = length3(nx, ny, nz)
        minimum = self.ball.radius + segment_radius
        if distance >= minimum:
            return False


        if distance < 1e-6:
            nx, ny, nz, distance = 0.0, 1.0, 0.0, 1.0
        nx, ny, nz = nx / distance, ny / distance, nz / distance
        correction = minimum - distance + 0.002
        self.ball.x += nx * correction
        self.ball.y += ny * correction
        self.ball.z += nz * correction


        dot = self.ball.vx * nx + self.ball.vy * ny + self.ball.vz * nz
        if dot < 0.0:
            restitution = 1.78
            self.ball.vx -= restitution * dot * nx
            self.ball.vy -= restitution * dot * ny
            self.ball.vz -= restitution * dot * nz
            self.ball.vx *= 0.88
            self.ball.vy *= 0.88
            self.ball.vz *= 0.88
        return True


    def _collide_goalkeeper(self) -> bool:
        ball = self.ball
        if (
            ball.vy >= 0.0
            or 0<=self.goalkeeper_tip_age<.5
            or ball.y < GOALKEEPER_Y - 0.36
            or ball.y > GOALKEEPER_Y + 0.36
        ):
            return False


        pose = self._goalkeeper_pose()
        segments = (
            (pose["hand_l"], pose["shoulder_l"], 0.24 * self.goalkeeper_scale),
            (pose["hand_r"], pose["shoulder_r"], 0.24 * self.goalkeeper_scale),
            (pose["shoulder_l"], pose["hip_l"], 0.27 * self.goalkeeper_scale),
            (pose["shoulder_r"], pose["hip_r"], 0.27 * self.goalkeeper_scale),
            (pose["shoulder_l"], pose["shoulder_r"], 0.25 * self.goalkeeper_scale),
            (pose["hip_l"], pose["foot_l"], 0.19 * self.goalkeeper_scale),
            (pose["hip_r"], pose["foot_r"], 0.19 * self.goalkeeper_scale),
        )
        saved = any(
            self._distance_to_segment_2d(
                ball.x, ball.z, start[0], start[1], end[0], end[1]
            )
            <= ball.radius + body_radius
            for start, end, body_radius in segments
        )
        head = pose["head"]
        saved = saved or math.hypot(
            ball.x - head[0], ball.z - head[1]
        ) <= ball.radius + 0.25 * self.goalkeeper_scale
        if not saved:
            return False


        if not self.goalkeeper_is_diving and ball.z <= 1.85 and abs(ball.x - self.goalkeeper_x) <= 0.55:
            self.goalkeeper_holding = True
            self.goalkeeper_catch_age = 0.0
            self.goalkeeper_tip_age = -1.0
            self.goalkeeper_tip_contact = None
            self.goalkeeper_vx = 0.0
            ball.goalkeeper_touched = True
            ball.active = False
            self._attach_held_ball()
            self._register_non_goal()
            return True
        high_central=(self.goalkeeper_is_diving and self.goalkeeper_high_reach>.55
                      and self.goalkeeper_dive_amount<.4 and ball.z>=self.goal_height*.70
                      and abs(ball.x-self.goalkeeper_x)<=.75)
        glove_contact=min(math.hypot(ball.x-pose[key][0],ball.z-pose[key][1]) for key in ('hand_l','hand_r'))<=ball.radius+.24*self.goalkeeper_scale+.04
        if high_central and glove_contact:
            # A real high glove contact redirects the ball behind/above the bar.
            # Keep the ball active: scoring/woodwork still follow its trajectory.
            self.goalkeeper_tip_age=0.
            self.goalkeeper_tip_contact=(ball.x,ball.y,ball.z)
            incoming=abs(ball.vy);ball.y=GOALKEEPER_Y+.32
            duration=clamp(ball.y/max(2.5,incoming*.28),.20,.45)
            from shot_trajectory import launch_velocity
            target=(ball.x+ball.vx*.04,self.goal_height+ball.radius+.22)
            ball.vx,ball.vy,ball.vz=launch_velocity((ball.x,ball.y,ball.z),target,duration)
            ball.goalkeeper_touched=True
            return True
        ball.y = GOALKEEPER_Y + 0.32
        # A luva amortece e desvia a bola para fora do corpo. Defesas baixas
        # seguem mais rasas; bolas altas não sobem de novo artificialmente.
        side = 1.0 if ball.x >= pose["center"][0] else -1.0
        contact_height = clamp(ball.z / self.goal_height, 0.0, 1.0)
        ball.vy = abs(ball.vy) * (0.40 - 0.08 * contact_height)
        ball.vx = ball.vx * 0.34 + side * (2.0 + 1.4 * contact_height)
        if contact_height < 0.30:
            ball.vz = max(0.38, abs(ball.vz) * 0.22)
        else:
            ball.vz = max(0.18, ball.vz * 0.16)
        # O toque não encerra a jogada: se a bola entrar depois da defesa,
        # continua a ser golo. A defesa só é confirmada quando ela não entra.
        ball.goalkeeper_touched = True
        return True


    @staticmethod
    def _distance_to_segment_2d(
        px: float,
        pz: float,
        ax: float,
        az: float,
        bx: float,
        bz: float,
    ) -> float:
        abx, abz = bx - ax, bz - az
        denominator = abx * abx + abz * abz
        if denominator < 1e-9:
            return math.hypot(px - ax, pz - az)
        amount = clamp(((px - ax) * abx + (pz - az) * abz) / denominator, 0.0, 1.0)
        closest_x = ax + abx * amount
        closest_z = az + abz * amount
        return math.hypot(px - closest_x, pz - closest_z)


    def _goalkeeper_pose(self) -> dict[str, tuple[float, float]]:
        """Esqueleto do GR: preparação, impulsão, voo e queda no relvado."""
        raw = clamp(self.goalkeeper_dive_progress, 0.0, 1.0)
        smooth = raw * raw * (3.0 - 2.0 * raw)
        dive = smooth * self.goalkeeper_dive_amount
        high = clamp(self.goalkeeper_high_reach, 0.0, 1.0)
        low = clamp(getattr(self,'goalkeeper_low_reach',0.0),0.0,1.0)


        # O centro de massa sobe e volta a descer. A versão anterior ficava
        # suspensa no ponto alto durante todo o ecrã de resultado.
        flight_duration = 0.66 + 0.10 * high
        flight_phase = clamp(self.goalkeeper_dive_age / flight_duration, 0.0, 1.0)
        flight = math.sin(flight_phase * math.pi)
        landing_raw = clamp(
            (self.goalkeeper_dive_age - flight_duration * 0.72) / 0.42,
            0.0,
            1.0,
        )
        landing = landing_raw * landing_raw * (3.0 - 2.0 * landing_raw)


        moving = clamp(abs(self.goalkeeper_vx) / 1.55, 0.0, 1.0)
        ready_crouch = (0.15 if self.state == self.STATE_SHOT else 0.09) + 0.05 * moving
        angle = self.goalkeeper_dive_sign * math.radians(82.0) * dive
        cosine, sine = math.cos(angle), math.sin(angle)
        center_x = self.goalkeeper_x
        center_z = self.goalkeeper_scale * (
            0.89 - ready_crouch - 0.29 * dive - 0.10 * landing * dive
        )
        jump_boost=self._defensive_profile().jump_boost
        center_z += self.goalkeeper_scale * flight * (0.42 + (0.85+jump_boost) * high)
        center_z -= self.goalkeeper_scale*.20*low*dive


        def transform(local_x: float, local_z: float) -> tuple[float, float]:
            local_x *= self.goalkeeper_scale
            local_z *= self.goalkeeper_scale
            return (
                center_x + local_x * cosine + local_z * sine,
                center_z - local_x * sine + local_z * cosine,
            )


        step = math.sin(self.elapsed * 9.2)
        left_lift = max(0.0, step) * 0.075 * moving
        right_lift = max(0.0, -step) * 0.075 * moving
        stance = 0.28 + 0.055 * moving
        pose = {
            "center": (center_x, center_z),
            "head": transform(0.0, 0.86),
            "shoulder_l": transform(-0.32, 0.50),
            "shoulder_r": transform(0.32, 0.50),
            "hip_l": transform(-0.19, -0.18),
            "hip_r": transform(0.19, -0.18),
            "foot_l": transform(-stance, -0.88 + left_lift),
            "foot_r": transform(stance, -0.88 + right_lift),
            "hand_l": transform(-0.68, 0.17 - ready_crouch * 0.35),
            "hand_r": transform(0.68, 0.17 - ready_crouch * 0.35),
        }


        # A perna do lado oposto dá o último impulso e a outra fica a arrastar
        # durante o voo, evitando a antiga rotação rígida de todo o corpo.
        if dive > 0.0 or high > 0.0:
            launch = clamp(max(dive, high * smooth) * (1.28 - .35*low), 0.0, 1.0)
            reach_x = center_x + self.goalkeeper_dive_sign * self.goalkeeper_scale * (0.08 + 1.50 * dive)
            save_x=getattr(self,'goalkeeper_save_x',None)
            if save_x is not None:
                reach_x=center_x+clamp(save_x-center_x,-1.35*self.goalkeeper_scale,1.35*self.goalkeeper_scale)
            reach_z = center_z + self.goalkeeper_scale * (
                0.24 + 0.88 * high + 0.12 * flight
            )
            # Low saves reach down rather than leaving both gloves above the ball.
            save_height=getattr(self,'goalkeeper_save_height',None)
            reach_z=clamp(save_height,.18,reach_z) if save_height is not None else reach_z*(1-low)+.18*low
            lead = "hand_r" if self.goalkeeper_dive_sign > 0.0 else "hand_l"
            trail = "hand_l" if lead == "hand_r" else "hand_r"
            for key, lag, vertical_offset in (
                (lead, 0.0, 0.08),
                (trail, 0.15, -0.08),
            ):
                old_x, old_z = pose[key]
                blend = clamp(launch - lag, 0.0, 1.0)
                pose[key] = (
                    old_x + (reach_x - old_x) * blend,
                    old_z + (
                        reach_z + vertical_offset * self.goalkeeper_scale - old_z
                    ) * blend,
                )


            push_key = "foot_l" if self.goalkeeper_dive_sign > 0.0 else "foot_r"
            trail_key = "foot_r" if push_key == "foot_l" else "foot_l"
            push_x, push_z = pose[push_key]
            trail_x, trail_z = pose[trail_key]
            pose[push_key] = (
                push_x - self.goalkeeper_dive_sign * 0.10 * self.goalkeeper_scale * smooth,
                max(0.02, push_z - 0.12 * self.goalkeeper_scale * smooth),
            )
            pose[trail_key] = (
                trail_x - self.goalkeeper_dive_sign * 0.18 * self.goalkeeper_scale * smooth,
                trail_z + 0.10 * self.goalkeeper_scale * flight,
            )
        # Use the same bounded skeleton for drawing AND collision volumes.
        # A save may rotate/extend an arm, never stretch it towards the ball.
        for side in ('l', 'r'):
            shoulder = pose['shoulder_' + side]
            hand = pose['hand_' + side]
            dx, dz = hand[0] - shoulder[0], hand[1] - shoulder[1]
            distance = max(1e-9, math.hypot(dx, dz))
            length = 0.68 * self.goalkeeper_scale
            pose['hand_' + side] = (shoulder[0] + dx / distance * length,
                                     shoulder[1] + dz / distance * length)
        return pose


    def _goalkeeper_world_pose(
        self,
        flat_pose: Optional[dict[str, tuple[float, float]]] = None,
    ) -> dict[str, tuple[float, float, float]]:
        """Roda o plano do corpo para o GR ficar sempre virado para a bola."""
        if flat_pose is None:
            flat_pose = self._goalkeeper_pose()


        target_x = self.ball.x if self.ball.active else self.shot_origin_x
        target_y = self.ball.y if self.ball.active else self.shot_origin_y
        facing_x = target_x - self.goalkeeper_x
        facing_y = target_y - GOALKEEPER_Y
        facing_size = max(1e-6, math.hypot(facing_x, facing_y))
        facing_x /= facing_size
        facing_y /= facing_size
        # O tronco acompanha a bola, mas não roda os membros quase 90 graus
        # em remates de ângulo fechado. Esse excesso fazia os mergulhos
        # cruzados parecerem uma cambalhota em profundidade.
        yaw = clamp(
            math.atan2(facing_x, max(0.08, facing_y)),
            math.radians(-52.0),
            math.radians(52.0),
        )
        # Eixo dos ombros, perpendicular à direção da bola.
        side_x, side_y = math.cos(yaw), -math.sin(yaw)


        world_pose: dict[str, tuple[float, float, float]] = {}
        for key, point in flat_pose.items():
            lateral = point[0] - self.goalkeeper_x
            world_pose[key] = (
                self.goalkeeper_x + side_x * lateral,
                GOALKEEPER_Y + side_y * lateral,
                max(0.02, point[1]),
            )
        if self.goalkeeper_holding:
            # Pitch the body forward around the ankles, onto the secured ball.
            t = clamp((self.goalkeeper_catch_age - 0.12) / 0.65, 0.0, 1.0)
            pitch = (t * t * (3 - 2 * t)) * math.radians(80)
            for key, (px, py, pz) in world_pose.items():
                world_pose[key] = (px, py + pz * math.sin(pitch),
                                   max(0.10, pz * math.cos(pitch)))
            chest = tuple((a+b)/2 for a,b in zip(world_pose['shoulder_l'], world_pose['shoulder_r']))
            for key, side in (('hand_l', -1), ('hand_r', 1)):
                world_pose[key] = (chest[0] + side * 0.14, chest[1] + 0.18, chest[2] - 0.08)
        return world_pose

    def _attach_held_ball(self) -> None:
        pose = self._goalkeeper_world_pose()
        left, right = pose['hand_l'], pose['hand_r']
        self.ball.x, self.ball.y, self.ball.z = tuple((a+b)/2 for a,b in zip(left, right))
        self.ball.z = max(self.ball.radius, self.ball.z)
        self.ball.vx = self.ball.vy = self.ball.vz = 0.0

    def _collide_net(
        self,
        old_x: Optional[float] = None,
        old_y: Optional[float] = None,
        old_z: Optional[float] = None,
    ) -> None:
        self._net_impact_velocity=(self.ball.vx,self.ball.vy,self.ball.vz)
        if self.goal_net_style.structure=="box":
            from goal_nets import collide_box
            collide_box(self,old_x,old_y,old_z);return
        ball = self.ball
        hw = self.goal_half_width
        impact_speed = max(1.0, ball.speed)


        # Fast shots can travel farther than the ball's diameter in one
        # physics step. Sweep the travelled segment in short intervals and
        # stop at the first contact with the sloping veil, instead of testing
        # only the final position and allowing the ball to tunnel through.
        if old_x is not None and old_y is not None and old_z is not None:
            travel = length3(
                ball.x - old_x,
                ball.y - old_y,
                ball.z - old_z,
            )
            sweep_steps = max(1, math.ceil(travel / (ball.radius * 0.55)))
            previous_gap: Optional[float] = None
            previous_valid = False
            for sweep_index in range(sweep_steps + 1):
                amount = sweep_index / sweep_steps
                sample_x = old_x + (ball.x - old_x) * amount
                sample_y = old_y + (ball.y - old_y) * amount
                sample_z = old_z + (ball.z - old_z) * amount
                valid = (
                    -self.veil_touch_depth <= sample_y <= -VEIL_TOP_DEPTH
                    and abs(sample_x) <= hw + ball.radius
                )
                if valid:
                    slope_run = self.veil_touch_depth - VEIL_TOP_DEPTH
                    slope_amount = clamp(
                        (-sample_y - VEIL_TOP_DEPTH) / slope_run,
                        0.0,
                        1.0,
                    )
                    derivative = (
                        self.goal_height
                        + VEIL_SAG
                        * math.pi
                        * math.cos(math.pi * slope_amount)
                    ) / slope_run
                    normal_size = math.sqrt(derivative * derivative + 1.0)
                    gap = (
                        sample_z - self._veil_height_at_y(sample_y)
                    ) / normal_size + ball.radius
                    approach = (
                        ball.vy * (-derivative / normal_size)
                        + ball.vz * (1.0 / normal_size)
                    )
                    if (
                        previous_valid
                        and previous_gap is not None
                        and previous_gap < 0.0 <= gap
                        and approach > 0.0
                    ):
                        ball.x = sample_x
                        ball.y = sample_y
                        ball.z = sample_z + 0.002
                        break
                    previous_gap = gap
                else:
                    previous_gap = None
                previous_valid = valid


        # Primeiro existe um pequeno teto horizontal, sustentado pelos ferros
        # dos cantos. Só depois desse recuo começa a queda inclinada do véu.
        within_width = abs(ball.x) <= hw + ball.radius
        if (
            -VEIL_TOP_DEPTH <= ball.y <= 0.0
            and within_width
            and ball.z >= self.goal_height - ball.radius
            and ball.vz > 0.0
        ):
            ball.z = self.goal_height - ball.radius
            ball.vz = -abs(ball.vz) * 0.20
            ball.vx *= 0.64
            ball.vy *= 0.64
            path_v = self._veil_amount_at_y(ball.y)
            self._add_ripple(
                "back",
                (ball.x + hw) / self.goal_width,
                path_v,
                impact_speed,
            )


        if (
            -self.veil_touch_depth <= ball.y <= -VEIL_TOP_DEPTH
            and within_width
        ):
            slope_run = self.veil_touch_depth - VEIL_TOP_DEPTH
            slope_amount = clamp(
                (-ball.y - VEIL_TOP_DEPTH) / slope_run, 0.0, 1.0
            )
            profile_z = self._veil_height_at_y(ball.y)
            derivative = (
                self.goal_height
                + VEIL_SAG * math.pi * math.cos(math.pi * slope_amount)
            ) / slope_run
            normal_size = math.sqrt(derivative * derivative + 1.0)
            normal_y = -derivative / normal_size
            normal_z = 1.0 / normal_size
            signed_distance = (ball.z - profile_z) / normal_size
            approach = ball.vy * normal_y + ball.vz * normal_z
            if signed_distance > -ball.radius and approach > 0.0:
                correction = signed_distance + ball.radius + 0.002
                ball.y -= normal_y * correction
                ball.z -= normal_z * correction
                ball.vy -= 1.22 * approach * normal_y
                ball.vz -= 1.22 * approach * normal_z
                ball.vx *= 0.62
                ball.vy *= 0.58
                ball.vz *= 0.58
                self._add_ripple(
                    "back",
                    (ball.x + hw) / self.goal_width,
                    self._veil_amount_at_y(ball.y),
                    impact_speed,
                )


        # As laterais seguem o perfil poste–ferro curto–queda do véu.
        veil_height = self._veil_height_at_y(ball.y)
        within_side = (
            -self.goal_net_depth <= ball.y <= 0.0
            and 0.0 <= ball.z <= veil_height + ball.radius
        )
        if within_side and ball.x <= -hw + ball.radius and ball.vx < 0.0:
            ball.x = -hw + ball.radius
            # A malha ampara o impacto, deixa a bola cair e encaminha-a para
            # o centro/fundo da baliza em vez de a fazer ressaltar para fora.
            ball.vx = clamp(abs(ball.vx) * 0.11, 0.38, 1.45)
            ball.vy = min(ball.vy * 0.30, -0.42)
            ball.vz = min(ball.vz * 0.16, -0.58)
            self._add_ripple(
                "left",
                self._veil_amount_at_y(ball.y),
                ball.z / self.goal_height,
                impact_speed,
            )
        elif within_side and ball.x >= hw - ball.radius and ball.vx > 0.0:
            ball.x = hw - ball.radius
            ball.vx = -clamp(abs(ball.vx) * 0.11, 0.38, 1.45)
            ball.vy = min(ball.vy * 0.30, -0.42)
            ball.vz = min(ball.vz * 0.16, -0.58)
            self._add_ripple(
                "right",
                self._veil_amount_at_y(ball.y),
                ball.z / self.goal_height,
                impact_speed,
            )


    def _add_ripple(self, surface: str, u: float, v: float, speed: float) -> None:
        if self.ball.net_cooldown > 0.0:
            return
        self.ball.net_cooldown = 0.075
        # O véu principal cede mais; as laterais acompanham a deformação.
        max_radii = 8.8 if surface == "back" else 6.3
        gain = 0.074 if surface == "back" else 0.075
        amplitude = min(max_radii * BALL_RADIUS, speed * gain)
        self.ripples.append(
            NetRipple(surface, clamp(u, 0.0, 1.0), clamp(v, 0.0, 1.0), amplitude)
        )
        from net_presentation import impact
        impact(self,surface,(self.ball.x,self.ball.y,self.ball.z),
               getattr(self,'_net_impact_velocity',(self.ball.vx,self.ball.vy,self.ball.vz)))


    # ------------------------------------------------------------------
    # Resultados e reinício
    # ------------------------------------------------------------------
    def _register_goal(self,entry=None,remaining=0.) -> None:
        if self.outcome_registered:
            return
        self.outcome_registered = True
        self.goals += 1
        self.result_text = "GOAL!"
        from net_presentation import start as start_net_flight
        start_net_flight(self,entry,remaining)
        self.result_color = (0.25, 1.0, 0.50, 1.0)
        if self.shot_context == "match":
            self._record_player_match_goal()
            self._play_goal_crowd_sound()


    def _register_save(self) -> None:
        if self.outcome_registered:
            return
        self.outcome_registered = True
        self.saves += 1
        self.result_text = "SAVED!"
        self.result_color = (0.25, 0.78, 1.0, 1.0)


    def _register_non_goal(self) -> None:
        """Distingue uma defesa confirmada de um remate sem toque do GR."""
        if self.ball.goalkeeper_touched:
            self._register_save()
        else:
            self._register_miss("MISS!")


    def _register_miss(self, text: str) -> None:
        if self.outcome_registered:
            return
        self.outcome_registered = True
        self.misses += 1
        self.result_text = text
        self.result_color = (1.0, 0.36, 0.28, 1.0)


    def _expire_shot(self) -> None:
        if self.state != self.STATE_AIMING or self.outcome_registered:
            return
        self.attempts += 1
        self.ball.active = False
        self._register_miss("TOO LATE!")
        self.state = self.STATE_RESULT
        self.state_age = 0.0


    def _prepare_next_shot(self) -> None:
        from heading_animation import reset as reset_heading
        reset_heading(self)
        if getattr(self,'goal_celebration',None) is not None:
            self._crowd_celebrate_until=min(self._crowd_celebrate_until,self.elapsed+1.)
        self.goal_celebration=None
        self.current_opportunity=None;self.buildup_actors=[];self.buildup_blocker=None;self.onside_defender=None;self.frozen_scene_time=None;self._pressure=None
        self.goalkeeper_holding = False
        self.goalkeeper_catch_age = 0.0
        self.goalkeeper_tip_age = -1.0
        self.goalkeeper_tip_contact = None
        self._randomize_aim_pattern()
        self._choose_shot_origin()
        self.ripples.clear()
        from net_presentation import reset as reset_net
        reset_net(self)
        self.state = self.STATE_AIMING
        self.state_age = 0.0
        self.result_text = ""
        self.outcome_registered = False
        self._match_shot_goal_counted = False
        self.auto_aim = True
        self.goalkeeper_dive_progress = 0.0
        self.goalkeeper_dive_amount = 0.0
        self.goalkeeper_is_diving = False
        self.goalkeeper_should_dive = False
        self.goalkeeper_high_reach = 0.0
        self.goalkeeper_low_reach = 0.0
        self.goalkeeper_save_height = None
        self.goalkeeper_save_x = None
        self.goalkeeper_dive_age = 0.0
        self.goalkeeper_tip_age = -1.0
        self.goalkeeper_tip_contact = None
        self.goalkeeper_vx = 0.0
        if self.shot_context=='training':
            from training_opportunities import prepare
            prepare(self)


    def reset_statistics(self) -> None:
        self.attempts = self.goals = self.saves = self.misses = 0
        self._prepare_next_shot()


    # ------------------------------------------------------------------
    # Controlos
    # ------------------------------------------------------------------
    @localized_call
    def _request_new_game(self):
        if self.view != "start" or self._new_game_popup is not None:
            return
        if not self.career.save_path.exists():
            self._start_new_career()
            return
        from menu_ui import CareerStartDialog
        popup=CareerStartDialog(self)
        popup.bind(on_dismiss=lambda *_:self._menu_popup_closed('_new_game_popup'))
        self._new_game_popup=popup
        self.ads.entry_visible(False)
        popup.open()

    def _menu_popup_closed(self,attribute):
        setattr(self,attribute,None)
        if self.view=='start' and self._menu is not None:
            self._menu.body._fit()

    def _start_new_career(self):
        if self.view != "start":
            return
        if not self.career.backup_before_new_game():
            if self._new_game_popup is not None:
                self._new_game_popup.dismiss()
            self.draw()
            return
        self.view = 'profile'
        if self._new_game_popup is not None:
            self._new_game_popup.dismiss()
        self.career = self._make_career(self._career_mode)
        if self._world_available:
            self.ads.entry_visible(False)
            self.ads = create_ad_breaks(android=False)
        self._career_started = False
        self.training_completed = False
        self.training_goals = 0
        self.match_finished = False
        self.awaiting_chance = False
        self._profile_return = "offers"
        self._player_draft = None
        self.view = "profile"
        self.draw()

    def _load_career(self):
        if self.view != "start":
            return
        if self.career.load():
            self.usage.record('careers_loaded')
            self._career_started = True
            self.ads.start()
            self.view = "hub"
        elif self.career._locked_world_career is not None:
            self.view = 'upgrade'
        else:
            self.usage.record('load_failures')
            self.career.message = 'Unable to load this career. Your previous save has been preserved.'
        self.draw()

    @localized_call
    def _request_exit(self):
        if self.view=='data_notice':self._reject_notice();return
        if self._exit_popup is not None or self.view not in ("hub", "offers", "start", "agent"):
            return
        content = BoxLayout(orientation="vertical", spacing=dp(12), padding=dp(12))
        message = 'Your career will be saved before you exit.'
        if self.view in ("match", "shot"):
            message += ' The current match will need to be replayed. A started training session remains used.'
        from kivy.uix.scrollview import ScrollView
        message_scroll = ScrollView(do_scroll_x=False)
        message_scroll.add_widget(FlowLabel(text=message))
        content.add_widget(message_scroll)
        buttons = BoxLayout(spacing=dp(12), size_hint_y=None, height=dp(56))
        popup = Popup(title='Exit Scorer?', content=content,
                      size_hint=(0.9, None), height=min(Window.height - dp(16), dp(280)),
                      auto_dismiss=False)
        buttons.bind(minimum_height=buttons.setter("height"))
        buttons.add_widget(TouchButton('CONTINUE', popup.dismiss))
        buttons.add_widget(TouchButton('SAVE AND EXIT', self._confirm_exit, accent=True))
        content.add_widget(buttons)
        popup.bind(on_dismiss=lambda *_:self._menu_popup_closed('_exit_popup'))
        self._exit_popup = popup
        self.ads.entry_visible(False)
        popup.open()

    def _confirm_exit(self):
        if self.career.save() is False:
            self.usage.record('save_failures')
            if self._exit_popup is not None:
                self._exit_popup.dismiss()
            self.draw()
            return
        # Record before stop so the explicit Exit flush includes the end event.
        self.usage.end_session()
        self.usage.flush_async()
        app = App.get_running_app()
        if app is not None:
            app.stop()

    def _on_key_down(self, _window, key, _scancode, codepoint, _modifiers):
        if getattr(self,'_update_gate',None) is not None and self._update_gate.locked:return True
        if self._context_help is not None:
            if key==27:self._context_help.dismiss()
            return True
        if key==27 and getattr(self,'_standings_picker',None) is not None:
            self._standings_picker.dismiss();return True
        if self.view in ('splash','data_notice'):
            if self.view=='data_notice' and key==27:self._request_exit()
            return True
        if key==27 and getattr(self,'_training_focus_popup',None) is not None:
            self._training_focus_popup.dismiss();return True
        if self.view=='trophy':return True
        if key==27 and self.view=='title_coach':return True
        if key==27 and self.view=='development':
            self._activate_ui('development_back');return True
        if key==27 and self.view=='newspaper':
            self._activate_ui('post_match_continue');return True
        if key==27 and self.view=='contract_meeting':
            self._activate_ui('contract_back');self.draw();return True
        if key==27 and self.view=='coach' and (self.career.coach_meeting_required or self.career.post_match_stage):return True
        if key==27 and self.view=='match' and self.match_finished:
            self._activate_ui('match_continue');return True
        if key == 27 and self.view=='editor':
            self.view='world';self.draw();return True
        if key == 27:  # ESC
            if self.view not in ("hub", "offers", "start", "agent") and self.career.club_name:
                self.view = "hub"
                return True
            self._request_exit()
            return True
        if key == 32:  # ESPAÇO
            if self.view == "shot":
                self.shoot()
            return True
        if codepoint and codepoint.lower() == "r":
            if self.state==self.STATE_BUILDUP:return True
            self.reset_statistics()
            return True
        if self.view=='shot' and getattr(self,'_header_pending',None)is not None:return True
        if codepoint and codepoint.lower() == "c":
            self.auto_aim = True
            return True


        if self.view != "shot" or self.state != self.STATE_AIMING:
            return False


        if self.shot_context=='match' and key in (276,97,275,100,273,119,274,115):return True
        step_x, step_z = 0.16, 0.10
        movement = False
        if key in (276, 97):  # esquerda / A
            self.aim_x -= step_x
            movement = True
        elif key in (275, 100):  # direita / D
            self.aim_x += step_x
            movement = True
        elif key in (273, 119):  # cima / W
            self.aim_z += step_z
            movement = True
        elif key in (274, 115):  # baixo / S
            self.aim_z -= step_z
            movement = True


        if movement:
            self.auto_aim = False
            self.aim_x = clamp(self.aim_x, -self.goal_half_width + 0.16, self.goal_half_width - 0.16)
            self.aim_z = clamp(self.aim_z, 0.18, self.goal_height - 0.10)
            return True
        return False


    def on_touch_down(self, touch):
        if getattr(self,'_update_gate',None) is not None and self._update_gate.locked:return True
        if self._context_help is not None or self._exit_popup is not None:return True
        # Handle the first delivered touch at the root, even before the splash
        # widget has completed its initial Kivy layout.
        if self.view=="splash" and not getattr(touch,'is_mouse_scrolling',False):
            self._activate_ui('splash_continue');self.draw();return True
        if self.view=='shot' and (self.state==self.STATE_RESULT or (self.outcome_registered and self.result_text)):
            self._advance_after_shot();self.draw();return True
        if self.view=='trophy' and getattr(self,'_title_button',None) is not None:
            return super().on_touch_down(touch)
        if self._menu is not None or self._match_notice is not None:
            super().on_touch_down(touch)
            return True
        for x, y, width, height, action, value in reversed(self.ui_buttons):
            if x <= touch.x <= x + width and y <= touch.y <= y + height:
                self._activate_ui(action, value)
                return True


        if self.view == "match" and self.awaiting_chance:
            self._begin_pending_chance()
            return True


        if self.view != "shot":
            return True


        if self.state != self.STATE_AIMING:
            return True


        if getattr(self,'_header_pending',None)is not None:return True
        world_x, world_z = self.unproject_goal(touch.x, touch.y)
        inside_goal = (
            -self.goal_half_width <= world_x <= self.goal_half_width
            and 0.0 <= world_z <= self.goal_height
        )
        if inside_goal and self.shot_context!='match':
            self.shoot(world_x, world_z)
        else:
            self.shoot()
        return True


    def _reject_notice(self):
        self.usage.reject_notice()
        app=App.get_running_app()
        if app is not None:app.stop()

    def _request_record_sharing(self):
        from online_safety import TERMS_TEXT,SAFETY_TEXT
        from kivy.uix.scrollview import ScrollView
        if self._records_popup is not None:return
        content=BoxLayout(orientation='vertical',spacing=dp(8),padding=dp(8))
        scroll=ScrollView(do_scroll_x=False);text=FlowLabel(text=self.i18n.tr(SAFETY_TEXT)+'\n\n'+self.i18n.tr(TERMS_TEXT),localize=False);scroll.add_widget(text);content.add_widget(scroll)
        buttons=BoxLayout(size_hint_y=None,height=dp(48),spacing=dp(8))
        popup=Popup(title='Community rules and public sharing',content=content,size_hint=(.95,.9),auto_dismiss=False)
        buttons.add_widget(TouchButton('CANCEL',popup.dismiss))
        buttons.add_widget(TouchButton('ACCEPT & SHARE',lambda:self._activate_ui('leaderboard_confirm_join'),accent=True))
        content.add_widget(buttons);popup.bind(on_dismiss=lambda *_:setattr(self,'_records_popup',None))
        self._records_popup=popup;popup.open()

    def _career_document_message(self,text):
        self._safety_notice=text;self.draw()

    def _preview_career_import(self,text):
        from career_transfer import validated_import
        try:candidate=validated_import(self.career,text)
        except ValueError:self._career_document_message('Invalid or incompatible career document.');return
        self._career_import_pending=text
        from kivy.uix.scrollview import ScrollView
        content=BoxLayout(orientation='vertical',spacing=dp(8),padding=dp(8))
        scroll=ScrollView(do_scroll_x=False);message=FlowLabel(text=self.i18n.tr('Replace this career? A local backup is kept. Credentials and public sharing are not imported.'))
        scroll.add_widget(message);content.add_widget(scroll)
        content.add_widget(FlowLabel(text=candidate.player_name+' · '+candidate.club_name,localize=False))
        popup=Popup(title='Import career?',content=content,size_hint=(.95,.9),auto_dismiss=False)
        buttons=BoxLayout(size_hint_y=None,height=dp(48));content.add_widget(buttons)
        def close(*_):self._career_import_pending=None
        def confirm():
            from career_transfer import import_career
            try:
                import_career(self.career,self._career_import_pending);self._career_started=True
                popup.dismiss();self._safety_notice='Career imported. Use Load Game to continue.'
            except (ValueError,OSError):self._safety_notice='Could not import career. Your current career is unchanged.'
            self.draw()
        buttons.add_widget(TouchButton('CANCEL',popup.dismiss));buttons.add_widget(TouchButton('IMPORT CAREER',confirm,accent=True))
        popup.bind(on_dismiss=close);popup.open()

    @localized_call
    def _activate_ui(self, action: str, value: object = None) -> None:
        if getattr(self,'_update_gate',None) is not None and self._update_gate.locked:return
        import time
        if action in ('leaderboard','leaderboard_refresh','leaderboard_division'):
            division=int(value) if action=='leaderboard_division' else getattr(self.leaderboard,'division',1)
            if self.leaderboard.busy:return
            if action=='leaderboard' and not self.leaderboard.has_division_preference:
                report=getattr(self.career,'season_review',None) or {}
                records=report.get('public_records',[]) if report.get('share_choice')=='queued' else []
                if records:division=records[-1]['division']
            self.view='leaderboard';self.leaderboard.entries=[]
            self.leaderboard.refresh_division(division,lambda:Clock.schedule_once(lambda _:self.draw(),0));self.draw();return
        if action in ('leaderboard_join','leaderboard_confirm_join','leaderboard_category'):return
        if action=='leaderboard_leave':
            self.leaderboard.withdraw_all(lambda:Clock.schedule_once(lambda _:self.draw(),0));self.draw();return
        if action=='feedback' and self.view in ('hub','start'):
            from feedback import compose,unavailable
            compose(lambda:unavailable(self));return
        if action=='lifestyle' and self.view in ('hub','shopping','possessions','collection'):self.view='lifestyle';return
        if action in ('shopping','possessions') and self.view=='lifestyle':self.view=action;return
        if action=='collection' and self.view=='possessions':self.view='collection';return
        if action=='possessions' and self.view=='collection':self.view='possessions';return
        if action=='private_complete' and self.view=='private_coach':
            old=self.career.life['private_meeting'];self.career.life['private_meeting']=''
            if self.career.save() is False:self.career.life['private_meeting']=old;return
            self.view='hub';return
        if action in ('play','training','coach'):
            from title_events import view as title_view
            if title_view(self.career):self.view=title_view(self.career);self.draw();return
        if action=='title_continue' and self.view=='trophy':
            from title_events import to_coach
            if to_coach(self.career):self.view='title_coach'
            self.draw();return
        if action=='title_coach_complete' and self.view=='title_coach':
            from title_events import finish,view as title_view,needs_focus
            pick=getattr(self,'_coach_focus_pick',None)
            focus=pick[1] if pick and pick[0]==self.career.coach_key else None
            if finish(self.career,focus):self.view=title_view(self.career) or ('newspaper' if self.career.post_match_stage=='newspaper' else 'hub')
            self.draw();return
        if action=='standings' and self.career.world_unlocked and self.career.club:
            self.career._ensure_competitions()
            self.view = 'standings'
            self.draw()
            picker = getattr(getattr(self._menu, 'body', None), 'choose', None)
            if picker is not None:
                picker()
            return
        if action=='help':
            if self._context_help is None:
                from contextual_help import ContextHelp
                self._context_help=ContextHelp(self);self._context_help.open()
            return
        if action=='help_back' and self._context_help is not None:
            self._context_help.dismiss();return
        if action=='club' and self.view=='hub':
            if self.career.club:self.view='club'
            return
        if action=='competitions' and self.career.world_unlocked and self.career.club:
            self.career._ensure_competitions();self.view='competitions';self.draw();return
        if action=='competition_open' and self.career.world_unlocked and self.career.world_competitions is not None and value in self.career.world_competitions.tournaments:
            self.competition_key=value;self.competition_group=0;self.competition_page=0;self.competition_tab='fixtures';self.view='competition';self.draw();return
        if action=='competition_list_page' and self.view=='competitions':
            count=len(self.career.world_competitions.tournaments)
            self.competition_list_page=max(0,min((count-1)//10,self.competition_list_page+int(value)));self.draw();return
        if action=='competition_page' and self.view=='competition':
            cup=self.career.world_competitions.tournaments[self.competition_key]
            self.competition_page=max(0,min((len(cup.fixtures)-1)//12,self.competition_page+int(value)));self.draw();return
        if action=='competition_tab' and self.view=='competition' and value in ('table','fixtures'):
            self.competition_tab=value;self.draw();return
        if action=='competition_group' and self.view=='competition':
            cup=self.career.world_competitions.tournaments[self.competition_key]
            if cup.groups:self.competition_group=(self.competition_group+int(value))%len(cup.groups)
            self.draw();return
        if action=='coach_trust' and self.view in ('hub','coach'):
            self._development_return=self.view;self.view='development';return
        if action=='development_back' and self.view=='development':
            self.view=getattr(self,'_development_return','hub');return
        if action=='coach_focus' and self.view in ('coach','title_coach') and self.career.coach_meeting_required:
            if value in self.career.coach_focus_options():self._coach_focus_pick=(self.career.coach_key,value)
            return
        if action=='competitions_back' and self.view in ('competitions','competition'):
            self.view='competitions' if self.view=='competition' else 'world';self.draw();return
        if action=='notice_exit' and self.view=='data_notice':self._reject_notice();return
        if action=='notice_continue' and self.view=='data_notice':
            try:
                # Agreement explicitly enables aggregate counters, as disclosed.
                # Persist the choice before allowing delivery or entering play.
                if not self.usage.set_enabled(True):
                    self._safety_notice=self.usage.last_error
                    self.draw();return
                self.family.acknowledge();self.usage.delivery_ready=True
                self.usage.begin_session();self.usage.flush_async();self.view='start'
            except OSError:self._safety_notice='Unable to save settings. Please try again.'
            self.draw();return
        if action in ('enable_usage_stats','disable_usage_stats') and self.view=='privacy':
            if action=='enable_usage_stats':
                if not self.family.configured:
                    self._safety_return='privacy';self.view='family'
                    self._safety_notice='An adult must configure a PIN first.'
                    self.draw();return
                try:unlocked=self.family.unlock(self._safety_draft.get('analytics_pin',''))
                except OSError:unlocked=False
                if not unlocked:
                    self._safety_notice='Check the adult PIN. After three failed attempts wait five minutes.'
                    self.draw();return
            ok=self.usage.set_enabled(action=='enable_usage_stats')
            self._safety_draft.pop('analytics_pin',None)
            self._safety_notice='' if ok else self.usage.last_error
            if ok and self.usage.enabled:self.usage.flush_async()
            self.draw();return
        if action=='family_controls' and self.view in ('privacy','leaderboard'):
            self._safety_return=self.view;self.view='family';self._safety_notice='';self.draw();return
        if action=='safety_back' and self.view in ('family','record_safety'):
            self._safety_draft={};self.view=self._safety_return;self.draw();return
        if action in ('adult_setup','adult_unlock','adult_disable') and self.view=='family':
            f=self._safety_draft;ok=False
            try:
                if action=='adult_setup':ok=self.family.configure(f.get('birth',''),f.get('pin',''),f.get('confirm',''))
                elif action=='adult_unlock':ok=self.family.set_social(True,f.get('pin',''))
                else:ok=self.family.set_social(False,f.get('pin',''))
                if ok:
                    self._safety_draft={};self._adult_unlocked_until=time.monotonic()+60 if self.family.social else 0
                    if not self.family.social:
                        self.leaderboard.enabled=False;self.leaderboard.pending_withdrawal=True;self.leaderboard.save()
                        self.leaderboard.entries=[];self.leaderboard.sync(self.career,edition.is_world(),withdraw=True)
                    self._safety_notice='Public features enabled.' if self.family.social else 'Public features locked. Record removal is queued.'
                else:self._safety_notice='Check the adult details or PIN. After three failed PINs wait five minutes.'
            except OSError:self._safety_notice='Unable to save settings. Please try again.'
            self.draw();return
        if action=='record_safety' and self.view in ('leaderboard','privacy'):
            self._safety_return=self.view;self._safety_notice='';self.view='record_safety';self.draw();return
        if action in ('record_report','record_block','record_unblock_all') and self.view=='record_safety':
            if action=='record_unblock_all':
                self.leaderboard.blocked.clear();self.leaderboard.save();self._safety_notice='Blocked names cleared. Refresh the leaderboard.'
            else:
                try:
                    number=int(self._safety_draft.get('position',''));entry=self.leaderboard.entries[number-1]
                    if not 1<=number<=len(self.leaderboard.entries):raise ValueError()
                    publisher=entry['publisher']
                    if action=='record_block':
                        self.leaderboard.block(publisher);self._safety_notice='Publisher blocked on this device.'
                    else:
                        self.leaderboard.report(publisher,str(value),lambda:Clock.schedule_once(lambda _:self.draw(),0));self._safety_notice='Sending report. Check the status below.'
                except (ValueError,IndexError,KeyError):self._safety_notice='Choose a valid leaderboard position.'
            self.draw();return
        if action in ('career_export','career_import') and self.view=='privacy':
            from career_documents import CareerDocuments
            if self._career_documents is None:self._career_documents=CareerDocuments(self._preview_career_import,self._career_document_message)
            try:
                from career_transfer import export_career
                text=export_career(self.career) if action=='career_export' else None
                self._career_documents.pick(text)
            except (ValueError,OSError):self._safety_notice='No saved career to export.'
            self.draw();return
        if action == "splash_continue" and self.view == "splash":
            self.usage.begin_session()
            self.usage.flush_async()
            self.view = 'data_notice' if getattr(self.usage,'notice_required',False) else 'start'
        elif action == "select_mode" and self.view in ("start", "hub", "upgrade"):
            self._select_career_mode(str(value))
        elif action == "new_game" and self.view == "start":
            self._request_new_game()
        elif action == "load_game":
            self._load_career()
        elif action == "profile" and self.view == "hub":
            self._profile_return = "hub"
            self.view = "profile"
        elif action == "save_profile" and self.view == "profile":
            self._profile_name_draft=None
            try:
                if edition.is_world() and self._profile_return == 'offers':
                    draft = value if isinstance(value, dict) else dict(self._player_draft or {
                        'nationality': self.career.nationality, 'country': self.career.current_league.country}, name=value)
                    if self.career.configure_new_player(draft.get('name'), draft.get('nationality'), draft.get('country')):
                        self.career.life['favourite']=draft.get('favourite','')
                        self._player_draft = None
                        self.view = 'offers'
                elif self.career.set_player_name(value):
                    self.view = self._profile_return
            except ValueError as error:
                self.career.message = str(error) if any(word in str(error) for word in ("scorer", "country", "nationality", "World")) else 'Enter a name with at least 2 characters.'
        elif action == "cancel_profile" and self.view == "profile":
            self._profile_name_draft=None
            self.view = "hub" if self._profile_return == "hub" else "start"
        elif action == "exit":
            self._request_exit()
        elif action == "accept_offer":
            from contract_negotiation import open_meeting
            row=open_meeting(self.career,str(value),self.career.league_key,True)
            if row:self._contract_uid=row['club_uid'];self.view='contract_meeting'
        elif action=='contract_renew':
            from contract_negotiation import open_meeting
            if self.career.club:
                row=open_meeting(self.career,self.career.club.name,self.career.league_key)
                if row:self._contract_uid=row['club_uid'];self.view='contract_meeting'
        elif action in ('contract_change','contract_propose','contract_sign','contract_back') and self.view=='contract_meeting':
            from contract_negotiation import current,change,propose,sign
            uid=getattr(self,'_contract_uid','');row=current(self.career,uid)
            if action=='contract_back':self.view='offers' if not self.career.club_name and not self.career.free_agent else 'agent'
            elif action=='contract_change':change(self.career,uid,str(value))
            elif action=='contract_propose':propose(self.career,uid)
            elif row:
                first=row['starting']
                if sign(self.career,uid):
                    if first:self.usage.record('new_careers')
                    self._career_started=True;self.ads.start();self.view='hub'
        elif action in ('hub','post_match_continue'):
            from title_events import view as title_view
            if title_view(self.career):self.view=title_view(self.career);return
            if self.view=='newspaper' and self.career.post_match_stage=='newspaper':
                if self.career.world_unlocked:
                    self.career.next_match()
                self.career.post_match_stage='coach' if self.career.coach_meeting_required else ''
                if self.career.save() is False:
                    self.career.post_match_stage='newspaper';return
            from match_preparation import national_camp
            self.view = ('private_coach' if self.career.life['private_meeting'] and not national_camp(self.career)
                         else 'coach' if self.career.coach_meeting_required else 'hub')
        elif action == "play":
            self.start_career_match()
        elif action == 'newspaper':
            self.view='newspaper'
        elif action == 'coach':
            self.view = 'coach' if self.career.coach_meeting_required else 'hub'
        elif action == 'coach_complete' and self.view == 'coach':
            pick=getattr(self,'_coach_focus_pick',None)
            if pick and pick[0]==self.career.coach_key and pick[1] in self.career.coach_focus_options():
                if self.career.attend_coach_meeting(pick[1]):self.view='hub'
        elif action == "training":
            from injuries import active
            if active(self.career):self.view="hub";return
            if self.career.coach_meeting_required:
                self.career.message=COACH_REQUIRED;self.view='coach';return
            self.ads.prepare_reward()
            self.training_completed = False
            self.training_summary = ""
            self.view = "training"
        elif action == "morale_ad" and self.view == 'training':
            if self.career.morale_ad_available:
                if not self.ads.show_reward(self.career.morale_ad_context()):
                    self.career.message = 'Reward ad not ready. You can keep training and try again later.'
        elif action == "training_start":
            self.start_training()
        elif action == "standings":
            self.table_page = 0
            self.view = "standings"
        elif action == "scorers":
            self.view = "scorers"
        elif action == "calendar":
            self.view = "calendar"
        elif action == "agent":
            if not self.career.transfer_window_open:return
            if not self.career.agent_offers:
                self.career.generate_agent_offers()
            self.view = "agent"
        elif action == "agent_refresh":
            if not self.career.transfer_window_open:return
            self.career.generate_agent_offers()
        elif action == "transfer" and isinstance(value, tuple):
            club_name, league_key = value
            from contract_negotiation import open_meeting
            row=open_meeting(self.career,str(club_name),str(league_key))
            if row:self._contract_uid=row['club_uid'];self.view='contract_meeting'
        elif action == "world":
            if self.career.world_unlocked:
                self.view = "world"
            else:
                self.career.message = 'Scorer World will be a separate app. This edition has one division.'
                self.view = "hub"
        elif action == "editor":
            if self.career.world_unlocked:
                self.editor_key = self.career.league_key
                self.editor_club_index = next((i for i,c in enumerate(self.career.current_league.clubs) if c.name == self.career.club_name), 0)
                self.view = "editor"
        elif action == "table_prev":
            self.table_page = max(0, self.table_page - 1)
        elif action == "table_next":
            rows = len(self.career.current_league.clubs)
            self.table_page = min(max(0, (rows - 1) // 11), self.table_page + 1)
        elif action == "world_prev":
            self.world_page = max(0, self.world_page - 1)
        elif action == "world_next":
            pages = max(0, (len(EUROPE_COUNTRIES) - 1) // 9)
            self.world_page = min(pages, self.world_page + 1)
        elif action == 'start_country' and self.career.world_unlocked and not self.career.club_name and self.view == 'offers':
            self.career.choose_start_country(str(value))
        elif action == 'language' and edition.is_world() and self.view in ('start','hub','help'):
            self._language_return=self.view
            self.view='language'
        elif action == 'language_back' and self.view=='language':
            self.view=self._language_return
        elif action == 'choose_language' and edition.is_world() and self.view=='language':
            if self.i18n.choose(value):
                self._language_error=''
                self._text_texture_cache.clear()
            else:
                self._language_error='Unable to save language. Please try again.'
        elif action == 'help':
            self.help_origin = self.view if self.view in ('start','hub','offers','agent','contract_meeting') else 'hub'
            self.help_page = 0
            self.view = 'help'
        elif action == 'help_back':
            self.view = self.help_origin
        elif action == 'help_page':
            from world_ui import HELP_PAGES,WORLD_HELP_PAGES
            pages=WORLD_HELP_PAGES if edition.is_world() else HELP_PAGES
            self.help_page=max(0,min(len(pages)-1,self.help_page+int(value)))
        elif action == 'upgrade':
            self.view = 'world' if edition.is_world() else 'upgrade'
        elif action == 'upgrade_back' and self.view == 'upgrade':
            self.view = 'hub' if self._career_started else 'start'
        elif action in ('buy_world', 'restore_world'):
            # Old callbacks cannot buy, unlock or change the product identity.
            self.view = 'world' if edition.is_world() else 'upgrade'
        elif action == 'open_world_listing' and self.view == 'upgrade' and not edition.is_world():
            import release_settings
            from world_promotion import listing_url
            url = listing_url(release_settings)
            if url:
                import webbrowser
                webbrowser.open(url)
        elif action == 'open_privacy_policy' and self.view == 'privacy':
            import release_settings
            if release_settings.PRIVACY_URL:
                try:
                    import webbrowser
                    webbrowser.open(release_settings.PRIVACY_URL)
                except Exception:
                    self.career.message = 'Unable to open the privacy policy. Please try again later.'
        elif action == 'world_country' and self.career.world_unlocked:
            self.world_country = str(value)
            self.career.activate_world_country(self.world_country)
            self.career.save()
            self.view = 'world_country'
        elif action == 'world_league' and self.career.world_unlocked and self.career.is_league_playable(value):
            self.world_league_key = value
            self.view = 'world_league'
        elif action == 'edit_browsed' and self.career.world_unlocked:
            self.editor_key = self.world_league_key
            self.editor_club_index = 0
            self.view = 'editor'
        elif action == 'editor_club' and self.career.world_unlocked and self.view == 'editor':
            self.editor_club_index = (self.editor_club_index + int(value)) % len(self.career.leagues[self.editor_key].clubs)
        elif action == 'names_format' and self.career.world_unlocked and self.view == 'editor':
            self._show_names_format()
        elif action in ('names_import', 'names_export') and self.career.world_unlocked and self.view == 'editor':
            from android_names import NameFiles
            if self._names_picker is None:
                self._names_picker = NameFiles(self._preview_names_json, self._names_message)
            text = json.dumps(self.career.names_template(self.editor_key), ensure_ascii=False, indent=2) if action == 'names_export' else None
            self._names_picker.pick(text)
        elif action == "privacy":
            self._privacy_return = self.view if self.view in ('start','hub','help','data_notice') else 'start'
            self.view = 'privacy'
        elif action == "privacy_back":
            self.view = self._privacy_return
        elif action == "ad_privacy_options" and self.view == 'privacy':
            self.ads.privacy_options()
        elif action == "match_continue" and self.match_finished and self.view == "match":
            from title_events import view as title_view
            self.view = title_view(self.career) or "newspaper"
            self.ads.continue_after_match()


    # ------------------------------------------------------------------
    # Desenho
    # ------------------------------------------------------------------
    @localized_call
    def draw(self) -> None:
        from contract_negotiation import expired
        from match_preparation import national_camp
        schedule_view = self.view in ('hub', 'coach') or self.view == 'training' and self.career.world_unlocked
        if schedule_view and not expired(self.career) and self.career.club and not self.career.free_agent and not self.career.life['retired']:
            self.career.next_match()
        if self.view == 'training' and national_camp(self.career) and self.career.coach_meeting_required:
            self.view = 'coach'
        if self.view=='hub':
            from title_events import view as title_view
            if title_view(self.career):self.view=title_view(self.career)
            elif self.career.post_match_stage:self.view=self.career.post_match_stage
            elif self.career.life['private_meeting'] and not national_camp(self.career):self.view='private_coach'
            elif self.career.coach_meeting_required:self.view='coach'
            else:
                from career_life import retirement_due
                if retirement_due(self.career):
                    from lifestyle_ui import retirement_prompt
                    retirement_prompt(self)
        if (self.career.free_agent or expired(self.career)) and self.view in ('hub','training','shot','coach'):
            from season_review import visible as review_visible
            if not review_visible(self):self.view='agent'
        if self.career.free_agent and self.view in ('hub','training','shot'):
            self.view='agent'
        if getattr(self,'_title_button',None) is not None and self.view!='trophy':
            if self._title_button.parent is self:self.remove_widget(self._title_button)
            self._title_button=None
        if self.view=='trophy':
            from title_presentation import prepare
            prepare(self)
        # Keep touch grabs and the widget tree stable while a notice is visible.
        show_notice = self.view == "match" and (self.match_finished or self.awaiting_chance or self.match_halftime)
        if self._match_notice is not None and self._match_notice.parent is self and not show_notice:
            self.remove_widget(self._match_notice)
        if self.view in MENU_VIEWS:
            if self._game_help is not None and self._game_help.parent is self:self.remove_widget(self._game_help)
            self.ui_buttons.clear()
            if self._menu is None:
                self.canvas.clear()
                self._menu = CareerMenu(self)
                self.add_widget(self._menu)
            self._menu.sync()
            return
        if self._menu is not None:
            self.remove_widget(self._menu)
            self._menu = None
        self.ui_buttons.clear()
        landscape = self.width >= self.height


        self.canvas.clear()
        with self.canvas:
            # Nunca comprime o jogo numa faixa vertical. A orientação é pedida
            # automaticamente; esta mensagem é apenas o fallback para hosts
            # Android que bloqueiem a rotação.
            if not landscape:
                self._draw_background()
                self._draw_text(
                    "ROTATE YOUR PHONE",
                    self.center_x,
                    self.center_y + 22,
                    font_size=max(28, int(self.width * 0.055)),
                    color=(0.96, 0.98, 1.0, 1.0),
                    anchor="center",
                )
                self._draw_text(
                    "SCORER IS DESIGNED FOR LANDSCAPE",
                    self.center_x,
                    self.center_y - 32,
                    font_size=max(13, int(self.width * 0.025)),
                    color=(0.55, 0.78, 0.82, 1.0),
                    anchor="center",
                )
                return


            self.ui_buttons.clear()
            if self.view in ("offers", "hub", "training", "standings", "scorers", "calendar", "agent", "world"):
                self._draw_career_screen()
                return


            # O cenário é suficientemente leve para ser desenhado diretamente.
            # Em alguns GPUs Android, a textura FBO alterava as cores e fazia
            # linhas finas da bancada aparecerem como faixas ou pilares.
            self._draw_background()
            self._draw_stadium_stands()


            self._draw_pitch()
            self._draw_world_promotion_boards()
            # A rede é sempre desenhada diretamente. Além de preservar a
            # animação, evita a textura transparente que causava a névoa
            # branca antes do remate no Pydroid.
            self._draw_goal_net()


            if self.view == "shot":
                # Dentro da baliza, a bola fica visualmente atrás do ferro e do GR.
                if self._ball_behind_keeper() and self.ball.y < 0.0:
                    self._draw_ball()


                self._draw_field_players()
                self._draw_player()
                self._draw_goal_frame()
                # O GR está 85 cm à frente da linha de golo e, por isso, é
                # desenhado depois dos postes em vez de parecer escondido atrás.
                if self._ball_behind_keeper() and self.ball.y >= 0.0:
                    self._draw_ball()
                self._draw_goalkeeper()
                if not self._ball_behind_keeper():
                    self._draw_ball()


                self._draw_aim_marker()
                self._draw_hud()
                if self.elapsed<getattr(self,'hattrick_until',0):
                    self._draw_text('HAT-TRICK!',self.center_x,self.top-dp(95),dp(23),(1,.83,.23,1),'center',max_width=self.width-dp(24))
                    self._draw_text(getattr(self,'hattrick_feedback',''),self.center_x,self.top-dp(125),dp(12),(1,1,1,1),'center',max_width=self.width-dp(32))
            else:
                # Entre oportunidades vê-se o campo limpo, sem jogadores nem bola.
                self._draw_goal_frame()


            if self.view == "match":
                self._draw_match_overlay()
            elif self.view=='trophy':
                from title_presentation import draw as draw_title
                draw_title(self)
        if self.view == "match" and (self.match_finished or self.awaiting_chance or self.match_halftime):
            if self._match_notice is None:
                self._match_notice = MatchNotice(self)
            self._match_notice.sync()
            if self._match_notice.parent is not self:
                self.add_widget(self._match_notice)
            elif self._match_notice.canvas not in self.canvas.children:
                self.canvas.add(self._match_notice.canvas)
        else:
            self._match_notice = None



    def _draw_career_screen(self) -> None:
        """Menus desenhados no mesmo Canvas para funcionar sem ficheiros KV."""
        self._draw_background()
        Color(0.025, 0.065, 0.080, 1.0)
        Rectangle(pos=self.pos, size=self.size)
        Color(0.03, 0.12, 0.12, 1.0)
        Rectangle(pos=(self.x, self.y), size=(self.width, self.height * 0.18))
        Color(0.10, 0.55, 0.35, 0.22)
        Triangle(points=[self.x, self.y, self.right, self.y, self.right, self.top])


        self._draw_text(
            "SCORER  CAREER",
            self.x + 34,
            self.top - 42,
            font_size=max(22, int(self.height * 0.043)),
            color=(0.92, 1.0, 0.96, 1.0),
        )
        if self.view == "offers":
            self._draw_offers_screen()
        elif self.view == "hub":
            self._draw_hub_screen()
        elif self.view == "training":
            self._draw_training_screen()
        elif self.view == "standings":
            self._draw_standings_screen()
        elif self.view == "scorers":
            self._draw_scorers_screen()
        elif self.view == "calendar":
            self._draw_calendar_screen()
        elif self.view == "agent":
            self._draw_agent_screen()
        elif self.view == "world":
            self._draw_world_screen()


    def _ui_button(
        self,
        label: str,
        x: float,
        y: float,
        width: float,
        height: float,
        action: str,
        value: object = None,
        accent: bool = False,
    ) -> None:
        Color(*(0.10, 0.58, 0.36, 0.96) if accent else (0.055, 0.16, 0.18, 0.96))
        Rectangle(pos=(x, y), size=(width, height))
        Color(0.26, 0.82, 0.56, 0.80)
        Line(rectangle=(x, y, width, height), width=1.1)
        self._draw_text(
            label,
            x + width / 2,
            y + height / 2,
            font_size=max(12, int(height * 0.28)),
            color=(0.94, 1.0, 0.97, 1.0),
            anchor="center",
            max_width=max(20.0, width - 20.0),
        )
        self.ui_buttons.append((x, y, width, height, action, value))


    def _panel(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        accent: bool = False,
    ) -> None:
        Color(*(0.035, 0.13, 0.135, 0.96) if accent else (0.025, 0.085, 0.095, 0.94))
        Rectangle(pos=(x, y), size=(width, height))
        Color(0.19, 0.55, 0.40, 0.72)
        Line(rectangle=(x, y, width, height), width=1.0)


    def _draw_value_bar(
        self, label: str, value: float, x: float, y: float, width: float
    ) -> None:
        label_width = min(100.0, width * 0.30)
        bar_x = x + label_width
        bar_width = max(60.0, width - label_width)
        self._draw_text(label, x, y + 12, max(11, int(self.height * 0.020)), (0.78, 0.88, 0.88, 1.0), max_width=label_width - 8)
        Color(0.02, 0.07, 0.08, 1.0)
        Rectangle(pos=(bar_x, y), size=(bar_width, 24))
        Color(0.20, 0.78, 0.43, 1.0)
        Rectangle(pos=(bar_x, y), size=(bar_width * clamp(value / 20.0, 0, 1), 24))
        self._draw_text(f"{value:.1f}/20", bar_x + bar_width / 2, y + 12, max(10, int(self.height * 0.018)), (1, 1, 1, 1), "center", max_width=bar_width - 8)


    def _draw_offers_screen(self) -> None:
        self._draw_text(
            'FIRST CONTRACT',
            self.center_x,
            self.top - 105,
            max(22, int(self.height * 0.040)),
            (0.35, 1.0, 0.66, 1.0),
            "center",
        )
        self._draw_text(
            f"You received {len(self.career.offers)} contract offer(s). Choose your club:",
            self.center_x,
            self.top - 150,
            max(13, int(self.height * 0.023)),
            (0.82, 0.91, 0.91, 1.0),
            "center",
        )
        button_w = min(520.0, self.width * 0.58)
        button_h = min(58.0, self.height * 0.085)
        start_y = self.top - 215
        for index, club in enumerate(self.career.offers):
            self._ui_button(
                club,
                self.center_x - button_w / 2,
                start_y - index * (button_h + 10),
                button_w,
                button_h,
                "accept_offer",
                club,
                accent=index == 0,
            )


    def _names_message(self, text):
        self.career.message = text
        self.draw()

    def _make_career(self, mode):
        if mode != edition.product_mode():
            raise ValueError('Career belongs to a different application')
        return CareerMode(edition.entitlement_provider() if edition.is_world() else None,
                          autoload=False, starter_country=phone_country(platform == 'android') if edition.is_world() else 'England',
                          save_slot=mode)

    def _select_career_mode(self, mode):
        # Compatibility with old callbacks, never an in-app Free/World switch.
        if mode != edition.product_mode():
            self.view = 'world' if edition.is_world() else 'upgrade'

    @localized_call
    def _show_names_format(self):
        league = self.career.leagues[self.editor_key]
        club = league.clubs[self.editor_club_index % len(league.clubs)]
        template = self.career.names_template(self.editor_key)
        example = {'version': 1, 'leagues': template['leagues'],
                   'clubs': {club.uid: template['clubs'][club.uid]},
                   'players': {club.uid + ':0': template['players'][club.uid + ':0']}}
        content = BoxLayout(orientation='vertical', spacing=dp(8), padding=dp(12))
        content.add_widget(FlowLabel(text='Export Template > edit names on the right > Import JSON > preview > Apply. '
                                    'Keep version 1 and every ID on the left. UTF-8 JSON, no comments; '
                                    '256 KiB / 4096 entries maximum; names 2–56 characters. Omitted entries stay unchanged.'))
        example_text = '{\n' + ',\n'.join('  ' + json.dumps(key) + ': ' + json.dumps(value, ensure_ascii=False) for key, value in example.items()) + '\n}'
        code = TextInput(text=example_text, readonly=True, is_focusable=False,
                         multiline=True, font_size=dp(13), background_color=(.04,.09,.12,1),
                         foreground_color=(.92,.97,.95,1))
        content.add_widget(code)
        popup = Popup(title='NAME FILE FORMAT — JSON', content=content, size_hint=(.94,.9))
        content.add_widget(TouchButton('CLOSE', popup.dismiss))
        self._names_format_popup = popup
        popup.open()

    @localized_call
    def _preview_names_json(self, raw):
        try:
            pack = self.career.preview_names(raw)
        except ValueError as error:
            self._names_message(str(error))
            return
        layout = BoxLayout(orientation='vertical', spacing=dp(10), padding=dp(10))
        counts = ', '.join(f'{len(pack[k])} {k}' for k in ('clubs', 'leagues', 'players'))
        scroll = __import__('kivy.uix.scrollview', fromlist=['ScrollView']).ScrollView(do_scroll_x=False)
        details = FlowLabel(text='Preview: ' + counts + '\n\n' + '\n'.join(
            f'{k}: {v}' for section in ('clubs', 'leagues', 'players') for k,v in list(pack[section].items())[:6]))
        scroll.add_widget(details)
        layout.add_widget(scroll)
        controls = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
        popup = Popup(title='PREVIEW LOCAL NAME PACK', content=layout, size_hint=(.92,.9), auto_dismiss=False)
        def apply():
            try:
                self.career.apply_names(pack)
                self._names_message('Name pack applied. Career progress is unchanged.')
                popup.dismiss()
            except ValueError as error:
                self._names_message(str(error))
        controls.add_widget(TouchButton('APPLY NAMES', apply, accent=True))
        controls.add_widget(TouchButton('CANCEL', popup.dismiss))
        layout.add_widget(controls)
        popup.open()

    def _open_local_editor(self) -> None:
        """Small local-only editor for club and competition display names."""
        career = self.career
        club = career.club
        if club is None:
            career.message = 'Editor unavailable without an active club.'
            return

        layout = BoxLayout(orientation="vertical", spacing=8, padding=12)
        layout.add_widget(UiLabel(text='Local names — on this device only',font_name=self.i18n.font('Local names — on this device only'), size_hint_y=None, height=36))
        club_input = TextInput(text=club.name, multiline=False, hint_text='Club name')
        league_input = TextInput(text=career.current_league.name, multiline=False, hint_text='Competition name')
        layout.add_widget(club_input)
        layout.add_widget(league_input)
        controls = BoxLayout(size_hint_y=None, height=46, spacing=8)
        save_button = Button(text='SAVE')
        cancel_button = Button(text='CANCEL')
        controls.add_widget(save_button)
        controls.add_widget(cancel_button)
        layout.add_widget(controls)
        popup = Popup(title='LOCAL EDITOR', content=layout, size_hint=(0.72, 0.62), auto_dismiss=False)

        def save_names(_button) -> None:
            try:
                career.rename_current_club(club_input.text)
                career.rename_current_competition(league_input.text)
                popup.dismiss()
            except ValueError as exc:
                career.message = f"Invalid name: {exc}."

        save_button.bind(on_release=save_names)
        cancel_button.bind(on_release=lambda _button: popup.dismiss())
        popup.open()


    def _draw_hub_screen(self) -> None:
        career = self.career
        league = career.current_league
        season_text = f"{career.season}/{str(career.season + 1)[-2:]}"
        margin = max(28.0, self.width * 0.035)
        gap = max(14.0, self.width * 0.012)
        content_top = self.top - dp(64)
        content_bottom = self.y + 92
        content_height = content_top - content_bottom
        usable_width = self.width - margin * 2 - gap
        left_width = usable_width * 0.39
        right_width = usable_width - left_width
        left_x = self.x + margin
        right_x = left_x + left_width + gap
        vertical_scale = clamp(content_height / 520.0, 0.68, 1.0)
        self._panel(left_x, content_bottom, left_width, content_height, accent=True)
        self._panel(right_x, content_bottom, right_width, content_height)


        self._draw_text(
            f"{career.player_name.upper()}  |  {career.club_name}",
            left_x + 20,
            content_top - 34 * vertical_scale,
            max(17, int(self.height * 0.031)),
            (0.35, 1.0, 0.66, 1.0),
            max_width=left_width - 40,
        )
        self._draw_text(
            f"{league.name}  |  {career.format_date(career.current_date)}  |  Season {season_text}",
            left_x + 20,
            content_top - 72 * vertical_scale,
            max(12, int(self.height * 0.021)),
            (0.78, 0.88, 0.90, 1.0),
            max_width=left_width - 40,
        )
        bar_width = left_width - 40
        self._draw_value_bar('ENERGY', career.stamina, left_x + 20, content_top - 132 * vertical_scale, bar_width)
        self._draw_value_bar('MORALE', career.morale, left_x + 20, content_top - 174 * vertical_scale, bar_width)
        self._draw_text(
            f"MATCHES  {career.matches:02d}     GOALS  {career.goals:02d}",
            left_x + 20,
            content_top - 222 * vertical_scale,
            max(12, int(self.height * 0.021)),
            (0.90, 0.95, 0.94, 1.0),
            max_width=left_width - 40,
        )
        self._draw_text(
            f"{career.nationality.upper()}  {career.international_caps:02d} matches / {career.international_goals:02d} goals",
            left_x + 20,
            content_top - 258 * vertical_scale,
            max(12, int(self.height * 0.021)),
            (0.90, 0.95, 0.94, 1.0),
            max_width=left_width - 40,
        )
        window_text = 'WINDOW OPEN' if career.transfer_window_open else 'WINDOW CLOSED'
        training_text = 'TRAINING COMPLETE' if career.trained_this_week else 'NO TRAINING THIS WEEK'
        self._draw_text(
            f"{window_text}  |  {training_text}",
            left_x + 20,
            content_top - 294 * vertical_scale,
            max(10, int(self.height * 0.018)),
            (0.42, 1.0, 0.69, 1.0) if career.transfer_window_open else (0.72, 0.82, 0.80, 1.0),
            max_width=left_width - 40,
        )


        scheduled = career.next_match()
        if career.called_up:
            next_text = 'NEXT: '+career.nationality.upper()+' - INTERNATIONAL MATCH'
        elif scheduled:
            competition, home, away = scheduled
            prefix = career.cup_name if competition == "cup" else league.name
            next_text = f"NEXT: {prefix} | {home.name}  vs  {away.name}"
        else:
            next_text = 'SEASON COMPLETE'
        self._draw_text('NEXT MATCH', left_x + 20, content_bottom + 100, dp(12), (0.58, 0.72, 0.70, 1.0))
        self._draw_text(next_text.replace('NEXT: ', ""), left_x + 20, content_bottom + 66, max(13, int(self.height * 0.022)), (1.0, 0.86, 0.38, 1.0), max_width=left_width - 40)


        self._draw_text("MENU", right_x + 22, content_top - 34, max(13, int(self.height * 0.022)), (0.62, 0.78, 0.74, 1.0))
        inner_gap = clamp(right_width * 0.018, 12.0, 20.0)
        button_x = right_x + 20
        button_width = (right_width - 40 - inner_gap) / 2
        button_area_top = content_top - 66
        button_area_bottom = content_bottom + 20
        button_height = max(
            54.0,
            (button_area_top - button_area_bottom - inner_gap * 3) / 4,
        )
        row_y = [
            button_area_top - button_height - row * (button_height + inner_gap)
            for row in range(4)
        ]
        self._ui_button('PLAY', button_x, row_y[0], button_width, button_height, "play", accent=True)
        self._ui_button('TRAINING (3 SHOTS)', button_x + button_width + inner_gap, row_y[0], button_width, button_height, "training")
        self._ui_button('STANDINGS', button_x, row_y[1], button_width, button_height, "standings")
        self._ui_button('TOP SCORERS', button_x + button_width + inner_gap, row_y[1], button_width, button_height, "scorers")
        self._ui_button('FIXTURES', button_x, row_y[2], button_width, button_height, "calendar")
        self._ui_button('TALK TO AGENT', button_x + button_width + inner_gap, row_y[2], button_width, button_height, "agent")
        world_label = (
            'WORLD FOOTBALL'
            if self.career.world_unlocked
            else 'SCORER WORLD — LOCKED'
        )
        self._ui_button(world_label, button_x, row_y[3], button_width, button_height, "world")
        self._ui_button('LOCAL EDITOR', button_x + button_width + inner_gap, row_y[3], button_width, button_height, "editor")


        Color(0.02, 0.075, 0.085, 0.92)
        Rectangle(pos=(self.x + margin, self.y + 24), size=(self.width - margin * 2, 50))
        self._draw_text(career.message, self.center_x, self.y + 49, max(11, int(self.height * 0.020)), (0.82, 0.93, 0.90, 1.0), "center", max_width=self.width - margin * 2 - 24)


    def _draw_training_screen(self) -> None:
        panel_width = min(760.0, self.width * 0.72)
        panel_x = self.center_x - panel_width / 2
        panel_top = self.top - 126
        panel_bottom = self.y + 92
        panel_height = panel_top - panel_bottom
        self._draw_text(
            'FINISHING PRACTICE',
            self.center_x,
            self.top - 96,
            dp(20),
            (0.35, 1.0, 0.66, 1.0),
            "center",
        )
        self._panel(panel_x, panel_bottom, panel_width, panel_height, accent=True)


        content_x = panel_x + 42
        content_width = panel_width - 84
        if self.training_completed:
            self._draw_text(
                'TRAINING COMPLETE',
                self.center_x,
                panel_top - 58,
                max(20, int(self.height * 0.036)),
                (1.0, 0.86, 0.38, 1.0),
                "center",
            )
            self._draw_text(
                f"GOALS  {self.training_goals}/3",
                self.center_x,
                panel_top - 112,
                max(16, int(self.height * 0.028)),
                (0.94, 1.0, 0.97, 1.0),
                "center",
            )
            self._draw_text(
                f"STAMINA  {self.training_stamina_before:.1f}  >  {self.career.stamina:.1f}",
                self.center_x,
                panel_top - 154,
                max(14, int(self.height * 0.024)),
                (0.82, 0.93, 0.90, 1.0),
                "center",
            )
            self._draw_value_bar(
                'ENERGY',
                self.career.stamina,
                content_x,
                panel_top - 212,
                content_width,
            )
            self._draw_text(
                f"ENERGY  {self.training_gain:+.2f}",
                self.center_x,
                panel_top - 260,
                max(13, int(self.height * 0.023)),
                (1.0, 0.62, 0.55, 1.0) if self.training_gain < 0 else (0.42, 1.0, 0.69, 1.0),
                "center",
            )
            button_label = 'TRAINING'
        else:
            self._draw_text(
                '3 SHOTS AT GOAL',
                self.center_x,
                panel_top - 62,
                max(20, int(self.height * 0.036)),
                (1.0, 0.86, 0.38, 1.0),
                "center",
            )
            self._draw_text(
                'Take three shots. Training improves energy and goals give a small bonus.',
                self.center_x,
                panel_top - 118,
                max(13, int(self.height * 0.023)),
                (0.82, 0.93, 0.90, 1.0),
                "center",
                max_width=content_width,
            )
            self._draw_value_bar(
                'ENERGY',
                self.career.stamina,
                content_x,
                panel_top - 190,
                content_width,
            )
            self._draw_text(
                'One training session per career week, used when you start.',
                self.center_x,
                panel_top - 242,
                max(12, int(self.height * 0.021)),
                (0.62, 0.78, 0.74, 1.0),
                "center",
                max_width=content_width,
            )
            button_label = 'START TRAINING'


        button_width = min(360.0, panel_width - 84)
        self._ui_button(
            button_label,
            self.center_x - button_width / 2,
            panel_bottom + 34,
            button_width,
            58,
            "training_start",
            accent=True,
        )
        self._ui_button(
            'BACK',
            self.x + max(30.0, self.width * 0.055),
            self.y + 24,
            150,
            48,
            "hub",
        )


    def _draw_standings_screen(self) -> None:
        league = self.career.current_league
        table = league.table()
        start = self.table_page * 11
        rows = table[start:start + 11]
        self._draw_text(f"STANDINGS  -  {league.name}", self.center_x, self.top - 95, max(18, int(self.height * 0.032)), (0.35, 1.0, 0.66, 1.0), "center")
        margin = max(32.0, self.width * 0.055)
        panel_x = self.x + margin
        panel_width = self.width - margin * 2
        panel_top = self.top - 126
        panel_bottom = self.y + 90
        self._panel(panel_x, panel_bottom, panel_width, panel_top - panel_bottom)
        header_y = panel_top - 25
        Color(0.045, 0.17, 0.17, 1.0)
        Rectangle(pos=(panel_x, panel_top - 50), size=(panel_width, 50))
        number_columns = (0.56, 0.62, 0.68, 0.74, 0.80, 0.86, 0.92, 0.975)
        headers = ('P', 'W', 'D', 'L', 'GF', 'GA', 'GD', "PTS")
        self._draw_text("POS", panel_x + panel_width * 0.040, header_y, max(10, int(self.height * 0.018)), (0.65, 0.78, 0.79, 1.0), "center")
        self._draw_text('CLUB', panel_x + panel_width * 0.075, header_y, max(10, int(self.height * 0.018)), (0.65, 0.78, 0.79, 1.0))
        for fraction, header in zip(number_columns, headers):
            self._draw_text(header, panel_x + panel_width * fraction, header_y, max(10, int(self.height * 0.018)), (0.65, 0.78, 0.79, 1.0), "center")
        row_height = (panel_top - panel_bottom - 50) / 11
        for offset, club in enumerate(rows):
            position = start + offset + 1
            is_player = club.name == self.career.club_name
            row_y = panel_top - 50 - (offset + 1) * row_height
            if is_player:
                Color(0.08, 0.34, 0.24, 0.90)
                Rectangle(pos=(panel_x + 1, row_y), size=(panel_width - 2, row_height))
            elif offset % 2:
                Color(0.04, 0.115, 0.12, 0.72)
                Rectangle(pos=(panel_x + 1, row_y), size=(panel_width - 2, row_height))
            center_y = row_y + row_height / 2
            color = (0.42, 1.0, 0.69, 1.0) if is_player else (0.90, 0.95, 0.94, 1.0)
            font = max(9, int(self.height * 0.0175))
            self._draw_text(f"{position:02d}", panel_x + panel_width * 0.040, center_y, font, color, "center")
            self._draw_text(self.career.display_club(club), panel_x + panel_width * 0.075, center_y, font, color, max_width=panel_width * 0.455, localize=False)
            values = (club.played, club.won, club.drawn, club.lost, club.goals_for, club.goals_against, f"{club.goal_difference:+d}", club.points)
            for fraction, value in zip(number_columns, values):
                self._draw_text(str(value), panel_x + panel_width * fraction, center_y, font, color, "center", max_width=panel_width * 0.05)
        button_y = self.y + 24
        self._ui_button('BACK', self.x + margin, button_y, 150, 48, "hub")
        self._ui_button("<", self.right - margin - 180, button_y, 80, 48, "table_prev")
        self._ui_button(">", self.right - margin - 80, button_y, 80, 48, "table_next")


    def _draw_scorers_screen(self) -> None:
        league = self.career.current_league
        scorers = dict(league.scorer_goals)
        scorers.setdefault(self.career.player_name, 0)
        ranking = sorted(scorers.items(), key=lambda item: (item[1], item[0]), reverse=True)[:12]
        self._draw_text(f"TOP SCORERS  -  {league.name}", self.center_x, self.top - 95, max(18, int(self.height * 0.032)), (0.35, 1.0, 0.66, 1.0), "center")
        panel_width = min(self.width * 0.68, 850.0)
        panel_x = self.center_x - panel_width / 2
        panel_top = self.top - 126
        panel_bottom = self.y + 90
        self._panel(panel_x, panel_bottom, panel_width, panel_top - panel_bottom)
        Color(0.045, 0.17, 0.17, 1.0)
        Rectangle(pos=(panel_x, panel_top - 46), size=(panel_width, 46))
        self._draw_text("POS", panel_x + panel_width * 0.08, panel_top - 23, max(10, int(self.height * 0.018)), (0.65, 0.78, 0.79, 1.0), "center")
        self._draw_text('PLAYER / CLUB', panel_x + panel_width * 0.16, panel_top - 23, max(10, int(self.height * 0.018)), (0.65, 0.78, 0.79, 1.0))
        self._draw_text('GOALS', panel_x + panel_width * 0.92, panel_top - 23, max(10, int(self.height * 0.018)), (0.65, 0.78, 0.79, 1.0), "center")
        if not ranking:
            self._draw_text('The season has not started yet.', self.center_x, self.center_y, max(16, int(self.height * 0.028)), (0.85, 0.92, 0.91, 1.0), "center")
        row_height = (panel_top - panel_bottom - 46) / 12
        for index, (name, goals) in enumerate(ranking):
            is_player = name == self.career.player_name
            row_y = panel_top - 46 - (index + 1) * row_height
            if is_player:
                Color(0.08, 0.34, 0.24, 0.90)
                Rectangle(pos=(panel_x + 1, row_y), size=(panel_width - 2, row_height))
            elif index % 2:
                Color(0.04, 0.115, 0.12, 0.72)
                Rectangle(pos=(panel_x + 1, row_y), size=(panel_width - 2, row_height))
            center_y = row_y + row_height / 2
            color = (0.42, 1.0, 0.69, 1.0) if is_player else (0.90, 0.95, 0.94, 1.0)
            font = max(9, int(self.height * 0.018))
            self._draw_text(f"{index + 1:02d}", panel_x + panel_width * 0.08, center_y, font, color, "center")
            self._draw_text(name, panel_x + panel_width * 0.16, center_y, font, color, max_width=panel_width * 0.66, localize=False)
            self._draw_text(f"{goals:02d}", panel_x + panel_width * 0.92, center_y, font, color, "center")
        self._ui_button('BACK', self.x + max(30.0, self.width * 0.055), self.y + 24, 150, 48, "hub")


    def _draw_calendar_screen(self) -> None:
        entries = self.career.calendar_entries()
        self._draw_text(
            f"FIXTURES  |  {self.career.format_date(self.career.current_date)}",
            self.center_x,
            self.top - 95,
            dp(20),
            (0.35, 1.0, 0.66, 1.0),
            "center",
        )
        margin = max(32.0, self.width * 0.050)
        panel_x = self.x + margin
        panel_width = self.width - margin * 2
        panel_top = self.top - 126
        panel_bottom = self.y + 90
        self._panel(panel_x, panel_bottom, panel_width, panel_top - panel_bottom)
        Color(0.045, 0.17, 0.17, 1.0)
        Rectangle(pos=(panel_x, panel_top - 46), size=(panel_width, 46))
        columns = (0.08, 0.25, 0.49, 0.92)
        for fraction, label, anchor in (
            (columns[0], 'DATE', "center"),
            (columns[1], 'COMPETITION', "center"),
            (columns[2], 'MATCH', "center"),
            (columns[3], 'STATUS', "center"),
        ):
            self._draw_text(
                label,
                panel_x + panel_width * fraction,
                panel_top - 23,
                max(10, int(self.height * 0.018)),
                (0.65, 0.78, 0.79, 1.0),
                anchor,
            )
        visible = entries[-12:]
        row_height = (panel_top - panel_bottom - 46) / max(12, len(visible))
        for index, entry in enumerate(visible):
            row_y = panel_top - 46 - (index + 1) * row_height
            played = bool(entry.get("played", False))
            if index % 2:
                Color(0.04, 0.115, 0.12, 0.72)
                Rectangle(pos=(panel_x + 1, row_y), size=(panel_width - 2, row_height))
            center_y = row_y + row_height / 2
            try:
                shown_date = self.career.format_date(
                    date.fromisoformat(str(entry.get("date", "")))
                )
            except ValueError:
                shown_date = str(entry.get("date", ""))
            match_text = f"{entry.get('home', '')}  vs  {entry.get('away', '')}"
            color = (0.62, 0.78, 0.74, 1.0) if played else (0.92, 0.97, 0.95, 1.0)
            font = max(9, int(self.height * 0.017))
            self._draw_text(shown_date, panel_x + panel_width * columns[0], center_y, font, color, "center", max_width=panel_width * 0.14)
            self._draw_text(str(entry.get("competition", "")), panel_x + panel_width * columns[1], center_y, font, color, "center", max_width=panel_width * 0.20)
            self._draw_text(match_text, panel_x + panel_width * columns[2], center_y, font, color, "center", max_width=panel_width * 0.42, localize=False)
            self._draw_text(str(entry.get("status", "")), panel_x + panel_width * columns[3], center_y, font, color, "center", max_width=panel_width * 0.13)
        self._ui_button('BACK', self.x + margin, self.y + 24, 150, 48, "hub")


    def _draw_agent_screen(self) -> None:
        window_state = 'WINDOW OPEN' if self.career.transfer_window_open else 'WINDOW CLOSED'
        self._draw_text(f"TALK TO AGENT  |  {window_state}", self.center_x, self.top - 95, dp(20), (0.35, 1.0, 0.66, 1.0), "center")
        panel_width = min(680.0, self.width * 0.66)
        panel_x = self.center_x - panel_width / 2
        panel_top = self.top - 125
        panel_bottom = self.y + 90
        self._panel(panel_x, panel_bottom, panel_width, panel_top - panel_bottom)
        Color(0.045, 0.17, 0.17, 1.0)
        Rectangle(pos=(panel_x, panel_top - 52), size=(panel_width, 52))
        self._draw_text(self.career.message, self.center_x, panel_top - 26, max(12, int(self.height * 0.022)), (0.83, 0.91, 0.91, 1.0), "center", max_width=panel_width - 30)
        bw = panel_width - 40
        bh = min(56.0, self.height * 0.078)
        for index, (club_name, league_key) in enumerate(self.career.agent_offers[:5]):
            league = self.career.leagues[league_key]
            label = f"{club_name}  -  {league.name} ({league.country})"
            self._ui_button(label, panel_x + 20, panel_top - 75 - bh - index * (bh + 8), bw, bh, "transfer", (club_name, league_key), accent=index == 0)
        margin = max(30.0, self.width * 0.055)
        self._ui_button('BACK', self.x + margin, self.y + 24, 150, 48, "hub")
        refresh_label = 'FIND NEW OFFERS' if self.career.transfer_window_open else 'JUL–AUG / JAN–FEB'
        self._ui_button(refresh_label, self.right - margin - 300, self.y + 24, 300, 48, "agent_refresh")


    def _draw_world_screen(self) -> None:
        league_count = len(self.career.leagues)
        self._draw_text(
            f"WORLD FOOTBALL  |  {len(WORLD_COUNTRIES)} associations  |  {league_count} leagues",
            self.center_x,
            self.top - 92,
            max(16, int(self.height * 0.029)),
            (0.35, 1.0, 0.66, 1.0),
            "center",
        )
        margin = max(32.0, self.width * 0.055)
        gap = max(16.0, self.width * 0.018)
        panel_width = (self.width - margin * 2 - gap) / 2
        panel_top = self.top - 125
        panel_bottom = self.y + 90
        x_left = self.x + margin
        x_right = x_left + panel_width + gap
        self._panel(x_left, panel_bottom, panel_width, panel_top - panel_bottom)
        self._panel(x_right, panel_bottom, panel_width, panel_top - panel_bottom)
        Color(0.045, 0.17, 0.17, 1.0)
        Rectangle(pos=(x_left, panel_top - 48), size=(panel_width, 48))
        Rectangle(pos=(x_right, panel_top - 48), size=(panel_width, 48))
        self._draw_text('INTERNATIONAL COMPETITIONS', x_left + 18, panel_top - 24, max(13, int(self.height * 0.023)), (1.0, 0.86, 0.38, 1.0), max_width=panel_width - 36)
        for index, (name, status) in enumerate(self.career.international_status.items()):
            row_y = panel_top - 76 - index * self.height * 0.062
            self._draw_text(name, x_left + 18, row_y, max(9, int(self.height * 0.017)), (0.62, 0.78, 0.74, 1.0), max_width=panel_width * 0.46, localize=False)
            self._draw_text(status, x_left + panel_width - 18, row_y, max(9, int(self.height * 0.017)), (0.88, 0.94, 0.93, 1.0), "right", max_width=panel_width * 0.47)
        cup_row_y = panel_top - 76 - len(self.career.international_status) * self.height * 0.062
        cup_winner = self.career.national_cup_winners.get(self.career.current_league.country)
        if cup_winner:
            cup_status = f"Last winner: {cup_winner}"
        elif self.career.cup_active:
            cup_status = self.career.cup_round_label
        else:
            cup_status = 'Eliminated'
        self._draw_text(self.career.cup_name, x_left + 18, cup_row_y, max(9, int(self.height * 0.017)), (0.62, 0.78, 0.74, 1.0), max_width=panel_width * 0.46)
        self._draw_text(cup_status, x_left + panel_width - 18, cup_row_y, max(9, int(self.height * 0.017)), (0.88, 0.94, 0.93, 1.0), "right", max_width=panel_width * 0.47)


        self._draw_text('EUROPEAN LEAGUE PYRAMIDS', x_right + 18, panel_top - 24, max(13, int(self.height * 0.023)), (1.0, 0.86, 0.38, 1.0), max_width=panel_width - 36)
        start = self.world_page * 9
        for index, country in enumerate(EUROPE_COUNTRIES[start:start + 9]):
            depth = EUROPE_PYRAMID_DEPTH[country]
            row_y = panel_top - 76 - index * self.height * 0.050
            self._draw_text(country, x_right + 18, row_y, max(9, int(self.height * 0.017)), (0.88, 0.94, 0.93, 1.0), max_width=panel_width * 0.65, localize=False)
            self._draw_text(f"{depth} divisions", x_right + panel_width - 18, row_y, max(9, int(self.height * 0.017)), (0.62, 0.78, 0.74, 1.0), "right", max_width=panel_width * 0.28)
        self._ui_button('BACK', self.x + margin, self.y + 24, 150, 48, "hub")
        self._ui_button("<", self.right - margin - 180, self.y + 24, 80, 48, "world_prev")
        self._ui_button(">", self.right - margin - 80, self.y + 24, 80, 48, "world_next")


    def _scoreboard_bounds(self):
        return (self.x + dp(8), self.top - dp(54),
                min(dp(280), self.width - dp(16)), dp(46))

    def _shot_timer_bounds(self):
        x, y, width, _ = self._scoreboard_bounds()
        height = dp(22)
        return x, y - height, width, height

    def _draw_match_overlay(self) -> None:
        if self.match_home is None or self.match_away is None:
            return
        x, y, width, height = self._scoreboard_bounds()
        teams_width = width * 0.68
        remaining = max(0.0, self.scoreboard_flash_until - self.elapsed)
        pulse = math.sin(math.pi * min(1.0, remaining))
        Color(0, 0, 0, 0.35)
        RoundedRectangle(pos=(x + dp(2), y - dp(2)), size=(width, height), radius=[dp(4)])
        Color(0.025, 0.045, 0.085, 0.98)
        RoundedRectangle(pos=(x, y), size=(width, height), radius=[dp(4)])
        Color(0.06 + pulse * 0.05, 0.10 + pulse * 0.24, 0.16 + pulse * 0.08, 1)
        Rectangle(pos=(x, y + height / 2), size=(teams_width, height / 2))
        Color(0.10 + pulse * 0.08, 0.18 + pulse * 0.32, 0.22, 1)
        Rectangle(pos=(x + teams_width - dp(28), y), size=(dp(28), height))
        Color(0.22, 0.94, 0.70, 1)
        Rectangle(pos=(x, y), size=(dp(3), height))
        Color(1, 1, 1, 0.10)
        Line(points=[x + dp(5), y + height / 2, x + teams_width, y + height / 2], width=0.5)
        for club, score, row in ((self.match_home, self.match_home_score, 0.73),
                                 (self.match_away, self.match_away_score, 0.27)):
            cy = y + height * row
            self._draw_text(self.career.display_club(club), x + dp(10), cy, dp(11),
                            (0.94, 0.98, 0.97, 1), max_width=teams_width - dp(38), localize=False)
            self._draw_text(str(score), x + teams_width - dp(14), cy, dp(14),
                            (0.36, 1.0, 0.66, 1), "center", max_width=dp(24))
        clock_x = x + teams_width + (width - teams_width) / 2
        self._draw_text(self.match_clock_text, clock_x, y + height * 0.64, dp(13),
                        (1.0, 0.91, 0.65, 1), "center", max_width=width - teams_width - dp(8))
        status = "Full time" if self.match_finished else "Half time" if self.match_halftime else "First half" if self.match_half == 1 else "Second half"
        self._draw_text(status, clock_x, y + height * 0.26, dp(9),
                        (0.65, 0.81, 0.80, 1), "center")


    def _ensure_static_layers(self) -> None:
        """Guarda apenas o cenário opaco numa textura reutilizável."""
        if self._fbo_disabled or self.width < 2.0 or self.height < 2.0:
            return
        key = (self.x, self.y, self.width, self.height,self._stadium_context()['key'])
        if key == self._static_layer_key:
            return


        try:
            fbo_size = (max(2, int(self.width)), max(2, int(self.height)))
            static_fbo = Fbo(size=fbo_size, with_stencilbuffer=False)
            with static_fbo:
                ClearColor(0.0, 0.0, 0.0, 0.0)
                ClearBuffers()
                PushMatrix()
                Translate(-self.x, -self.y, 0.0)
                self._draw_background()
                self._draw_stadium_stands(draw_crowd=False)
                PopMatrix()
            static_fbo.draw()


            self._static_fbo = static_fbo
            self._static_layer_key = key
        except Exception:
            # Pydroid/Kivy antigos podem não ter FBO funcional. O jogo mantém
            # o desenho normal em vez de falhar no arranque.
            self._static_fbo = None
            self._fbo_disabled = True


    def _draw_background(self) -> None:
        Color(0.025, 0.055, 0.075, 1.0)
        Rectangle(pos=self.pos, size=self.size)


        # Bancada distante estilizada.
        Color(0.06, 0.10, 0.13, 1.0)
        Rectangle(pos=(self.x, self.y + self.height * 0.68), size=(self.width, self.height * 0.32))
        Color(0.11, 0.18, 0.20, 1.0)
        for row in range(4):
            yy = self.y + self.height * (0.72 + row * 0.055)
            Line(points=[self.x, yy, self.right, yy], width=1.0)


    def _stadium_context(self):
        from stadium_scene import context
        return context(self)

    def _draw_stadium_stands(self, draw_crowd: bool = True) -> None:
        from stadium_scene import build,cheering
        context=self._stadium_context()
        key=(self.x,self.y,self.width,self.height,context['key'])
        if key!=self._stand_mesh_cache_key or key!=self._crowd_mesh_cache_key:
            build(self,context)
            self._stand_mesh_cache_key=self._crowd_mesh_cache_key=key
        from stadium_architecture import draw_city
        draw_city(self)
        self._draw_stand_meshes()
        if draw_crowd and self._show_stadium_crowd():
            self._draw_crowd_meshes(celebrating=cheering(self) is not None)
        from stadium_architecture import draw as draw_architecture
        draw_architecture(self)

    def _draw_stand_meshes(self) -> None:
        """Desenha toda a bancada em poucos lotes gráficos já projetados."""
        # Reattach immutable GPU buffers after canvas.clear(), rather than
        # allocating/uploading every seat and concrete step on every frame.
        from kivy.graphics import InstructionGroup
        if getattr(self,'_stand_draw_source',None) is not self._stand_mesh_cache:
            group=InstructionGroup()
            for color,vertices,indices in self._stand_mesh_cache:
                group.add(Color(*color,noadd=True))
                group.add(Mesh(vertices=vertices,indices=indices,mode="triangles",noadd=True))
            self._stand_draw_source=self._stand_mesh_cache;self._stand_draw_group=group
        group=self._stand_draw_group
        while group in self.canvas.children:self.canvas.remove(group)
        self.canvas.add(group)


    def _draw_continuous_grandstand(self) -> None:
        """Bancada coberta, com degraus legíveis e seis sectores regulares."""
        left = self.x - 8.0
        right = self.right + 8.0
        width = right - left


        # O topo e a frente convergem suavemente para a direita, de acordo com
        # as linhas do campo, mas sem a inclinação exagerada da versão anterior.
        back_left = self.y + self.height * 0.790
        back_right = self.y + self.height * 0.715
        front_left = self.y + self.height * 0.590
        front_right = self.y + self.height * 0.445


        back_l = (left, back_left)
        back_r = (right, back_right)
        front_l = (left, front_left)
        front_r = (right, front_right)


        Color(*STAND_CONCRETE)
        Triangle(points=[*back_l, *back_r, *front_r])
        Triangle(points=[*back_l, *front_r, *front_l])


        # Cobertura independente e fina. É estruturalmente escura, mas não
        # divide o betão da bancada em tons diferentes.
        roof_l = (left, back_left + self.height * 0.026)
        roof_r = (right, back_right + self.height * 0.026)
        Color(*STAND_ROOF)
        Triangle(points=[*roof_l, *roof_r, *back_r])
        Triangle(points=[*roof_l, *back_r, *back_l])


        def row_y(screen_x: float, amount: float) -> float:
            horizontal = clamp((screen_x - left) / width, 0.0, 1.0)
            back = back_left + (back_right - back_left) * horizontal
            front = front_left + (front_right - front_left) * horizontal
            return back + (front - back) * amount


        # Arestas horizontais dos degraus: finas, regulares e sem blocos.
        Color(*STAND_EDGE)
        for row in range(STAND_ROWS + 1):
            amount = row / STAND_ROWS
            Line(
                points=[left, row_y(left, amount), right, row_y(right, amount)],
                width=0.78,
            )


        # Escadas reais: pequenos patamares em cada fila. Não há linhas
        # verticais contínuas que possam parecer pilares.
        Color(*STAND_RAIL)
        for sector in range(1, 6):
            aisle_x = left + width * sector / 6.0
            for row in range(STAND_ROWS):
                amount = (row + 0.76) / STAND_ROWS
                step_y = row_y(aisle_x, amount)
                Line(
                    points=[aisle_x - 4.6, step_y, aisle_x + 4.6, step_y],
                    width=0.82,
                )


        # Corrimão frontal e cobertura superior muito fina.
        Line(points=[*front_l, *front_r], width=1.45)
        Line(points=[*back_l, *back_r], width=1.65)


        if self._crowd_specs is None:
            return


        columns_per_sector = 18
        for row in range(STAND_ROWS):
            amount = (row + 0.48) / STAND_ROWS
            person_height = self.height * (0.0086 + amount * 0.0062)
            for sector in range(6):
                sector_left = left + width * sector / 6.0
                sector_right = left + width * (sector + 1) / 6.0
                margin = width * 0.0105
                for column in range(columns_per_sector):
                    fraction = (column + 0.5) / columns_per_sector
                    screen_x = (
                        sector_left
                        + margin
                        + fraction * (sector_right - sector_left - 2.0 * margin)
                    )
                    code = row * 193 + sector * 47 + column * 29
                    # Falhas pequenas e determinísticas deixam o público
                    # natural sem criar manchas vazias ou listas coloridas.
                    if code % 23 in (0, 1) or code % 47 == 7:
                        continue
                    jitter_x = ((code * 7) % 5 - 2) * self.width * 0.00028
                    jitter_y = ((code * 11) % 5 - 2) * self.height * 0.00023
                    screen_y = row_y(screen_x, amount) + jitter_y
                    self._crowd_specs.append(
                        (screen_x + jitter_x, screen_y, person_height, code, True)
                    )


    def _draw_crowd_meshes(self, celebrating=False) -> None:
        # Keep the old call signature; the scorer's side controls each batch.
        from stadium_scene import draw_crowd
        draw_crowd(self)

    def _draw_spectator(
        self,
        world_x: float,
        world_y: float,
        seat_z: float,
        color_index: int,
    ) -> None:
        """Adiciona um adepto à lista estática usada pelo desenho em lote."""
        if self._crowd_specs is not None:
            self._crowd_specs.append((world_x, world_y, seat_z, color_index))


    @staticmethod
    def _append_mesh_quad(
        vertices: list[float],
        indices: list[int],
        points: tuple[
            tuple[float, float],
            tuple[float, float],
            tuple[float, float],
            tuple[float, float],
        ],
    ) -> None:
        base = len(vertices) // 4
        for x, y in points:
            vertices.extend((x, y, 0.0, 0.0))
        indices.extend((base, base + 1, base + 2, base, base + 2, base + 3))


    def _cache_stand_quad(
        self,
        color: tuple[float, float, float, float],
        points: tuple[
            tuple[float, float],
            tuple[float, float],
            tuple[float, float],
            tuple[float, float],
        ],
    ) -> None:
        """Acrescenta uma face ao lote estático da secção atual."""
        if self._stand_mesh_builders is None:
            return
        # Kivy limits the NUMBER of indices as well as their 16-bit values.
        if not hasattr(self,'_stand_mesh_chunks'):self._stand_mesh_chunks={}
        base=(self._stand_cache_section,color)
        chunk=self._stand_mesh_chunks.get(base,0)
        key=((self._stand_cache_section,chunk),color)
        vertices,indices=self._stand_mesh_builders.setdefault(key,([],[]))
        if len(indices)+6>24000:
            chunk+=1;self._stand_mesh_chunks[base]=chunk
            key=((self._stand_cache_section,chunk),color)
            vertices,indices=self._stand_mesh_builders.setdefault(key,([],[]))
        self._append_mesh_quad(vertices,indices,points)


    def _cache_stand_segment(
        self,
        color: tuple[float, float, float, float],
        start: tuple[float, float],
        end: tuple[float, float],
        width: float,
    ) -> None:
        """Converte uma aresta fina num quadrilátero do mesmo lote gráfico."""
        delta_x = end[0] - start[0]
        delta_y = end[1] - start[1]
        length = math.hypot(delta_x, delta_y)
        if length < 1e-6:
            return
        half = max(0.38, width * 0.50)
        normal_x = -delta_y / length * half
        normal_y = delta_x / length * half
        self._cache_stand_quad(
            color,
            (
                (start[0] - normal_x, start[1] - normal_y),
                (start[0] + normal_x, start[1] + normal_y),
                (end[0] + normal_x, end[1] + normal_y),
                (end[0] - normal_x, end[1] - normal_y),
            ),
        )


    def _cache_stand_world_polyline(
        self,
        color: tuple[float, float, float, float],
        points: Iterable[tuple[float, float, float]],
        width: float,
    ) -> None:
        projected = [self.project(*point) for point in points]
        for start, end in zip(projected, projected[1:]):
            self._cache_stand_segment(color, start, end, width)


    def _rebuild_crowd_mesh(self,spectators) -> None:
        from stadium_scene import build_crowd
        build_crowd(self,spectators)

    def _draw_behind_goal_stand(self) -> None:
        """Bancada de fundo contínua, dividida em seis sectores regulares."""
        stand_left = -STAND_CORNER_X
        stand_right = STAND_CORNER_X
        aisle_centers = (-24.0, -12.0, 0.0, 12.0, 24.0)
        aisle_half_width = 0.72


        for row in reversed(range(STAND_ROWS)):
            near_y = STAND_FRONT_Y - row * STAND_ROW_DEPTH
            far_y = near_y - STAND_TREAD_DEPTH
            seat_z = 0.30 + row * STAND_ROW_RISE
            previous_z = max(0.0, seat_z - 0.38)


            near_left = self.project(stand_left, near_y, seat_z)
            near_right = self.project(stand_right, near_y, seat_z)
            far_left = self.project(stand_left, far_y, seat_z)
            far_right = self.project(stand_right, far_y, seat_z)
            lower_left = self.project(stand_left, near_y, previous_z)
            lower_right = self.project(stand_right, near_y, previous_z)


            # Espelho vertical escuro e patamar horizontal claro.
            self._cache_stand_quad(
                STAND_RISER,
                (lower_left, lower_right, near_right, near_left),
            )
            self._cache_stand_quad(
                STAND_TREAD,
                (near_left, near_right, far_right, far_left),
            )
            self._cache_stand_segment(
                STAND_EDGE, near_left, near_right, 0.92
            )


            # As escadas são marcadas pelas arestas e pela ausência de público.
            for aisle_x in aisle_centers:
                stair_left = self.project(
                    aisle_x - aisle_half_width, near_y, seat_z + 0.015
                )
                stair_right = self.project(
                    aisle_x + aisle_half_width, near_y, seat_z + 0.015
                )
                self._cache_stand_segment(
                    STAND_RAIL, stair_left, stair_right, 0.88
                )


            if self._crowd_specs is not None:
                spectator_y = near_y - 0.43
                columns = 184
                for column in range(columns):
                    world_x = -34.5 + column * (69.0 / (columns - 1))
                    if any(
                        abs(world_x - aisle_x) < aisle_half_width + 0.22
                        for aisle_x in aisle_centers
                    ):
                        continue
                    # Pequenas falhas regulares quebram o antigo efeito de
                    # faixas coloridas sem tornar o público demasiado vazio.
                    if (column * 7 + row * 11) % 29 in (0, 1, 2):
                        continue
                    self._draw_spectator(
                        world_x,
                        spectator_y,
                        seat_z,
                        column * 7 + row * 23,
                    )


        rail_z = 0.30 + (STAND_ROWS - 1) * STAND_ROW_RISE + 0.62
        rail_y = (
            STAND_FRONT_Y
            - (STAND_ROWS - 1) * STAND_ROW_DEPTH
            - STAND_TREAD_DEPTH * 0.52
        )
        self._cache_stand_world_polyline(
            STAND_RAIL,
            [(stand_left, rail_y, rail_z), (stand_right, rail_y, rail_z)],
            1.45,
        )


    def _draw_corner_stands(
        self,
        sides: tuple[float, ...] = (-1.0, 1.0),
    ) -> None:
        """Cantos curvos que ligam o fundo às laterais sem sobreposições."""
        arc_segments = 12
        half_pi = math.pi * 0.5


        for side in sides:
            for row in reversed(range(STAND_ROWS)):
                inner_radius = row * STAND_ROW_DEPTH
                outer_radius = inner_radius + STAND_TREAD_DEPTH
                seat_z = 0.30 + row * STAND_ROW_RISE
                previous_z = max(0.0, seat_z - 0.38)


                for segment in range(arc_segments):
                    angle_0 = segment * half_pi / arc_segments
                    angle_1 = (segment + 1) * half_pi / arc_segments


                    def corner_point(
                        radius: float,
                        angle: float,
                        z: float,
                    ) -> tuple[float, float]:
                        return self.project(
                            side * (STAND_CORNER_X + radius * math.cos(angle)),
                            STAND_FRONT_Y - radius * math.sin(angle),
                            z,
                        )


                    inner_0 = corner_point(inner_radius, angle_0, seat_z)
                    inner_1 = corner_point(inner_radius, angle_1, seat_z)
                    outer_0 = corner_point(outer_radius, angle_0, seat_z)
                    outer_1 = corner_point(outer_radius, angle_1, seat_z)
                    low_0 = corner_point(inner_radius, angle_0, previous_z)
                    low_1 = corner_point(inner_radius, angle_1, previous_z)


                    self._cache_stand_quad(
                        STAND_RISER,
                        (low_0, low_1, inner_1, inner_0),
                    )
                    self._cache_stand_quad(
                        STAND_TREAD,
                        (inner_0, inner_1, outer_1, outer_0),
                    )
                    self._cache_stand_segment(
                        STAND_EDGE, inner_0, inner_1, 0.88
                    )


                # Escada central no canto, alinhada em todas as filas.
                aisle_angle = math.pi * 0.25
                aisle_inner = corner_point(
                    inner_radius, aisle_angle, seat_z + 0.015
                )
                aisle_outer = corner_point(
                    outer_radius, aisle_angle, seat_z + 0.015
                )
                self._cache_stand_segment(
                    STAND_RAIL, aisle_inner, aisle_outer, 0.90
                )


                if self._crowd_specs is not None:
                    places = 15 + row * 3
                    spectator_radius = inner_radius + STAND_TREAD_DEPTH * 0.48
                    for place in range(places):
                        angle = (place + 0.5) * half_pi / places
                        if abs(angle - aisle_angle) < 0.075:
                            continue
                        if (place * 5 + row * 13) % 31 in (0, 1):
                            continue
                        world_x = side * (
                            STAND_CORNER_X
                            + spectator_radius * math.cos(angle)
                        )
                        world_y = (
                            STAND_FRONT_Y
                            - spectator_radius * math.sin(angle)
                        )
                        self._draw_spectator(
                            world_x,
                            world_y,
                            seat_z,
                            place * 11 + row * 19 + (3 if side > 0 else 0),
                        )


            rail_radius = (
                (STAND_ROWS - 1) * STAND_ROW_DEPTH
                + STAND_TREAD_DEPTH * 0.52
            )
            rail_z = 0.30 + (STAND_ROWS - 1) * STAND_ROW_RISE + 0.62
            rail_points = []
            for segment in range(19):
                angle = segment * half_pi / 18.0
                rail_points.append(
                    (
                        side * (
                            STAND_CORNER_X
                            + rail_radius * math.cos(angle)
                        ),
                        STAND_FRONT_Y - rail_radius * math.sin(angle),
                        rail_z,
                    )
                )
            self._cache_stand_world_polyline(
                STAND_RAIL, rail_points, 1.42
            )


    def _draw_touchline_stand(self, side: float) -> None:
        """Bancada lateral com os mesmos módulos da bancada de fundo."""
        sections = 6
        y_start = STAND_FRONT_Y
        y_end = 41.5
        section_length = (y_end - y_start) / sections
        aisle_centers = tuple(
            y_start + section * section_length
            for section in range(1, sections)
        )
        aisle_half_width = 0.64


        for row in reversed(range(STAND_ROWS)):
            inner_distance = row * STAND_ROW_DEPTH
            outer_distance = inner_distance + STAND_TREAD_DEPTH
            inner_x = side * (STAND_CORNER_X + inner_distance)
            outer_x = side * (STAND_CORNER_X + outer_distance)
            seat_z = 0.30 + row * STAND_ROW_RISE
            previous_z = max(0.0, seat_z - 0.38)


            low_0 = self.project(inner_x, y_start, previous_z)
            low_1 = self.project(inner_x, y_end, previous_z)
            inner_0 = self.project(inner_x, y_start, seat_z)
            inner_1 = self.project(inner_x, y_end, seat_z)
            outer_0 = self.project(outer_x, y_start, seat_z)
            outer_1 = self.project(outer_x, y_end, seat_z)


            self._cache_stand_quad(
                STAND_RISER,
                (low_0, low_1, inner_1, inner_0),
            )
            self._cache_stand_quad(
                STAND_TREAD,
                (inner_0, inner_1, outer_1, outer_0),
            )


            self._cache_stand_world_polyline(
                STAND_EDGE,
                [(inner_x, y_start, seat_z), (inner_x, y_end, seat_z)],
                0.90,
            )


            # Arestas curtas das escadas; não há placas de outra cor.
            for aisle_y in aisle_centers:
                stair_inner = self.project(
                    inner_x, aisle_y, seat_z + 0.015
                )
                stair_outer = self.project(
                    outer_x, aisle_y, seat_z + 0.015
                )
                self._cache_stand_segment(
                    STAND_RAIL, stair_inner, stair_outer, 0.88
                )


            if self._crowd_specs is not None:
                spectator_x = side * (
                    STAND_CORNER_X
                    + inner_distance
                    + STAND_TREAD_DEPTH * 0.48
                )
                places = 126
                for place in range(places):
                    spectator_y = y_start + 0.8 + place * (
                        (y_end - y_start - 1.6) / (places - 1)
                    )
                    if any(
                        abs(spectator_y - aisle_y) < aisle_half_width + 0.22
                        for aisle_y in aisle_centers
                    ):
                        continue
                    if (place * 9 + row * 7) % 31 in (0, 1, 2):
                        continue
                    self._draw_spectator(
                        spectator_x,
                        spectator_y,
                        seat_z,
                        place * 5 + row * 17 + (2 if side > 0 else 5),
                    )


        rail_x = side * (
            STAND_CORNER_X
            + (STAND_ROWS - 1) * STAND_ROW_DEPTH
            + STAND_TREAD_DEPTH * 0.52
        )
        rail_z = 0.30 + (STAND_ROWS - 1) * STAND_ROW_RISE + 0.62
        self._cache_stand_world_polyline(
            STAND_RAIL,
            [(rail_x, y_start, rail_z), (rail_x, y_end, rail_z)],
            1.42,
        )
        for section in range(sections + 1):
            yy = y_start + section * section_length
            self._cache_stand_world_polyline(
                STAND_RAIL,
                [(rail_x, yy, rail_z - 0.55), (rail_x, yy, rail_z)],
                1.0,
            )


    def _draw_world_promotion_boards(self):
        # No ads or commercial stadium panels in this release.
        return


    def _draw_pitch(self) -> None:
        far_y, near_y = -3.0, 32.0
        width = 34.0
        stripes = 12
        for index in range(stripes):
            y0 = far_y + (near_y - far_y) * index / stripes
            y1 = far_y + (near_y - far_y) * (index + 1) / stripes
            p1 = self.project(-width, y0, 0.0)
            p2 = self.project(width, y0, 0.0)
            p3 = self.project(width, y1, 0.0)
            p4 = self.project(-width, y1, 0.0)
            if index % 2:
                Color(0.075, 0.39, 0.18, 1.0)
            else:
                Color(0.06, 0.33, 0.145, 1.0)
            Triangle(points=[*p1, *p2, *p3])
            Triangle(points=[*p1, *p3, *p4])


        # Limites do meio-campo visível.
        Color(0.92, 0.96, 0.88, 0.82)
        self._world_polyline([(-34.0, 0.0, 0.012), (34.0, 0.0, 0.012)], width=1.3)
        self._world_polyline([(-34.0, 0.0, 0.012), (-34.0, 32.0, 0.012)], width=1.1)
        self._world_polyline([(34.0, 0.0, 0.012), (34.0, 32.0, 0.012)], width=1.1)


        for side in (-1, 1):
            corner_x = side * 34.0
            Color(0.94, 0.96, 0.91, 1)
            self._world_polyline([(corner_x, 0, 0), (corner_x, 0, 1.5)], width=1.4)
            Color(1.0, 0.77, 0.12, 1)
            Triangle(points=[*self.project(corner_x, 0, 1.5),
                             *self.project(corner_x - side * 0.60, 0, 1.34),
                             *self.project(corner_x, 0, 1.12)])
            Color(0.92, 0.96, 0.88, 0.82)
            self._world_polyline([(corner_x - side * math.cos(i * math.pi / 32),
                                   math.sin(i * math.pi / 32), 0.015) for i in range(17)], width=1.0)

        # Grande área, pequena área e marca de penálti em medidas reais.
        Color(0.92, 0.96, 0.88, 0.82)
        self._world_polyline(
            [(-20.16, 0.0, 0.01), (-20.16, 16.5, 0.01), (20.16, 16.5, 0.01), (20.16, 0.0, 0.01)],
            width=1.3,
        )
        self._world_polyline(
            [(-9.16, 0.0, 0.012), (-9.16, 5.5, 0.012), (9.16, 5.5, 0.012), (9.16, 0.0, 0.012)],
            width=1.1,
        )


        # Meia-lua da grande área: raio de 9,15 m a partir da marca de
        # penálti, mostrando apenas o arco que fica fora da área.
        penalty_radius = 9.15
        area_depth = 16.5
        penalty_y = 11.0
        start_angle = math.asin((area_depth - penalty_y) / penalty_radius)
        penalty_arc = []
        for index in range(49):
            angle = start_angle + (math.pi - 2.0 * start_angle) * index / 48.0
            penalty_arc.append(
                (
                    penalty_radius * math.cos(angle),
                    penalty_y + penalty_radius * math.sin(angle),
                    0.014,
                )
            )
        self._world_polyline(penalty_arc, width=1.25)


        px, py = self.project(0.0, 11.0, 0.015)
        Color(0.94, 0.97, 0.90, 0.9)
        Ellipse(pos=(px - 3.0, py - 2.0), size=(6.0, 4.0))


    def _world_polyline(self, points: Iterable[tuple[float, float, float]], width: float = 1.0) -> None:
        flat: list[float] = []
        for point in points:
            flat.extend(self.project(*point))
        Line(points=flat, width=width)


    def _net_displacement(self, surface: str, u: float, v: float) -> float:
        total = 0.0
        for ripple in self.ripples:
            if ripple.surface != surface:
                continue
            du = (u - ripple.u) * (5.2 if surface == "back" else 4.3)
            dv = (v - ripple.v) * (4.2 if surface == "back" else 4.6)
            distance = math.sqrt(du * du + dv * dv)
            # A perturbação demora alguns centésimos a chegar a cada nó. Isso
            # cria uma onda que se propaga pela malha, em vez de toda a rede
            # mudar de forma no mesmo frame.
            local_time = ripple.age - distance * 0.038
            if local_time <= 0.0:
                continue
            local = math.exp(-distance * distance * 0.62)
            decay = math.exp(-local_time * 2.75)
            spring = math.sin(local_time * 14.2 - distance * 0.72)
            # O primeiro movimento é para trás; o pequeno retorno negativo
            # dá peso elástico à rede sem a fazer atravessar os postes.
            response = 0.78 * spring + 0.22 * math.sin(local_time * 8.0)
            total += ripple.amplitude * local * decay * response
        return total


    def _net_point(self, surface: str, u: float, v: float) -> tuple[float, float]:
        if self.goal_net_style.structure=='rounded':
            from net_presentation import ensure
            return self.project(*ensure(self).sample(surface,u,v))
        if self.goal_net_style.structure=="box":
            from goal_nets import box_point
            return box_point(self,surface,u,v)
        hw = self.goal_half_width
        # No véu principal, v percorre primeiro o pequeno teto horizontal e só
        # depois a diagonal até ao relvado. Nas laterais, u segue esse mesmo
        # perfil e v é a fração da altura disponível. As superfícies partilham
        # as deformações nas costuras, pelo que nunca se abrem com o impacto.
        if surface == "back":
            base_y, base_z = self._veil_profile(v)
            back = self._net_displacement("back", u, v)
            physical_v = base_z / self.goal_height
            left = self._net_displacement("left", v, physical_v) * math.pow(
                1.0 - u, 3.0
            )
            right = self._net_displacement("right", v, physical_v) * math.pow(
                u, 3.0
            )
            return self.project(
                -hw + self.goal_width * u - left + right,
                base_y - back * 0.92,
                base_z + back * 0.28,
            )


        if surface == "left":
            base_y, top_z = self._veil_profile(u)
            physical_v = (top_z / self.goal_height) * v
            side = self._net_displacement("left", u, physical_v)
            edge_blend = u + (1.0 - u) * math.pow(v, 3.0)
            back = self._net_displacement("back", 0.0, u) * edge_blend
            return self.project(
                -hw - side,
                base_y - back * 0.92,
                top_z * v + back * 0.28,
            )


        if surface == "right":
            base_y, top_z = self._veil_profile(u)
            physical_v = (top_z / self.goal_height) * v
            side = self._net_displacement("right", u, physical_v)
            edge_blend = u + (1.0 - u) * math.pow(v, 3.0)
            back = self._net_displacement("back", 1.0, u) * edge_blend
            return self.project(
                hw + side,
                base_y - back * 0.92,
                top_z * v + back * 0.28,
            )


        raise ValueError(f"Unknown net surface: {surface}")


    def _draw_goal_net(self) -> None:
        from net_presentation import ensure,ball_position
        from net_render import NetRenderer
        cloth=ensure(self)
        low=math.dist(self.project(-self.goal_half_width,0,0),self.project(self.goal_half_width,0,0))<160
        key=(id(cloth),self.goal_net_style.mesh,low)
        if getattr(self,'_net_render_key',None)!=key:
            self._net_renderer=NetRenderer(cloth,self.goal_net_style.mesh,low);self._net_render_key=key
        ball=ball_position(self) if self.result_text=='GOAL!' and cloth.contact else None
        from goal_projection import projector
        self._net_renderer.draw(self.canvas,projector(*self.camera_values()),(self.pos,self.size,self.desktop_windows),ball)

    def _draw_net_foreground(self):
        renderer=getattr(self,'_net_renderer',None)
        if renderer is not None and renderer.cloth.contact and self.result_text=='GOAL!':
            from net_presentation import ball_position
            renderer.draw(self.canvas,self.project,(self.pos,self.size,self.desktop_windows),ball_position(self),foreground=True)


    def _draw_net_surface(self, surface: str, u_steps: int, v_steps: int) -> None:
        for iu in range(u_steps + 1):
            u = iu / u_steps
            points: list[float] = []
            for iv in range(v_steps + 1):
                v = iv / v_steps
                points.extend(self._net_point(surface, u, v))
            Line(points=points, width=0.60 if self.desktop_windows else 0.82)
        for iv in range(v_steps + 1):
            v = iv / v_steps
            points = []
            for iu in range(u_steps + 1):
                u = iu / u_steps
                points.extend(self._net_point(surface, u, v))
            Line(points=points, width=0.60 if self.desktop_windows else 0.82)


    def _draw_side_net(self, surface: str) -> None:
        """Malha lateral ortogonal: fios verticais e horizontais no mundo."""
        mesh_size = 0.24


        # Fios verticais, distribuídos uniformemente em profundidade.
        depth_steps = math.ceil(self.goal_net_depth / mesh_size)
        for depth_index in range(depth_steps + 1):
            depth = self.goal_net_depth * depth_index / depth_steps
            y = -depth
            top_z = self._veil_height_at_y(y)
            if top_z < 0.01:
                continue
            u = self._veil_amount_at_y(y)
            vertical_steps = max(1, math.ceil(top_z / mesh_size))
            points: list[float] = []
            for height_index in range(vertical_steps + 1):
                z = top_z * height_index / vertical_steps
                points.extend(self._net_point(surface, u, z / top_z))
            Line(points=points, width=0.60 if self.desktop_windows else 0.82)


        # Fios horizontais: cada um termina quando encontra a queda do véu.
        # Ao contrário da parametrização anterior, não acompanham a diagonal.
        height_steps = math.ceil(self.goal_height / mesh_size)
        for height_index in range(height_steps + 1):
            z = self.goal_height * height_index / height_steps
            if z < 1e-8:
                # A última fiada acompanha também a folga pousada no relvado.
                max_depth = self.goal_net_depth
            else:
                max_depth = self._veil_depth_at_height(z)
            horizontal_steps = max(1, math.ceil(max_depth / mesh_size))
            points = []
            for depth_index in range(horizontal_steps + 1):
                depth = max_depth * depth_index / horizontal_steps
                y = -depth
                top_z = self._veil_height_at_y(y)
                u = self._veil_amount_at_y(y)
                v = z / top_z if top_z > 1e-8 else 0.0
                points.extend(self._net_point(surface, u, clamp(v, 0.0, 1.0)))
            Line(points=points, width=0.60 if self.desktop_windows else 0.82)


    def _draw_goal_frame(self) -> None:
        from goal_nets import draw_box_frame,draw_rear_supports,draw_front_frame
        if self.goal_net_style.structure=='box':draw_box_frame(self)
        else:draw_rear_supports(self);draw_front_frame(self)

    def _draw_desktop_goal_frame(self):
        from goal_nets import draw_front_frame
        draw_front_frame(self)

    def _retro_renderer(self):
        if not hasattr(self,'_retro_sprites'):
            from retro_sprites import RetroSprites
            self._retro_sprites=RetroSprites()
        return self._retro_sprites

    def _draw_field_players(self) -> None:
        """Approved sprites at the exact existing actor/collision positions."""
        from retro_sprites import field_pose, kit_palette, PLAYER_HEIGHT_METRES
        renderer=self._retro_renderer()
        player_kit,opponent_kit=self._match_outfield_kits()
        actors=self.field_players+self.buildup_actors
        renderer.clear_field({id(player) for player in actors})
        from celebrations import active
        celebrating=active(self)
        for player in sorted(actors,key=lambda item:item.y):
            if celebrating and player.team=='attacker':continue
            x,y=self._field_player_position(player)
            target_x=self.ball.x if self.ball.active or self.state==self.STATE_BUILDUP else self.shot_origin_x
            target_y=self.ball.y if self.ball.active or self.state==self.STATE_BUILDUP else self.shot_origin_y
            left=self.project(target_x,target_y,0.)[0]<self.project(x,y,0.)[0]
            kit=opponent_kit if player.team=='defender' else player_kit
            renderer.draw(self,id(player),'players',field_pose(self,player,left),
                          (x,y,0.),PLAYER_HEIGHT_METRES,kit_palette(kit))


    def _draw_player(self) -> None:
        """Desenha o avançado junto à origem variável do remate."""
        from celebrations import active,draw
        if active(self):
            draw(self);return
        # Eixo frontal aponta do local do remate para o ponto escolhido.
        facing_x=0. if self.current_opportunity is not None and self.state in (self.STATE_BUILDUP,self.STATE_AIMING) else self.aim_x
        direction_x = facing_x - self.shot_origin_x
        direction_y = -self.shot_origin_y
        direction_size = max(0.001, math.hypot(direction_x, direction_y))
        forward_x = direction_x / direction_size
        forward_y = direction_y / direction_size
        side_x, side_y = -forward_y, forward_x


        # O jogador começa atrás da bola e termina o gesto depois
        # do contacto. O apoio mantém-se plantado enquanto a perna remata.
        is_header = self.shot_type == "header"
        distance_from_ball = 0.18 if is_header else 0.52
        player_x = self.shot_origin_x - forward_x * distance_from_ball * PLAYER_SCALE
        player_y = self.shot_origin_y - forward_y * distance_from_ball * PLAYER_SCALE
        if self.state==self.STATE_BUILDUP:
            player_y+=2.*(1.-self.buildup_progress)
        if self.current_opportunity is not None and self.state in (self.STATE_BUILDUP,self.STATE_AIMING):
            sx,sy=self.project(player_x,player_y,.03)
            Color(.30,.91,.65,.95);Line(ellipse=(sx-9,sy-3,18,6),width=1.2)
        from retro_sprites import hero_pose,kit_palette,PLAYER_HEIGHT_METRES
        player_kit,_=self._match_outfield_kits()
        facing=self.project(player_x+forward_x,player_y+forward_y,0.)[0]<self.project(player_x,player_y,0.)[0]
        joint=None;target=None
        renderer=self._retro_renderer();pose=hero_pose(self,facing)
        if is_header and self.state!=self.STATE_BUILDUP:
            from heading_animation import root_target
            lead=self.ball.radius
            contact=self.project(self.shot_origin_x-forward_x*lead,self.shot_origin_y-forward_y*lead,HEADER_BALL_HEIGHT)
            target=root_target(self,renderer,pose,(player_x,player_y,0.),contact)
        renderer.draw(self,'hero','players',pose,(player_x,player_y,0.),PLAYER_HEIGHT_METRES,
                      kit_palette(player_kit),joint=joint,target=target)


    def _draw_goalkeeper(self) -> None:
        from retro_sprites import keeper_pose,kit_palette,PLAYER_HEIGHT_METRES
        renderer=self._retro_renderer()
        world_pose=self._goalkeeper_world_pose()
        right=self.project(self.goalkeeper_x+self.goalkeeper_dive_sign,GOALKEEPER_Y,0.)[0]>=self.project(self.goalkeeper_x,GOALKEEPER_Y,0.)[0]
        selection=keeper_pose(self,right)
        shirt,shorts=self._goalkeeper_kit()
        colours=kit_palette((shirt,shorts,shirt,(.94,.96,.88,1.)))
        target=None;joint=None;rotation=0.;vertical_scale=1.
        if self.goalkeeper_holding:
            # Foreshorten a forward fall, never roll the frontal sprite sideways.
            joint=('wrist_0','wrist_1')
            target=self.project(*tuple((a+b)/2 for a,b in zip(world_pose['hand_l'],world_pose['hand_r'])))
            fall=clamp((self.goalkeeper_catch_age-.12)/.65,0.,1.)
            vertical_scale=1.-.62*fall*fall*(3.-2.*fall)
        elif selection.state=='TIP_OVER' and self.goalkeeper_tip_age<.25:
            joint='wrist_1';target=self.project(*self.goalkeeper_tip_contact)
        elif self.goalkeeper_is_diving and selection.state!='RECOVER':
            joint='hip'
            target=self.project(*tuple((a+b)/2 for a,b in zip(world_pose['hip_l'],world_pose['hip_r'])))
        renderer.draw(self,'keeper','goalkeeper',selection,
                      (self.goalkeeper_x,GOALKEEPER_Y,0.),PLAYER_HEIGHT_METRES,
                      colours,joint=joint,target=target,rotation=rotation,vertical_scale=vertical_scale)


    def _ball_behind_keeper(self):
        # Resting/scored balls keep their depth. A secured glove catch stays
        # in front of the keeper; activity is not a painter-order criterion.
        from net_presentation import ball_position
        return not self.goalkeeper_holding and ball_position(self)[1] < GOALKEEPER_Y-self.ball.radius

    def _draw_ball(self) -> None:
        celebration=getattr(self,'goal_celebration',None)
        from celebrations import has_ball,active
        if has_ball(self) and active(self):return
        ball = self.ball
        from net_presentation import ball_position
        x,y,z=ball_position(self)
        bx, by = self.project(x,y,z)
        ground_x, ground_y = self.project(x,y,0.01)
        scale = self.pixels_per_meter(x,y,z)
        radius = max(3.5 if self.desktop_windows else 6.0, ball.radius * scale)


        Color(0.01, 0.025, 0.018, 0.40)
        Ellipse(pos=(ground_x - radius * 1.15, ground_y - radius * 0.35), size=(radius * 2.3, radius * 0.70))
        from retro_props import ball as draw_ball_sprite
        draw_ball_sprite(self,bx,by,radius)
        self._draw_net_foreground()


    def _draw_aim_marker(self) -> None:
        if self.view != "shot" or self.state != self.STATE_AIMING:
            return
        center = self.project(self.aim_x, 0.0, self.aim_z)
        Color(1.0, 1.0, 1.0, 0.88)
        Line(circle=(center[0], center[1], 11.0), width=1.4)
        Line(points=[center[0] - 16, center[1], center[0] + 16, center[1]], width=1.0)
        Line(points=[center[0], center[1] - 16, center[0], center[1] + 16], width=1.0)


        # Barra de força.
        bar_x = self.right - 57
        bar_y = self.y + 35
        bar_h = 125
        Color(0.02, 0.05, 0.06, 0.78)
        Rectangle(pos=(bar_x - 8, bar_y - 8), size=(28, bar_h + 16))
        Color(0.18, 0.24, 0.23, 1.0)
        Rectangle(pos=(bar_x, bar_y), size=(12, bar_h))
        Color(1.0 - self.power * 0.65, 0.38 + self.power * 0.55, 0.16, 1.0)
        Rectangle(pos=(bar_x, bar_y), size=(12, bar_h * self.power))


    def _draw_hud(self) -> None:
        if self.view != "shot":
            return
        if self.shot_context == "match" and self.match_home and self.match_away:
            self._draw_match_overlay()
            stats = ""
        elif self.shot_context == "training":
            stats = (
                f"TRAINING     SHOT {4 - self.training_shots_left}/3"
                f"     GOALS {self.training_goals}     STAMINA {self.career.stamina:.1f}/20"
            )
        else:
            accuracy = (self.goals / self.attempts * 100.0) if self.attempts else 0.0
            stats = (
                f"SHOTS  {self.attempts:02d}     GOALS  {self.goals:02d}     "
                f"SAVES  {self.saves:02d}     ACCURACY  {accuracy:4.1f}%"
            )
        if stats:
            Color(0.015, 0.035, 0.05, 0.82)
            Rectangle(pos=(self.x + 18, self.top - 74), size=(self.width - 36, 55))
            self._draw_text(
                stats,
                self.x + 36,
                self.top - 47,
                font_size=max(14, int(self.height * 0.025)),
                color=(0.91, 0.96, 0.98, 1.0),
                max_width=self.width - 72,
            )


        if self.shot_context == "match" and self.state == self.STATE_AIMING:
            timer_x, timer_y, timer_width, timer_height = self._shot_timer_bounds()
            ratio = clamp(
                self.shot_time_left / max(0.01, self.shot_time_limit), 0.0, 1.0
            )
            urgent = self.shot_time_left <= max(.45,self.shot_time_limit*.3)
            Color(0.01, 0.025, 0.03, 0.94)
            Rectangle(pos=(timer_x, timer_y), size=(timer_width, timer_height))
            timer_color = (
                (1.0, 0.16, 0.10, 1.0)
                if urgent
                else (1.0 - ratio * 0.58, 0.30 + ratio * 0.62, 0.14, 1.0)
            )
            Color(*timer_color)
            Rectangle(
                pos=(timer_x + dp(2), timer_y + dp(2)),
                size=((timer_width - dp(4)) * ratio, dp(3)),
            )
            Color(0.92, 0.98, 0.95, 0.92)
            Line(rectangle=(timer_x, timer_y, timer_width, timer_height), width=1.2)
            self._draw_text(
                f"TIME TO SHOOT   {self.shot_time_left:0.1f} s",
                timer_x + timer_width / 2,
                timer_y + timer_height * 0.57,
                dp(11),
                (1.0, 1.0, 1.0, 1.0),
                "center",
                max_width=timer_width - 18,
            )


        if self.shot_context=='training' and self.state==self.STATE_AIMING and self.current_opportunity is None:
            from player_development import NAMES
            self._draw_text(NAMES[self.career.training_focus],self.center_x,self.y+dp(38),max(11,int(self.height*.022)),(.94,.98,.91,1),'center',max_width=self.width-dp(100))
        if self.current_opportunity is not None and self.state in (self.STATE_BUILDUP,self.STATE_AIMING):
            label=OPPORTUNITY_TEXT[self.current_opportunity.kind][0]
            status='BUILD-UP' if self.state==self.STATE_BUILDUP else 'BALL RECEIVED — AIM AND SHOOT'
            if self.current_opportunity.kind in ('free_kick','penalty') and self.state==self.STATE_AIMING:status='AIM AND SHOOT'
            self._draw_text(self.i18n.tr(label)+' · '+self.i18n.tr(status),self.center_x,self.y+dp(38),max(11,int(self.height*.022)),(.94,.98,.91,1),'center',max_width=self.width-dp(100),localize=False)

        if self.state == self.STATE_AIMING:
            action = (
                "PENALTY"
                if self.shot_type == "penalty"
                else "FREE KICK" if self.shot_type == "free_kick"
                else "HEADER" if self.shot_type == "header" else "KICK"
            )
            hint = (
                f"TYPE: {action}   |   SPACE: SHOOT   |   "
                "ARROWS/WASD: AIM   |   C: AUTO   |   R: RESET"
            )
            if edition.is_world():hint='Tap to shoot at the moving marker.' if self.shot_context=='match' else 'Tap the goal to aim and shoot.'
            self._draw_text(
                hint,
                self.center_x,
                self.y + 18,
                font_size=max(11, int(self.height * 0.018)),
                color=(0.83, 0.90, 0.90, 0.88),
                anchor="center",
                max_width=self.width-dp(32),
            )


        if self.result_text:
            pulse = 1.0 + 0.035 * math.sin(self.state_age * 11.0)
            self._draw_text(
                self.result_text,
                self.center_x,
                self.y + self.height * 0.48,
                font_size=int(max(34, self.height * 0.075) * pulse),
                color=self.result_color,
                anchor="center",
                max_width=self.width-dp(32),
            )
            self._draw_text(
                "TAP TO CONTINUE",
                self.center_x,
                self.y + self.height * 0.405,
                font_size=max(12, int(self.height * 0.020)),
                color=(0.90, 0.94, 0.94, 0.88),
                anchor="center",
                max_width=self.width-dp(32),
            )


    def _draw_text(
        self,
        text: str,
        x: float,
        y: float,
        font_size: int,
        color: tuple[float, float, float, float],
        anchor: str = "left",
        max_width: Optional[float] = None,
        localize: bool = True,
    ) -> None:
        text = self.i18n.tr(text) if localize else str(text)
        font_name = self.i18n.font(text)
        chosen_size = max(8, int(font_size))
        while True:
            cache_key = (text, chosen_size, tuple(color), font_name)
            texture = self._text_texture_cache.get(cache_key)
            if texture is None:
                label = CoreLabel(text=text, font_size=chosen_size, color=color, font_name=font_name)
                label.refresh()
                texture = label.texture
                if len(self._text_texture_cache) >= 160:
                    self._text_texture_cache.clear()
                self._text_texture_cache[cache_key] = texture
            if max_width is None or texture.width <= max_width or chosen_size <= 8:
                break
            chosen_size -= 1
        if max_width is not None and texture.width > max_width:
            # Even the minimum font can overflow with edited or long club names.
            label = CoreLabel(text=text, font_size=chosen_size, color=color, font_name=font_name,
                              text_size=(max(1, max_width), None), shorten=True,
                              shorten_from="right", max_lines=1)
            label.refresh()
            texture = label.texture
        if anchor == "center":
            position = (x - texture.width / 2.0, y - texture.height / 2.0)
        elif anchor == "right":
            position = (x - texture.width, y - texture.height / 2.0)
        else:
            position = (x, y - texture.height / 2.0)
        Color(1.0, 1.0, 1.0, 1.0)
        Rectangle(texture=texture, pos=position, size=texture.size)




class StrikerApp(App):
    title = "Scorer World" if edition.is_world() else "Scorer"


    def _flush_usage(self):
        if self.root is not None:
            self.root.usage.flush_async()
            board=self.root.leaderboard
            def completed():
                def show(_):
                    if self.root is None:return
                    if self.root.view=='leaderboard' and not board.approved_seasons and not board.pending_withdrawal:
                        board.refresh_division(board.division,lambda:Clock.schedule_once(lambda _:self.root.draw() if self.root else None,0))
                    else:self.root.draw()
                Clock.schedule_once(show,0)
            board.flush_approved(completed)

    def _check_app_update(self):
        gate=getattr(self.root,'_update_gate',None) if self.root else None
        if gate:gate.check()

    def on_start(self):
        self._check_app_update()
        self._update_check_event=Clock.schedule_interval(lambda _:self._check_app_update() if self.root and self.root.view in ('start','hub','offers','world') else None,900)
        if self.root is not None:
            from goal_audio import preload
            preload(self.root)
            self.root.usage.begin_session()
            self.root.usage.flush_async()
        self._usage_flush_event=Clock.schedule_interval(lambda _:StrikerApp._flush_usage(self),10)

    def on_pause(self):
        if self.root is not None:
            self.root.usage.pause_session()
            if self.root._career_started and self.root.career.save() is False:self.root.usage.record('save_failures')
            self.root.usage.flush_async()
        return True

    def on_resume(self):
        self._check_app_update()
        if self.root is not None:
            self.root.usage.begin_session()
            self.root.usage.flush_async()
        if self.root and edition.is_world():
            # A system-language change must not discard partially typed names.
            editable=[(w.text,w.cursor,w.focus) for w in self.root.walk()
                      if isinstance(w,TextInput) and not w.readonly]
            if self.root._country_popup is not None:self.root._country_popup.dismiss()
            self.root.i18n.refresh_system(phone_locale_tag(platform == 'android'))
            self.root._text_texture_cache.clear()
            self.root.draw()
            fields=[w for w in self.root.walk() if isinstance(w,TextInput) and not w.readonly]
            if len(fields)==len(editable):
                for field,(text,cursor,focus) in zip(fields,editable):
                    field.text=text;field.cursor=cursor;field.focus=focus

    def on_stop(self):
        update_event=getattr(self,'_update_check_event',None)
        if update_event:update_event.cancel()
        gate=getattr(self.root,'_update_gate',None) if self.root else None
        if gate:gate.close()
        event=getattr(self,'_usage_flush_event',None)
        if event is not None:event.cancel()
        if self.root is not None:
            self.root.usage.end_session()
            if self.root._career_started and self.root.career.save() is False:self.root.usage.record('save_failures')
            self.root.usage.flush_async()

    def build(self):
        force_android_landscape()
        game=StrikerGame()
        if platform=='android' and edition.is_world() and release_settings.is_production():
            from update_ui import UpdateGate
            game._update_gate=UpdateGate(self,Path(self.user_data_dir)/'version-policy-cache.json')
        return game




if __name__ == "__main__":
    StrikerApp().run()