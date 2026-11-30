from match_moments import TEXT as MOMENT_TEXT, clean_moments
"""Responsive, touch-friendly career menus for the original Kivy game."""
from career import EUROPE_PYRAMID_DEPTH, WORLD_COUNTRIES
from coach import STYLES as COACH_STYLES, conversation_text, REQUIRED as COACH_REQUIRED
from domestic_rules import uses_simplified_model, table_zones
from kivy.graphics import Color, RoundedRectangle, Rectangle, Line, Triangle
from kivy.core.image import Image as CoreImage
from kivy.core.text import Label as CoreLabel
from kivy.clock import Clock
from kivy.metrics import dp, sp, Metrics
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget
from kivy.uix.progressbar import ProgressBar
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.image import Image
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.modalview import ModalView
from kivy.core.window import Window
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
import math
import edition
import release_settings
from localization import current, using, LANGUAGES
from ui_localization import LocalizedText, localized_call, LocalizedInput as TextInput, LocalizedPopup

def build_label():
    from app_updates import installed_version
    name=getattr(release_settings,'VERSION_NAME','dev')
    code=installed_version()
    return f'v{name} ({code})' if code>0 else 'v'+name


INK = (0.91, 0.96, 0.95, 1)
MUTED = (0.58, 0.72, 0.72, 1)
GREEN = (0.30, 0.91, 0.65, 1)
ZONE_COLOURS={'promotion':GREEN,'playoff':(1,.78,.30,1),'relegation':(1,.42,.40,1)}
MENU_VIEWS = frozenset(('club','development','newspaper','coach','title_coach','private_coach','lifestyle','shopping','possessions','collection', 'offers','contract_meeting', 'hub', 'training', 'standings', 'scorers', 'calendar', 'agent', 'world', 'splash', 'start', 'profile', 'privacy', 'help', 'upgrade', 'editor', 'world_country', 'world_league', 'language', 'leaderboard','data_notice','family','record_safety','competitions','competition'))
MENU_ERROR_PREFIXES = ('Unable ', 'Could not ', 'Enter a name', 'A scorer already', 'Choose a valid', 'Player creation is only')



class FlowLabel(LocalizedText, Label):
    def __init__(self, **kwargs):
        kwargs.setdefault('color', INK)
        kwargs.setdefault('font_size', sp(15))
        kwargs.setdefault('halign', 'left')
        super().__init__(size_hint_y=None, valign='middle', **kwargs)
        self.bind(width=self._wrap, texture_size=self._height)
        self._wrap()

    def _wrap(self, *_):
        self.text_size = (max(dp(1), self.width), None)

    def _height(self, *_):
        self.height = max(dp(24), self.texture_size[1] + dp(4))


class TouchButton(LocalizedText, Button):
    def __init__(self, text, callback, accent=False, **kwargs):
        self._accent = accent
        super().__init__(text=text, size_hint_y=None, height=dp(52),
                         font_size=sp(14), bold=True, color=INK, disabled_color=(0.60, 0.63, 0.64, 1),
                         background_normal='', background_down='', background_disabled_normal='',
                         background_color=(0, 0, 0, 0),
                         halign='center', valign='middle', **kwargs)
        with self.canvas.before:
            Color(0.02, 0.04, 0.09, 1)
            self._base = Rectangle()
            self._light_color = Color(0.4, 0.62, 0.65, 1)
            self._bevel = Rectangle()
            self._face_color = Color(0.10, 0.25, 0.29, 1)
            self._face = Rectangle()
        self.bind(width=self._fit, texture_size=self._fit)
        self.bind(pos=self._relief, size=self._relief, state=self._relief, disabled=self._relief)
        self.bind(on_release=lambda *_: callback())
        self._fit()
        self._relief()

    def _relief(self, *_):
        pressed = self.state == 'down'
        edge = dp(2)
        bottom = dp(2 if pressed else 5)
        face_height = max(1, self.height - dp(10))
        self._base.pos, self._base.size = self.pos, self.size
        self._bevel.pos = (self.x + edge, self.y + bottom)
        self._bevel.size = (max(1, self.width - 2 * edge), face_height + edge)
        self._face.pos = (self.x + 2 * edge, self.y + bottom)
        self._face.size = (max(1, self.width - 4 * edge), face_height)
        if self.disabled:
            self._light_color.rgba = (.32, .35, .43, 1)
            self._face_color.rgba = (.22, .24, .30, 1)
        elif self._accent:
            self._light_color.rgba = (.40, .83, .62, 1)
            self._face_color.rgba = (.12, .36 if pressed else .47, .31, 1)
        else:
            self._light_color.rgba = (.41, .53, .77, 1)
            self._face_color.rgba = (.12, .19 if pressed else .25, .40, 1)

    def _fit(self, *_):
        self.text_size = (max(dp(1), self.width - dp(24)), None)
        self.height = max(dp(52), self.texture_size[1] + dp(24))


class Card(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation='vertical', size_hint_y=None,
                         padding=dp(12), spacing=dp(6), **kwargs)
        self.bind(minimum_height=self.setter('height'))
        with self.canvas.before:
            Color(0.035, 0.10, 0.12, 1)
            self._background = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(14)])
        self.bind(pos=self._rect, size=self._rect)

    def _rect(self, *_):
        self._background.pos, self._background.size = self.pos, self.size

    def label(self, text, heading=False, muted=False, localize=True):
        label = FlowLabel(text=text, localize=localize, font_size=sp(18 if heading else 15),
                          bold=heading, color=GREEN if heading else MUTED if muted else INK)
        self.add_widget(label)
        return label


class CareerMenu(BoxLayout):
    def __init__(self, game, **kwargs):
        super().__init__(orientation='vertical', padding=dp(16), spacing=dp(12), **kwargs)
        self.game = game
        self._signature = None
        with self.canvas.before:
            Color(1, 1, 1, 1)
            self._stadium = Rectangle(texture=CoreImage('assets/menu_stadium.png').texture,
                                      pos=self.pos, size=self.size)
            self._stadium.texture.mag_filter = self._stadium.texture.min_filter = 'nearest'
            self._shade = Color(0.012, 0.035, 0.05, 0.62)
            self._background = RoundedRectangle(pos=self.pos, size=self.size, radius=[0])
        self.bind(pos=self._rect, size=self._rect)
        self.sync()

    def _rect(self, *_):
        self._background.pos, self._background.size = self.pos, self.size
        self._stadium.pos, self._stadium.size = self.pos, self.size

    def sync(self):
        self.pos, self.size = self.game.pos, self.game.size
        c = self.game.career
        from season_review import visible as review_visible
        signature = (review_visible(self.game),tuple(self.game.size) if self.game.view=='hub' else None, self.game.competition_key,self.game.competition_group,self.game.competition_page,self.game.competition_tab,self.game.competition_list_page,getattr(self.game,'standings_key',''),getattr(self.game,'standings_group',0),getattr(self.game,'standings_tab','auto'),getattr(self.game.leaderboard,'division',1),getattr(self.game.leaderboard,'category','season'),getattr(self.game.leaderboard,'career_enabled',False),self.game.leaderboard.status,self.game.leaderboard.enabled,self.game.leaderboard.pending_withdrawal,tuple(str(e) for e in self.game.leaderboard.entries),self.game.i18n.language, self.game.i18n.revision,getattr(self.game,'_contract_uid',''), self.game.view, self.game._world_available, self.game._career_mode, c.player_name, c.club_name, c.season, c.week,
                     str(c.life),c.matches, c.goals, c.stamina, c.morale, c.message, self.game.usage.enabled, self.game.usage_notice,
                     c.current_league.name, tuple(c.agent_offers),
                     self.game.training_completed, self.game.training_goals, c.world_unlocked, c.training_used_this_week, c.trained_this_week, c.training_shots_taken, c.training_session_goals, c.coach_meeting_required,str(c.title_events), str(c.coach_state), str(c.press_state), str(c.development),getattr(self.game,'development_tab','objectives'),
                     self.game.help_page,getattr(self.game,'_coach_focus_pick',None), self.game.editor_club_index, self.game.editor_key, self.game.world_country, self.game.world_league_key, c.alias_revision, self.game.reward_ad_status, Metrics.density, Metrics.fontscale, self._desktop_dashboard_available(),
                     (c.current_league.round_index, tuple(c.current_league.scorer_goals.items())) if self._desktop_dashboard_available() else None)
        if signature != self._signature:
            self._signature = signature
            self._build()

    def _desktop_dashboard_available(self):
        return bool(getattr(release_settings, 'DESKTOP_WINDOWS', False)) and self.game.width >= dp(780) and self.game.height >= dp(520)

    def action(self, name, value=None):
        if name=='season_decline':
            from season_sharing import decline
            if decline(self.game.career):self._signature=None
            elif hasattr(self.body,'error'):self.body.error.text=self.game.i18n.tr('Unable to save your career. Please try again.')
            self.game.draw();return
        if name=='season_review_done':
            from season_review import dismiss
            if dismiss(self.game.career):self._signature=None
            elif hasattr(self.body,'error'):self.body.error.text=self.game.i18n.tr('Unable to save your career. Please try again.')
            self.game.draw();return
        self.game._activate_ui(name, value)
        self.game.draw()

    def _button(self, label, action, value=None, accent=False):
        return TouchButton(label, lambda: self.action(action, value), accent, localize=action not in ('accept_offer','transfer','start_country','world_league'))

    @localized_call
    def _build(self):
        c = self.game.career
        if self.game.view != 'start':
            self.game.ads.entry_visible(False)
        self.clear_widgets()
        from season_review import visible as review_visible
        if review_visible(self.game):
            from season_review_ui import SeasonReviewScreen
            self.padding=self.spacing=0;self.scroll=None;self.body=SeasonReviewScreen(self);self.add_widget(self.body);return
        self._shade.a = 1 if self.game.view == 'splash' else 0.62
        if self.game.view=='newspaper':
            from newspaper_ui import NewspaperScreen
            self.padding=self.spacing=0;self.scroll=None;self.body=NewspaperScreen(self);self.add_widget(self.body);return
        if self.game.view in ('lifestyle','shopping','possessions','collection'):
            self.padding=dp(12);self.spacing=dp(6);self.scroll=None
            from lifestyle_ui import LifestyleScreen,CatalogueScreen,EstateScreen
            self.body=LifestyleScreen(self) if self.game.view=='lifestyle' else EstateScreen(self) if self.game.view=='possessions' else CatalogueScreen(self,owned=self.game.view=='collection');self.add_widget(self.body);return
        if self.game.view=='training':
            from training_ui import TrainingScreen
            self.padding=self.spacing=0;self.scroll=None;self.body=TrainingScreen(self);self.add_widget(self.body);return
        if self.game.view in ('coach','title_coach','private_coach'):
            from coach_ui import CoachScreen
            self.padding=self.spacing=0;self.scroll=None;self.body=CoachScreen(self);self.add_widget(self.body);return
        if self.game.view=='data_notice':
            self.padding=dp(16);self.spacing=dp(10);self.scroll=None;self.body=LaunchNotice(self);self.add_widget(self.body);return
        if self.game.view == 'language' and not edition.is_world():
            self.game.view='start'
        if self.game.view == 'language':
            self.padding=dp(8);self.spacing=dp(6);self.scroll=None
            self.body=LanguageScreen(self);self.add_widget(self.body);return
        if self.game.view in ('splash', 'start', 'profile'):
            self.padding = self.spacing = 0
            self.scroll = None
            self.body = (SplashScreen(self) if self.game.view == 'splash' else
                         PlayerScreen(self) if self.game.view == 'profile' else EntryScreen(self))
            self.add_widget(self.body)
            return
        if self.game.view == 'hub' and (self.game.width < dp(540) or self.game.height < dp(300)):
            from world_ui import CompactHub
            self.padding, self.spacing = dp(8), dp(4)
            self.scroll = None
            self.body = CompactHub(self)
            self.add_widget(self.body)
            return
        paged = self.game.view in ('standings', 'scorers', 'calendar', 'world_league','leaderboard')
        self.padding = dp(8) if paged else dp(12) if self.game.view == 'hub' else dp(16)
        self.spacing = dp(6) if paged else dp(8) if self.game.view == 'hub' else dp(12)
        header = BoxLayout(size_hint_y=None, height=dp(60), spacing=dp(8))
        brand = BoxLayout(orientation='vertical')
        if self.game.view == 'hub':
            header.height = dp(52)
            brand = AnchorLayout(anchor_x='left', anchor_y='center')
            logo = MenuLogo(size_hint=(None, 1), width=dp(250 if edition.is_world() else 190))
            brand.bind(width=lambda widget, width: setattr(logo, 'width', min(dp(250 if edition.is_world() else 190), width)))
            brand.add_widget(logo)
        elif self.game.view in ('world', 'editor', 'world_country'):
            header.height = dp(52)
            title = 'WORLD LEAGUES' if self.game.view == 'world' else 'NAMES EDITOR' if self.game.view == 'editor' else self.game.i18n.country(self.game.world_country).upper()
            brand.add_widget(BoundedLabel(text=self.game.i18n.tr(title) if self.game.view!='world_country' else title, localize=self.game.view!='world_country', font_size=sp(20), bold=True))
            detail = f'{len({v.country for v in c.leagues.values()})} regions · {len(c.domestic_leagues())} divisions' if self.game.view == 'world' else self.game.i18n.league(c,c.leagues[self.game.editor_key]) if self.game.view == 'editor' else 'Choose a division'
            brand.add_widget(BoundedLabel(text=detail, font_size=sp(11), color=MUTED))
        elif self.game.view=='leaderboard':
            header.height=dp(48)
            brand.add_widget(BoundedLabel(text='LEADERBOARD',font_size=sp(20),bold=True))
        elif paged:
            header.height = dp(52)
            titles = {'standings': 'STANDINGS', 'scorers': 'TOP SCORERS', 'calendar': 'FIXTURES', 'world_league': 'WORLD LEAGUE'}
            brand.add_widget(BoundedLabel(text=titles[self.game.view], display=True, font_size=sp(20), bold=True))
            brand.add_widget(BoundedLabel(localize=False,text=self.game.i18n.league(c,c.leagues[self.game.world_league_key] if self.game.view == 'world_league' else c.current_league), font_size=sp(11), color=MUTED))
        else:
            header.height = dp(52)
            brand.add_widget(BrandMark())
        if self.game.view=='standings' and c.world_unlocked:
            brand.clear_widgets()
            brand.add_widget(MenuTile('COMPETITIONS', lambda: self.body.choose()))
            header.height = dp(52)
        header.add_widget(brand)
        if self.game.view == 'leaderboard' and edition.is_world():
            from forum_sharing import open_composer
            header.add_widget(MenuTile('FORUM', lambda: open_composer(self.game),
                                       size_hint_x=None, width=dp(76)))
        self.hub_header_actions = None
        if self.game.view not in ('hub','help'):
            help_button=MenuTile('HELP',lambda:self.action('help'));help_button.size_hint_x=None;help_button.width=dp(64);header.add_widget(help_button)
        if self.game.view == 'hub':
            feedback=MenuTile('FEEDBACK',lambda:self.action('feedback'));feedback.size_hint_x=None;feedback.width=dp(104);header.add_widget(feedback)
            group=self.hub_header_actions=BoxLayout(size_hint_x=None,width=dp(250),spacing=dp(6))
            for title, action in ([('HELP','help'),('WORLD','upgrade'),('EXIT','exit')] if edition.is_world() else [('HELP','help'),('EXIT','exit')]):
                group.add_widget(MenuTile(title,lambda a=action:self.action(a)))
            header.add_widget(group)
        if self.game.view not in ('hub', 'offers'):
            back = self._button('BACK', 'contract_back' if self.game.view=='contract_meeting' else 'notice_exit' if self.game.view=='data_notice' else 'safety_back' if self.game.view in ('family','record_safety') else 'competitions_back' if self.game.view in ('competitions','competition') else 'privacy_back' if self.game.view == 'privacy' else 'upgrade_back' if self.game.view == 'upgrade' else 'help_back' if self.game.view == 'help' else 'world' if self.game.view in ('world_country','editor') else 'development_back' if self.game.view=='development' else 'hub')
            back.size_hint_x, back.width = None, dp(88)
            header.add_widget(back)
        if self.game.view == 'offers':
            exit_button = TouchButton('EXIT', self.game._request_exit)
            exit_button.size_hint_x, exit_button.width = None, dp(76)
            header.add_widget(exit_button)
        if self.game.view!='hub':
            header.bind(minimum_height=lambda row,height:setattr(row,'height',max(dp(52),height)))
        self.add_widget(header)
        if self.game.view=='club':
            from club_ui import ClubScreen
            self.scroll=None;self.body=ClubScreen(self);self.add_widget(self.body);return
        if self.game.view=='development':
            from development_ui import DevelopmentScreen
            self.scroll=None;self.body=DevelopmentScreen(self);self.add_widget(self.body);return
        if self.game.view == 'hub':
            self.scroll = None
            if self._desktop_dashboard_available():
                from desktop_dashboard import WindowsDashboard
                self.body = WindowsDashboard(self)
            else:
                self.body = MainDashboard(self)
            self.add_widget(self.body)
            return
        if self.game.view == 'world' and c.world_unlocked:
            if c.club:
                button=MenuTile('COMPETITIONS',lambda:self.action('competitions'));button.size_hint_x=None;button.width=dp(100);header.add_widget(button)
            from world_ui import WorldBrowser
            self.scroll = None
            self.body = WorldBrowser(self)
            self.add_widget(self.body)
            return
        if self.game.view == 'world_league' and c.world_unlocked:
            edit = MenuTile('EDIT NAMES', lambda: self.action('edit_browsed'))
            edit.size_hint_x, edit.width = None, dp(104)
            header.add_widget(edit)
            league = c.leagues[self.game.world_league_key]
            self.scroll = None
            self.body = CompactTable(self.game.i18n.league(c,league), ('POS','CLUB','P','PTS'), [(self._standing_position(league,i+1),c.display_club(club),club.played,club.points) for i,club in enumerate(league.table())],title_localize=False,zones=self._table_zones(league))
            self.add_widget(self.body)
            return
        if self.game.view in ('standings', 'scorers', 'calendar'):
            self.scroll = None
            if self.game.view=='standings' and c.world_unlocked:
                from standings_ui import StandingsScreen
                self.body=StandingsScreen(self)
            else:self.body = self._compact_list()
            self.add_widget(self.body)
            return
        if self.game.view=='leaderboard':
            self.scroll=None;self.body=SeasonRecordsScreen(self);self.add_widget(self.body);return
        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(4), scroll_type=['bars', 'content'])
        self.body = GridLayout(cols=1, spacing=dp(16), padding=[0, 0, dp(4), dp(12)], size_hint_y=None)
        self.body.bind(minimum_height=self.body.setter('height'))
        self.scroll.add_widget(self.body)
        self.add_widget(self.scroll)
        getattr(self, '_' + self.game.view)()

    def card(self, title=None):
        card = Card()
        if title:
            country=title in WORLD_COUNTRIES
            card.label(self.game.i18n.country(title) if country else title, heading=True, localize=not country)
        self.body.add_widget(card)
        return card

    def _contract_meeting(self):
        from contract_ui import build
        build(self)

    def _offers(self):
        c = self.game.career
        card = self.card('Your first contract' + (' · ' + c.current_league.country if c.world_unlocked else ' · Scorer League'))
        if c.world_unlocked:
            card.label(self.game.i18n.tr('Nationality: {country}',country=self.game.i18n.country(c.nationality)),muted=True)
        grid = GridLayout(cols=3 if self.width >= dp(540) else 2, spacing=dp(6), size_hint_y=None)
        grid.bind(minimum_height=grid.setter('height'))
        card.add_widget(grid)
        for club in self.game.career.offers:
            from career_life import quote
            team=next(t for t in c.current_league.clubs if t.name==club)
            from contract_negotiation import base_offer
            from contract_ui import years_text
            offer=base_offer(c,team)
            label=c.display_text(club)+'\n'+self.game.i18n.tr('€{salary}/month',salary=offer['salary'])+'\n'+years_text(c,self.game.i18n,offer)
            grid.add_widget(self._button(label, 'accept_offer', club, accent=True))

    def _coach(self):
        c = self.game.career
        meeting = c.coach_conversation()
        card = self.card('COACH MEETING')
        card.label(COACH_STYLES[meeting['style']], muted=True)
        recent = c._current_coach_state()['recent']
        if recent:
            card.label(self.game.i18n.tr('Recent club form: {goals} goals in {games} appearances.',
                       goals=sum(recent), games=len(recent)), muted=True)
        row=BoxLayout(spacing=dp(12),size_hint_y=None)
        portrait=Image(source=c.coach_portrait,fit_mode='contain',size_hint=(None,None))
        portrait.texture.mag_filter = portrait.texture.min_filter = 'nearest'
        feedback=FlowLabel(text=conversation_text(meeting),font_size=sp(15))
        row.add_widget(portrait);row.add_widget(feedback);card.add_widget(row)
        def fit(*_):
            portrait.width=min(dp(220),max(dp(72),row.width*.35));portrait.height=portrait.width*2/3
            row.height=max(portrait.height,feedback.height)
        row.bind(width=fit);feedback.bind(height=fit);fit()
        card.label(COACH_REQUIRED, muted=True)
        if c.message == 'Unable to save the meeting. Please try again.':card.label(c.message)
        card.add_widget(self._button('FINISH MEETING', 'coach_complete', accent=True))

    def _training(self):
        g,c=self.game,self.game.career
        from player_development import NAMES,needed
        used=c.trained_this_week;resumable=c.training_session_week==c.week and not used
        card=self.card(NAMES[c.training_focus]);card.spacing=dp(5)
        if c.message.startswith(MENU_ERROR_PREFIXES):card.label(c.message)
        shots=c.training_shots_taken if c.training_session_week==c.week or used else 0
        goals=c.training_session_goals if c.training_session_week==c.week or used else 0
        card.label('PROGRESS',heading=True)
        card.label(g.i18n.tr('Completed shots: {shots}/3 · Goals: {goals}/3',shots=shots,goals=goals))
        card.add_widget(ProgressBar(max=3,value=shots,size_hint_y=None,height=dp(12)))
        skill=c.development['skills'][c.training_focus];level=skill['level']
        card.label('MAXIMUM LEVEL' if level==10 else g.i18n.tr('Level {level}/10 · XP {xp}/{needed}',level=level,xp=skill['xp'],needed=needed(level)))
        card.label(f'Energy: {c.stamina:.1f}/20  ·  Morale: {c.morale:.1f}/20',muted=True)
        actions=BoxLayout(size_hint_y=None,height=dp(52),spacing=dp(8))
        button=self._button('TRAINING COMPLETE' if used else 'RESUME TRAINING' if resumable else 'START TRAINING','training_start',accent=True)
        button.disabled=used or c.coach_meeting_required;actions.add_widget(button);card.add_widget(actions)

    def _table_zones(self,league):
        c=self.game.career
        if not c.world_unlocked:return None
        return table_zones(league.tier,len(league.clubs),{l.tier for l in c.domestic_leagues(league.country)},
                           simplified=uses_simplified_model(league.country,EUROPE_PYRAMID_DEPTH),country=league.country,league=league)

    def _standing_position(self,league,position):
        zones=self._table_zones(league)
        marker={'promotion':'P','playoff':'PO','relegation':'R'}.get(zones.at(position) if zones else '')
        suffix=''
        if league.format_groups and len(league.format_groups)>1:
            end=0
            for group,ids in enumerate(league.format_groups):
                end+=len(ids)
                if position<=end:suffix=chr(65+group);break
        value=f'{position}{suffix}' if suffix else position
        return f'{value} {marker}' if marker else value

    def _compact_list(self):
        c = self.game.career
        if self.game.view == 'standings':
            rows = [(self._standing_position(c.current_league, i + 1), c.display_club(club), club.played, club.won, club.drawn, club.lost,
                     club.goals_for, club.goals_against, club.goal_difference, club.points)
                    for i, club in enumerate(c.current_league.table())]
            groups=c.current_league.format_groups
            phase=' · '+self.game.i18n.tr('Group {number}',number='/'.join(chr(65+i) for i in range(len(groups)))) if groups and len(groups)>1 else ''
            return CompactTable(self.game.i18n.tr('STANDINGS') + ' · ' + self.game.i18n.league(c,c.current_league)+phase,
                                ('POS', 'CLUB', 'P', 'W', 'D', 'L', 'GF', 'GA', 'GD', 'PTS'),
                                rows, focus=c.display_text(c.club_name), summary=(0, 1, 2, 8, 9), detail=(0, 1, 3, 4, 5, 6, 7),title_localize=False,zones=self._table_zones(c.current_league))
        if self.game.view == 'scorers':
            ranking = dict(c.current_league.scorer_goals)
            ranking.setdefault(c.player_name, 0)
            rows = [(i + 1, c.display_scorer(name), goals) for i, (name, goals) in enumerate(sorted(ranking.items(), key=lambda x: (-x[1], x[0])))]
            return CompactTable('TOP SCORERS', ('POS', 'PLAYER', 'GOALS'), rows, focus=c.player_name)
        clubs={club.uid:club for league in c.leagues.values() for club in league.clubs}
        def team(entry,side):
            uid=entry.get(side+'_uid','')
            if uid.startswith('nation:'):return self.game.i18n.country(uid[7:])
            if uid in clubs:return c.display_club(clubs[uid])
            return c.display_text(entry.get(side,''),entry.get('country'))
        def status(entry):
            text = self.game.i18n.tr(entry.get('status', ''))
            for event in clean_moments(entry.get('moments')):
                text += " · " + self.game.i18n.tr(MOMENT_TEXT[event['kind']][0])
                text += " · " + str(event['minute']) + "' " + self.game.i18n.tr('GOAL!' if event['outcome']=='goal' else 'Chance missed')
            return text
        entries = c.calendar_entries()
        from calendar_navigation import upcoming_row
        upcoming = upcoming_row(entries, c.current_date.isoformat(), c.national_team_eligible)
        rows = [(str(e.get('date', ''))[8:10] + '/' + str(e.get('date', ''))[5:7], team(e,'home')+' vs '+team(e,'away'),
                 self.game.i18n.competition(c,e.get('competition', ''),e.get('country')), status(e)) for e in entries]
        return CompactTable(f'FIXTURES · {c.season}/{str(c.season + 1)[-2:]}', ('DATE', 'MATCH', 'COMPETITION', 'STATUS'), rows,
                            summary=(0, 1, 2, 3), opening_row=upcoming)

    def _draft_field(self,card,key,hint,password=False):
        from ui_localization import LocalizedInput
        field=LocalizedInput(text=self.game._safety_draft.get(key,''),hint_text=hint,password=password,multiline=False,size_hint_y=None,height=dp(52))
        field.bind(text=lambda _,text:self.game._safety_draft.__setitem__(key,text));card.add_widget(field)
        return field

    def _family(self):
        card=self.card('ADULT CONTROLS')
        card.label('An adult manages access to public names. The game remains playable with public features locked.')
        from online_safety import SAFETY_TEXT
        card.label(SAFETY_TEXT)
        if self.game._safety_notice:card.label(self.game._safety_notice)
        if not self.game.family.configured:
            card.label('An adult enters their own birth date and sets a private PIN. The date is checked locally, then discarded. This is not identity verification.')
            self._draft_field(card,'birth','Adult birth date (YYYY-MM-DD)')
            self._draft_field(card,'pin','New adult PIN (6–12 digits)',True)
            self._draft_field(card,'confirm','Repeat adult PIN',True)
            card.add_widget(self._button('SET ADULT PIN','adult_setup'))
        else:
            card.label('Public features enabled.' if self.game.family.social else 'Public features locked.')
            self._draft_field(card,'pin','Adult PIN',True)
            card.add_widget(self._button('UNLOCK PUBLIC FEATURES','adult_unlock'))
            card.add_widget(self._button('LOCK & REMOVE RECORDS','adult_disable'))
        card.label('Keep your PIN private. If it is lost, local controls cannot be recovered here. Public record removal is always available from Privacy.')

    def _record_safety(self):
        card=self.card('REPORT OR BLOCK')
        card.label('Enter the leaderboard position to report or block. Reports go privately to the moderator; blocking hides this publisher on this device.')
        if self.game._safety_notice:card.label(self.game._safety_notice)
        card.label(self.game.leaderboard.status or 'Choose a valid leaderboard position.')
        self._draft_field(card,'position','Leaderboard position')
        for title,reason in [('REPORT PERSONAL INFORMATION','personal_info'),('REPORT ABUSE','abuse'),('REPORT SPAM','spam'),('REPORT OTHER CONTENT','other')]:
            card.add_widget(self._button(title,'record_report',reason))
        card.add_widget(self._button('BLOCK PUBLISHER','record_block'))
        card.add_widget(self._button('CLEAR BLOCKED NAMES','record_unblock_all'))

    def _privacy(self):
        card = self.card('PRIVACY')
        card.label(build_label(),muted=True,localize=False)
        card.label('Scorer World is free, with an included names editor. No advertising or in-app purchases.')
        self._privacy_contact(card)
        controls=self.card('LEADERBOARD');controls.add_widget(self._button('REPORT / BLOCK','record_safety'))
        controls.add_widget(self._button('STOP SHARING & REMOVE','leaderboard_leave'))
        from online_safety import TERMS_TEXT
        terms=self.card('COMMUNITY RULES');terms.label(TERMS_TEXT)
        transfer=self.card('CAREER TRANSFER')
        transfer.label('Export before uninstalling or changing to the Play version. The file includes your name and game progress; keep it private. Only the same edition can import it. No PINs or online credentials are exported.')
        transfer.add_widget(self._button('EXPORT CAREER','career_export'));transfer.add_widget(self._button('IMPORT CAREER','career_import'))
        if self.game._safety_notice:transfer.label(self.game._safety_notice)
        from online_safety import USAGE_TEXT
        stats=self.card('Optional usage statistics');stats.label(USAGE_TEXT)
        stats.label('Statistics enabled' if self.game.usage.enabled else 'Statistics disabled')
        if self.game.usage.enabled:
            stats.add_widget(self._button('STOP STATISTICS & ERASE UNSENT','disable_usage_stats'))
        else:
            self._draft_field(stats,'analytics_pin','Adult PIN',True)
            stats.add_widget(self._button('ALLOW OPTIONAL STATISTICS','enable_usage_stats'))
        if self.game.usage_notice:stats.label(self.game.usage_notice)

    def _privacy_contact(self, card):
        card.label('Careers stay on your device. Public records are optional and can be removed. Uninstalling does not remove public records.')
        card.label('Scorer World is free, with an included names editor. No advertising or in-app purchases.')
        card.label('Local files and exports contain game progress. Keep exported files private. Data and font licences are included.')
        card.label('GeoNames / CC BY 4.0 · OpenFootball / CC0 · Annexare / MIT · Scorer Retro, Barlow, Noto CJK / OFL 1.1 · CLDR / Unicode',muted=True,localize=False)
        if release_settings.DEVELOPER_NAME:card.label(release_settings.DEVELOPER_NAME,localize=False)
        if release_settings.SUPPORT_EMAIL:card.label(release_settings.SUPPORT_EMAIL,localize=False)
        if release_settings.PRIVACY_URL:card.add_widget(self._button('FULL PRIVACY POLICY','open_privacy_policy'))

    def _help(self):
        from world_ui import HELP_PAGES, WORLD_HELP_PAGES
        pages=WORLD_HELP_PAGES if edition.is_world() else HELP_PAGES
        title, text = pages[self.game.help_page]
        card = self.card(title)
        for paragraph in (text if isinstance(text,tuple) else (text,)):
            if paragraph.startswith('Tracking began in '):paragraph=self.game.i18n.tr(paragraph,season=self.game.career.development['tracked_since'])
            card.label(paragraph).halign='justify'
        if edition.is_world():card.add_widget(self._button('LANGUAGE', 'language'))
        card.add_widget(self._button('SETTINGS','privacy'))
        controls = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
        controls.add_widget(self._button('PREVIOUS', 'help_page', -1))
        controls.add_widget(BoundedLabel(text=f'{self.game.help_page+1}/{len(pages)}', halign='center', size_hint_x=.3))
        controls.add_widget(self._button('NEXT', 'help_page', 1))
        card.add_widget(controls)

    def _upgrade(self):
        card = self.card('DISCOVER SCORER WORLD')
        card.label('SCORER World is a separate application, with its own installation and career. Opening this page does not charge you.')
        card.label('World includes worldwide leagues, promotions and transfers, local-country starting contracts and England Division 2.')
        card.label('Play without ads and use the local editor to change club, league and player display names or import your own JSON names file.')
        card.label('Your Free career stays in SCORER Free. World starts a separate career; no automatic transfer or conversion.')
        from world_promotion import listing_url
        url = listing_url(release_settings)
        button = self._button('VIEW WORLD ON GOOGLE PLAY' if url else 'WORLD STORE PAGE COMING SOON', 'open_world_listing', accent=True)
        button.disabled = not bool(url)
        card.add_widget(button)
        card.label('World is in development. Country-specific competition formats are still being verified. No in-app purchase is offered.', muted=True)

    def _language(self):
        card=self.card('LANGUAGE')
        card.label('English is the default. Choose a language or select Automatic to follow your phone.', muted=True)
        grid=GridLayout(cols=3,size_hint_y=None,spacing=dp(6))
        grid.bind(minimum_height=grid.setter('height'))
        for code,name in LANGUAGES.items():
            button=TouchButton(name,lambda value=code:self.action('choose_language',value),
                               accent=self.game.i18n.choice==code,localize=False)
            grid.add_widget(button)
        card.add_widget(grid)
        card.add_widget(self._button('AUTOMATIC','choose_language','auto',accent=self.game.i18n.choice=='auto'))
        card.add_widget(self._button('BACK','language_back'))

    def _world_country(self):
        c = self.game.career
        card = self.card(self.game.world_country)
        grid = GridLayout(cols=2, size_hint_y=None, spacing=dp(6))
        grid.bind(minimum_height=grid.setter('height'))
        for league in c.domestic_leagues(self.game.world_country):
            key = league.key
            if league.country == self.game.world_country:
                grid.add_widget(self._button(self.game.i18n.league(c,league), 'world_league', key))
        card.add_widget(grid)
        card.label('Promotion and relegation follow the competition rules. Division 2 departures use a rotating reserve of 10 clubs.',muted=True)
        card.label('RESERVE CLUBS')
        for club in c.reserve_clubs(self.game.world_country):card.label(c.display_club(club),localize=False)

    def _editor(self):
        if not self.game.career.world_unlocked:
            self.card('World required').label('The local names editor belongs to World.')
            return
        from world_ui import NamesEditor
        self.body.add_widget(NamesEditor(self))

    def _agent(self):
        c = self.game.career
        card = self.card('FREE AGENT' if c.free_agent else 'Your agent')
        card.label(c.display_text(c.message))
        from contract_negotiation import renewal,expired,base_offer
        from contract_ui import years_text
        if c.club:
            card.label(years_text(c,self.game.i18n),muted=True,localize=False)
            if expired(c):card.label('Contract expired. Hear offers or renew before playing.')
            if renewal(c):card.add_widget(self._button('Renew contract','contract_renew',accent=True))
        if c.free_agent:card.label('Sign for a club to continue your career.')
        card.label('Transfer window open' if c.transfer_window_open else 'Window closed · Jul/Aug and Jan/Feb', muted=True)
        for club, key in c.agent_offers:
            from career_life import quote
            team=next(t for t in c.leagues[key].clubs if t.name==club)
            offer=base_offer(c,team)
            label=c.display_text(f'{club} · {c.leagues[key].name}',c.leagues[key].country)+'\n'+self.game.i18n.tr('€{salary}/month',salary=offer['salary'])+'\n'+years_text(c,self.game.i18n,offer)
            card.add_widget(self._button(label,'transfer',(club,key)))
        card.add_widget(self._button('FIND OFFERS', 'agent_refresh'))
        if c.free_agent:card.add_widget(TouchButton('EXIT',self.game._request_exit))

    def _competition_team_name(self,team):
        if team['uid'].startswith('nation:'):return self.game.i18n.country(team['country'])
        return self.game.career.display_club(self.game.career._competition_club(team))

    def _competitions(self):
        c=self.game.career
        competitions=list(c.world_competitions.tournaments.items());page=self.game.competition_list_page
        if page==0:
            from international_calendar import national_tournament_calendar
            for key,title,year in national_tournament_calendar(c.season):
                card=self.card(title);card.label(str(year),localize=False)
                target=key if key in c.world_competitions.tournaments else next((q for p in c.world_competitions.qualification_paths if p['key']==key for q in p['qualifiers'] if 'nation:'+c.nationality in c.world_competitions.tournaments[q].teams),None)
                if target:card.add_widget(self._button('VIEW COMPETITION','competition_open',target))
        for key,cup in competitions[page*10:(page+1)*10]:
            card=self.card(cup.title)
            card.label(('Winner: '+self._competition_team_name(cup.teams[cup.champion])) if cup.champion and cup.kind!='qualifying' else cup.stage)
            card.add_widget(self._button('VIEW COMPETITION','competition_open',key))
        controls=self.card()
        controls.add_widget(self._button('PREVIOUS','competition_list_page',-1));controls.add_widget(self._button('NEXT','competition_list_page',1))
        for season in reversed(c.competition_archive):
            card=self.card('SEASON HISTORY');card.label(str(season['season']),localize=False)
            for key,team in season['winners'].items():
                if not key.startswith('playoff:'):card.label(key+' · '+self._competition_team_name(team),localize=False)

    def _competition(self):
        c=self.game.career;cup=c.world_competitions.tournaments[self.game.competition_key]
        card=self.card(cup.title);card.label(cup.stage)
        if cup.champion and cup.kind!='qualifying':card.label('Winner: '+self._competition_team_name(cup.teams[cup.champion]))
        tabs=BoxLayout(size_hint_y=None,height=dp(48));tabs.add_widget(self._button('FIXTURES','competition_tab','fixtures'))
        if cup.groups:tabs.add_widget(self._button('STANDINGS','competition_tab','table'))
        card.add_widget(tabs)
        if self.game.competition_tab=='table' and cup.groups:
            i=self.game.competition_group%len(cup.groups)
            card.label(self.game.i18n.tr('Group {number}',number=i+1))
            controls=BoxLayout(size_hint_y=None,height=dp(48));controls.add_widget(self._button('PREVIOUS','competition_group',-1));controls.add_widget(self._button('NEXT','competition_group',1));card.add_widget(controls)
            card.label(self.game.i18n.tr('CLUB')+' · '+self.game.i18n.tr('P')+' · '+self.game.i18n.tr('PTS'),localize=False)
            for row in cup.table(i):
                card.label(f"{self._competition_team_name(cup.teams[row['uid']])} · {row['p']} · {row['pts']}",localize=False)
        else:
            page=self.game.competition_page;rows=cup.fixtures[page*12:(page+1)*12]
            for f in rows:
                score='–' if f['score'] is None else str(f['score'][0])+'–'+str(f['score'][1])
                if f['penalties']:score+=' ('+str(f['penalties'][0])+'–'+str(f['penalties'][1])+')'
                from international_calendar import match_date
                label_date=self.game.i18n.date(match_date(c.season,cup,f))
                card.label(f"{label_date}: {self._competition_team_name(cup.teams[f['home']])} {score} {self._competition_team_name(cup.teams[f['away']])}",localize=False)
            controls=BoxLayout(size_hint_y=None,height=dp(48));controls.add_widget(self._button('PREVIOUS','competition_page',-1));controls.add_widget(self._button('NEXT','competition_page',1));card.add_widget(controls)
            card.label(str(page+1)+' / '+str(max(1,(len(cup.fixtures)+11)//12)),localize=False)

    def _world(self):
        if not self.game.career.world_unlocked:
            self.card('Free edition').label('One division available in this edition.')
            return
        self.card('World football')
        competitions = self.card('Competitions')
        for title, status in self.game.career.international_status.items():
            competitions.label(f'{title} · {status}')
        for country in sorted(WORLD_COUNTRIES):
            depth = EUROPE_PYRAMID_DEPTH.get(country, 1)
            self.card(country).label(f'{depth} divisions')


class LaunchNotice(FloatLayout):
    def __init__(self,menu):
        super().__init__()
        from online_safety import NOTICE_TEXT
        self.panel=EdgePanel(orientation='vertical',size_hint=(None,None),spacing=dp(8))
        self.add_widget(self.panel)
        self.panel.add_widget(BoundedLabel(text='BEFORE YOU PLAY',font_size=sp(16),bold=True,size_hint_y=None,height=dp(28)))
        scroll=ScrollView(do_scroll_x=False)
        self.message=FlowLabel(text=NOTICE_TEXT,font_size=sp(12),halign='justify')
        scroll.add_widget(self.message);self.panel.add_widget(scroll)
        if menu.game._safety_notice:self.panel.add_widget(FlowLabel(text=menu.game._safety_notice))
        buttons=BoxLayout(size_hint_y=None,height=dp(52),spacing=dp(8))
        buttons.add_widget(MenuTile('I DO NOT AGREE',lambda:menu.action('notice_exit')))
        buttons.add_widget(MenuTile('I AGREE',lambda:menu.action('notice_continue'),accent=True))
        buttons.add_widget(MenuTile('HELP',lambda:menu.action('help')))
        self.panel.add_widget(buttons)
        self.bind(size=self.fit,pos=self.fit);self.message.bind(texture_size=self.fit);self.fit()
    def fit(self,*_):
        self.panel.width=min(dp(560),max(1,self.width-dp(16)))
        self.panel.height=min(max(1,self.height-dp(16)),self.message.height+dp(116))
        self.panel.center=self.center


class MatchText(FlowLabel):
    def _height(self,*_):
        self.height=max(dp(16),self.texture_size[1]+dp(2))


class MatchNotice(BoxLayout):
    """Measure translated match messages and keep the whole action panel visible."""
    @localized_call
    def __init__(self, game, **kwargs):
        super().__init__(orientation='vertical', padding=dp(8), spacing=dp(6),
                         size_hint=(None, None), **kwargs)
        self.game = game
        self.signature = None
        with self.canvas.before:
            Color(0.015, 0.055, 0.065, 0.97)
            self.background = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(14)])
        self.bind(pos=self._rect, size=self._rect)
        self.scroll = ScrollView(do_scroll_x=False)
        self.body = BoxLayout(orientation='vertical', spacing=dp(4), size_hint_y=None)
        self.body.bind(minimum_height=self.body.setter('height'))
        self.scroll.add_widget(self.body)
        self.add_widget(self.scroll)
        self.button = MenuTile('CONTINUE', self.proceed, accent=True)
        self.button.size_hint_x = None
        self.button.width = dp(280)
        self.button.pos_hint = {'center_x': 0.5}
        self.add_widget(self.button)
        self._fit_trigger=Clock.create_trigger(self._fit_panel,0)
        self.body.bind(minimum_height=self._fit_trigger)
        self.button.bind(height=self._fit_trigger)
        self.bind(width=self._fit_trigger)

    def _fit_panel(self, *_):
        game=self.game
        # Keep the whole notice below the scoreboard, with a fixed reachable
        # action. Measure actual translated text rather than clipping a viewport.
        top=game._scoreboard_bounds()[1]-dp(6);bottom=game.y+dp(8)
        available=max(dp(96),top-bottom)
        self.button.width=min(self.width-dp(16),max(dp(176),self.width*.56))
        content_width=max(1,self.width-dp(16))
        labels=list(reversed(self.body.children))
        chosen=[]
        for reduction in range(9):
            chosen=[]
            for label in labels:
                preferred=getattr(label,'notice_font_size',13)
                size=max(9,preferred-reduction)
                measure=CoreLabel(text=label.text,font_name=label.font_name,font_size=sp(size),bold=label.bold,text_size=(content_width,None))
                measure.refresh();chosen.append((label,size,max(dp(16),measure.texture.size[1]+dp(2))))
            body_height=sum(h for _,_,h in chosen)+self.body.spacing*max(0,len(chosen)-1)
            natural=body_height+self.button.height+dp(22)
            if natural<=available:break
        for label,size,height in chosen:
            label.font_size=sp(size);label.height=height
        self.height=min(natural,available)
        self.center_x=game.center_x
        self.y=bottom+(available-self.height)*.5
        self.layout_fits=natural<=available

    def _rect(self, *_):
        self.background.pos, self.background.size = self.pos, self.size

    @localized_call
    def sync(self):
        game = self.game
        self.width = min(game.width * 0.90, dp(520))
        self._fit_panel()
        signature = (game.i18n.language, game.match_finished, game.match_halftime, game.match_summary, game.career.morale, game.career.stamina, getattr(game, "match_moment", ""), game.match_chance_index, game.match_penalty_chance_index, tuple((e["kind"],e["outcome"]) for e in getattr(game,"match_moments",[])),tuple(game.match_opportunities))
        if signature == self.signature:
            return
        self.signature = signature
        self.body.clear_widgets()
        def row(text,size=13,heading=False):
            label=MatchText(text=text,font_size=sp(size),bold=heading,color=GREEN if heading else INK,halign='center')
            label.notice_font_size=size;self.body.add_widget(label)
        moment=getattr(game,'match_moment','')
        title=game.match_summary if game.match_finished else 'HALF-TIME' if game.match_halftime else MOMENT_TEXT[moment][0] if moment in MOMENT_TEXT else 'CHANCE'
        row(title,17,True)
        if game.match_finished:
            row(f'Morale {game.career.morale:.1f}/20  ·  Energy {game.career.stamina:.1f}/20')
            if getattr(game,'match_moments',[]):
                event=game.match_moments[0]
                outcome='GOAL!' if event['outcome']=='goal' else 'Chance missed'
                row(game.i18n.tr(MOMENT_TEXT[event['kind']][0])+' · '+game.i18n.tr(outcome))
        elif game.match_halftime:
            row('Ready for the second half?')
        else:
            from opportunity_sequences import TEXT
            index=game.match_chance_index
            kind='penalty' if index==game.match_penalty_chance_index else game.match_opportunities[index] if index<len(game.match_opportunities) else None
            if kind:
                headline,description=TEXT[kind]
                row('ONE ON ONE' if kind=='through_ball' else headline,15,True)
            else:description='Line up your shot and make the difference.'
            detail=game.i18n.tr(description)
            if moment in MOMENT_TEXT:detail+='\n'+game.i18n.tr(MOMENT_TEXT[moment][1])
            row(detail)
        self.button.text='CONTINUE' if game.match_finished else 'SECOND HALF' if game.match_halftime else 'PLAY CHANCE'
        self._fit_panel()
        self._fit_trigger()

    def proceed(self):
        if self.game.match_finished:
            self.game._activate_ui('match_continue')
        elif self.game.match_halftime:
            self.game._resume_second_half()
        else:
            self.game._begin_pending_chance()
        self.game.draw()


class BoundedLabel(LocalizedText, Label):
    """A concise dashboard field, constrained to its allocated area."""
    def __init__(self, **kwargs):
        kwargs.setdefault('color', INK)
        kwargs.setdefault('font_size', sp(13))
        kwargs.setdefault('max_lines', 2)
        self._preferred_font = kwargs['font_size']
        kwargs.setdefault('halign', 'left')
        super().__init__(valign='middle', shorten=True,
                         shorten_from='right', **kwargs)
        self.bind(size=self._bounds)
        self._bounds()

    def _bounds(self, *_):
        self.font_size = min(self._preferred_font, max(dp(10), self.height * 0.82))
        self.text_size = (max(1, self.width), max(1, self.height))


class DashboardField(BoundedLabel):
    """Measure full text; switch to one line when a short panel needs it."""
    def __init__(self, compact_text, **kwargs):
        self.compact_text=compact_text;self.full_text=kwargs.get('text','')
        super().__init__(**kwargs);self.shorten=False;self._bounds()
    def _bounds(self,*_):
        self.text=self.compact_text if self.height<sp(40) else self.full_text
        size=self._preferred_font
        while size>dp(7):
            measure=CoreLabel(text=self.text,text_size=(max(1,self.width),None),font_name=self.font_name,font_size=size,bold=self.bold,line_height=self.line_height);measure.refresh()
            if measure.texture.size[1]<=self.height and measure.texture.size[0]<=self.width:break
            size-=dp(.5)
        self.font_size=size;self.text_size=(max(1,self.width),max(1,self.height))


class MenuTile(TouchButton):
    """Fixed touch area: labels cannot expand the main menu beyond the screen."""
    def __init__(self, text, callback, accent=False, **kwargs):
        super().__init__(text, callback, accent=accent, **kwargs)
        self.font_size = sp(13)
        self.shorten = True
        self.shorten_from = 'right'
        self.max_lines = 2
        self.height = dp(52)
        self._fit()

    def _fit(self, *_):
        self.text_size = (max(1, self.width - dp(16)), max(1, self.height - dp(12)))


class CreationTile(MenuTile):
    """Creation fields keep their full caption inside a fixed touch target."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.shorten = False
        self.max_lines = 0
        self.bind(text=self._fit, font_name=self._fit, height=self._fit)
        self._fit()

    def _fit(self, *_):
        width, height = max(1, self.width-dp(16)), max(1, self.height-dp(12))
        size = sp(13)
        while size > sp(9):
            label = CoreLabel(text=self.text, text_size=(width, None), font_name=self.font_name,
                              font_size=size, bold=self.bold, line_height=self.line_height)
            label.refresh()
            if label.texture.size[1] <= height: break
            size -= sp(.5)
        self.font_size = size
        self.text_size = (width, height)


class MenuLogo(FloatLayout):
    """One cohesive wordmark image; Free retains its original artwork."""
    def __init__(self,**kwargs):
        super().__init__(**kwargs)
        world=edition.is_world()
        self.image=Image(source='assets/menu_logo_world.png' if world else 'assets/menu_logo.png',size_hint=(None,None))
        if world:
            # Display only the ink area of the generated transparent canvas.
            # Source pixels are unchanged; TextureRegion trims UI padding.
            self.image.texture=self.image.texture.get_region(16,186,2180,350)
        self._aspect=2180/350 if world else 2048/768
        self.add_widget(self.image)
        self.bind(pos=self._fit,size=self._fit);self._fit()

    def _fit(self,*_):
        width=max(1,min(self.width,self.height*self._aspect))
        height=width/self._aspect
        self.image.size=(width,height);self.image.pos=(self.x,self.top-height)


class CareerStartDialog(ModalView):
    """Content-sized confirmation; no fixed-height empty message area."""
    def __init__(self,game):
        super().__init__(size_hint=(None,None),auto_dismiss=False,background='',
                         background_color=(0,0,0,0),overlay_color=(0,0,0,.68))
        self.game=game
        self.panel=EdgePanel(orientation='vertical',padding=dp(16),spacing=dp(10),background_alpha=1)
        self.heading=FlowLabel(text='Start a new career?',font_size=sp(18),bold=True,color=GREEN)
        self.panel.add_widget(self.heading)
        self.message=FlowLabel(text='You already have a career. Start again? Your previous career will be backed up locally before it is replaced.',font_size=sp(14))
        self.panel.add_widget(self.message)
        self.buttons=BoxLayout(size_hint_y=None,height=dp(52),spacing=dp(10))
        self.buttons.add_widget(MenuTile('CANCEL',self.dismiss))
        self.buttons.add_widget(MenuTile('NEW GAME',game._start_new_career,accent=True))
        self.panel.add_widget(self.buttons);self.add_widget(self.panel)
        self.panel.bind(minimum_height=self._fit)
        self.bind(on_open=self._opened,on_dismiss=self._closed)
        self._fit()

    def _fit(self,*_):
        self.width=min(Window.width-dp(24),dp(520))
        self.height=min(Window.height-dp(24),max(dp(150),self.panel.minimum_height))

    def _opened(self,*_):Window.bind(size=self._fit);self._fit()
    def _closed(self,*_):Window.unbind(size=self._fit)


class EdgePanel(BoxLayout):
    """Quiet stadium overlay with one accent edge, rather than large solid tiles."""
    def __init__(self, **kwargs):
        background_alpha=kwargs.pop('background_alpha',.90)
        kwargs.setdefault('padding', dp(10))
        kwargs.setdefault('spacing', dp(4))
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(0.02, 0.06, 0.09, background_alpha)
            self.background = Rectangle(pos=self.pos, size=self.size)
            Color(*GREEN)
            self.edge = Line(points=[self.x, self.top, self.right, self.top], width=1)
        self.bind(pos=self._rect, size=self._rect)

    def _rect(self, *_):
        self.background.pos, self.background.size = self.pos, self.size
        self.edge.points = [self.x, self.top, self.right, self.top]


class LanguageScreen(BoxLayout):
    """Nine native language names; small screens page rather than scroll."""
    def __init__(self,menu):
        super().__init__(orientation='vertical',spacing=dp(4))
        self.menu=menu;self.game=menu.game;self.page=getattr(self.game,'_language_page',0)
        error=self.game._language_error
        self.title=BoundedLabel(text=error or 'LANGUAGE',bold=True,font_size=sp(12 if error else 18),size_hint_y=None,height=dp(34 if error else 28))
        self.add_widget(self.title)
        self.info=BoundedLabel(text='English is the default. Choose a language or select Automatic to follow your phone.',color=MUTED,size_hint_y=None,height=dp(38),font_size=sp(12))
        self.add_widget(self.info)
        self.grid=GridLayout(cols=3,spacing=dp(6))
        self.add_widget(self.grid)
        self.paging=BoxLayout(size_hint_y=None,height=dp(52),spacing=dp(6))
        self.paging.add_widget(MenuTile('PREVIOUS',lambda:self.move(-1)))
        self.counter=BoundedLabel(halign='center',size_hint_x=.3)
        self.paging.add_widget(self.counter)
        self.paging.add_widget(MenuTile('NEXT',lambda:self.move(1)))
        self.add_widget(self.paging)
        actions=BoxLayout(size_hint_y=None,height=dp(52),spacing=dp(6))
        actions.add_widget(MenuTile('HELP',lambda:menu.action('help')))
        actions.add_widget(MenuTile('AUTOMATIC',lambda:menu.action('choose_language','auto'),accent=self.game.i18n.choice=='auto'))
        actions.add_widget(MenuTile('BACK',lambda:menu.action('language_back')))
        self.add_widget(actions)
        self.bind(size=self._render)
        self._render()

    def move(self,step):
        self.page+=step;self._render()

    @localized_call
    def _render(self,*_):
        from localization import CJK_FONTS, ROOT
        small=self.height<dp(290)
        if small and self.info.parent is self:self.remove_widget(self.info)
        elif not small and self.info.parent is None:self.add_widget(self.info,index=len(self.children)-1)
        if not small and self.paging.parent is self:self.remove_widget(self.paging)
        elif small and self.paging.parent is None:self.add_widget(self.paging,index=1)
        count=3 if small else 9
        self.page=max(0,min((9-1)//count,self.page));self.game._language_page=self.page;self.counter.text=f'{self.page+1}/{(9-1)//count+1}'
        self.grid.clear_widgets()
        for code,name in list(LANGUAGES.items())[self.page*count:(self.page+1)*count]:
            font=str(ROOT/'assets/fonts'/CJK_FONTS[code]) if code in CJK_FONTS else str(ROOT/'assets/fonts/ScorerRetro.ttf')
            self.grid.add_widget(MenuTile(name,lambda value=code:self.menu.action('choose_language',value),
                                         accent=self.game.i18n.choice==code,localize=False,font_name=font))


class SplashScreen(FloatLayout):
    def __init__(self, menu):
        super().__init__()
        self.menu = menu
        self.add_widget(Image(source='assets/splash.png', fit_mode='contain'))
        self.add_widget(BoundedLabel(text='Usage counts are sent automatically. Details in Privacy.',
                                    font_name=menu.game.i18n.legacy_font('Usage counts are sent automatically. Details in Privacy.'),font_size=sp(10),halign='center',size_hint=(1,None),height=dp(24),
                                    pos_hint={'x':0,'top':1}))
        self.add_widget(BoundedLabel(text='TAP TO START',font_name=menu.game.i18n.legacy_font('TAP TO START'),font_size=sp(13), bold=True,
                                    halign='center', size_hint=(1, None), height=dp(32),
                                    pos_hint={'x': 0, 'y': 0}))

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos) and not getattr(touch, 'is_mouse_scrolling', False):
            self.menu.action('splash_continue')
            return True
        return super().on_touch_down(touch)


class EntryScreen(FloatLayout):
    def __init__(self, menu):
        super().__init__()
        self.menu = menu
        self.panel = EdgePanel(orientation='vertical', size_hint=(None, None))
        self.brand = MenuLogo(size_hint=(None,None))
        self.add_widget(self.brand)
        message = menu.game.career.message
        self.info = BoundedLabel(text=message if message.startswith(MENU_ERROR_PREFIXES) else '',
                                 color=(1,.65,.45,1),font_size=sp(14),size_hint_y=None,height=dp(40))
        if self.info.text:self.panel.add_widget(self.info)
        new_row = self.new_row = BoxLayout(size_hint_y=None,height=dp(52),spacing=dp(8))
        new_row.add_widget(MenuTile('NEW GAME', lambda: menu.action('new_game'), accent=True))
        if edition.is_world():
            new_row.add_widget(MenuTile('LANGUAGE', lambda: menu.action('language')))
        self.panel.add_widget(new_row)
        load = self.load_button = MenuTile('LOAD GAME', lambda: menu.action('load_game'))
        load.disabled = not menu.game.career.save_path.is_file()
        self.panel.add_widget(load)
        actions = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
        self.entry_actions=actions
        actions.add_widget(MenuTile('HELP', lambda: menu.action('help')))
        actions.add_widget(MenuTile('FEEDBACK', lambda: menu.action('feedback')))
        actions.add_widget(MenuTile('EXIT', menu.game._request_exit))
        self.panel.add_widget(actions)
        self.panel.canvas.before.remove(self.panel.edge)
        self.add_widget(self.panel)
        self.version=BoundedLabel(text=build_label(),localize=False,color=MUTED,font_size=sp(11),halign='right',size_hint=(None,None))
        self.add_widget(self.version)
        self.bind(pos=self._fit, size=self._fit)
        self._fit()

    def _fit(self, *_):
        banner_fits = False  # No advertising and no empty banner reservation.
        self.menu.game.ads.entry_visible(banner_fits)
        self.banner_space = dp(64) if banner_fits else 0
        footer_space=dp(22)
        available = self.height - self.banner_space-footer_space
        self.version.size=(min(dp(220),max(1,self.width-dp(16))),dp(18))
        self.version.pos=(self.right-self.version.width-dp(8),self.y+self.banner_space+dp(2))
        has_error = self.info.parent is self.panel
        compact = available < dp(280)
        margin=dp(8 if compact else 12)
        logo_height=0 if has_error and compact else dp(28 if compact else 52)
        self.brand.size=(min(self.width-margin*2,dp(250 if edition.is_world() else 190)),logo_height)
        self.brand.opacity=1 if logo_height else 0
        self.brand.pos=(self.x+margin,self.top-margin-logo_height)
        header=logo_height+margin if logo_height else 0
        self.panel.padding=dp(8 if compact else 10)
        self.new_row.height=self.load_button.height=self.entry_actions.height=dp(48 if compact else 52)
        for button in (*self.new_row.children,*self.entry_actions.children):button.height=dp(48 if compact else 52)
        self.info.height=dp(32 if compact else 40)
        desired=dp(168 if compact else 184)+(self.info.height+dp(4) if has_error else 0)
        self.panel.size=(min(self.width-dp(24),dp(340)),min(available-header-dp(16),desired))
        self.panel.center=(self.center_x,self.y+self.banner_space+footer_space+(available-header)/2)


class MainDashboard(BoxLayout):
    """Match first; secondary destinations form one compact navigation strip."""
    def __init__(self, menu):
        super().__init__(orientation='vertical', spacing=dp(6))
        self.menu = menu
        c = menu.game.career
        self.identity = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(12))
        self.identity_left=BoxLayout(size_hint_x=.66,spacing=dp(8),padding=[dp(10),0]);self.identity.add_widget(self.identity_left)
        self.player_button=MenuTile(c.player_name,lambda:menu.action('profile'),localize=False,accent=True)
        self.player_button.size_hint_y=1;self.player_button.max_lines=2;self.player_button.shorten=True
        self.identity_left.add_widget(self.player_button)
        self.club_button=ClubButton(menu)
        self.club_button.size_hint_y=1
        self.identity_left.add_widget(self.club_button)
        lifestyle=MenuTile('LIFESTYLE',lambda:menu.action('lifestyle'));lifestyle.size_hint=(.34,1);self.identity.add_widget(lifestyle)
        self.add_widget(self.identity)
        self.hero = BoxLayout(spacing=dp(12))
        self.match = EdgePanel(orientation='vertical', size_hint_x=0.66)
        fixture = c.next_match()
        from club_calendar import upcoming_date
        from match_preparation import competition_name
        if fixture:
            loc = menu.game.i18n
            caption = f"{loc.tr('NEXT MATCH')} · {loc.date(upcoming_date(c, fixture))}"
            self.match.add_widget(BoundedLabel(text=caption, localize=False, color=GREEN, font_size=sp(10),
                                               bold=True, size_hint_y=None, height=dp(16)))
            self.match.add_widget(BoundedLabel(text=competition_name(c, fixture, loc), localize=False,
                                               color=GREEN, font_size=sp(13), bold=True,
                                               size_hint_y=None, height=dp(20)))
        teams = BoxLayout(spacing=dp(8))
        home = c.display_club(fixture[1]) if fixture else 'Season complete'
        away = c.display_club(fixture[2]) if fixture else ''
        teams.add_widget(BoundedLabel(text=home if fixture else menu.game.i18n.tr(home), localize=False, font_size=sp(18), bold=True, halign='center'))
        teams.add_widget(BoundedLabel(text='VS' if fixture else '', font_size=sp(11), color=MUTED,
                                     halign='center', size_hint_x=0.18))
        teams.add_widget(BoundedLabel(text=away, localize=False, font_size=sp(18), bold=True, halign='center'))
        for label in teams.children:
            label.shorten=False  # Local club names may wrap to the second line.
        self.match.add_widget(teams)
        footer = self.footer = FloatLayout(size_hint_y=None, height=dp(52))
        self.training = MenuTile('TRAINING', lambda: menu.action('training'), accent=not c.trained_this_week)
        self.play = MenuTile('PLAY', lambda: menu.action('play'), accent=True)
        self.play.disabled = not c.trained_this_week or c.coach_meeting_required or c.life['retired']
        self.training.disabled = c.coach_meeting_required or c.life['retired']
        from injuries import active,label
        if active(c):
            self.play.text='SIMULATE MATCH';self.play.disabled=c.coach_meeting_required or c.life['retired'];self.training.disabled=True
            self.match.add_widget(BoundedLabel(text=label(c,menu.game.i18n.tr),localize=False,color=(1,.7,.3,1),halign='center',font_size=sp(11),size_hint_y=None,height=dp(32)))
        footer.add_widget(self.training);footer.add_widget(self.play);self.match.add_widget(footer)
        self.hero.add_widget(self.match)
        self.season = EdgePanel(orientation='vertical', size_hint_x=0.34)
        self.season.add_widget(BoundedLabel(text='YOUR SEASON', halign='center', color=GREEN, font_size=sp(10),
                                           bold=True, size_hint_y=None, height=dp(16)))
        numbers = BoxLayout(spacing=dp(8),size_hint_y=.36)
        for number, title in ((c.matches, 'MATCHES'), (c.goals, 'GOALS')):
            column=BoxLayout(orientation='vertical',spacing=0)
            column.add_widget(DashboardField(compact_text=str(number),text=str(number),localize=False,font_size=sp(28),bold=True,halign='center',size_hint_y=.7))
            column.add_widget(DashboardField(compact_text=menu.game.i18n.tr(title),text=menu.game.i18n.tr(title),localize=False,font_size=sp(10),color=MUTED,halign='center',size_hint_y=.3))
            numbers.add_widget(column)
        self.season.add_widget(numbers)
        energy=BoxLayout(size_hint_y=.25,spacing=dp(6))
        for title,value in (('Morale',c.morale),('Fitness',c.stamina)):
            field=DashboardField(compact_text=menu.game.i18n.tr(title)+' '+f'{value:.1f}/20',text=menu.game.i18n.tr(title)+'\n'+f'{value:.1f}/20',localize=False,halign='center',font_size=sp(13),color=GREEN);field.shorten=False;energy.add_widget(field)
        self.season.add_widget(energy)
        self.season.add_widget(DashboardField(compact_text=menu.game.i18n.league(c,c.current_league),localize=False,text=menu.game.i18n.league(c,c.current_league),color=MUTED,font_size=sp(14),halign='center',size_hint_y=.17))
        trust=DashboardField(compact_text=menu.game.i18n.tr('Trust {trust}/100 · {role}',trust=c.coach_trust,role=menu.game.i18n.tr(c.team_role))+' ›',text=menu.game.i18n.tr('Trust {trust}/100',trust=c.coach_trust)+'\n'+menu.game.i18n.tr(c.team_role)+' ›',localize=False,color=GREEN,font_size=sp(12),halign='center',size_hint_y=.22)
        trust.shorten=False
        self.trust_link=trust
        def open_trust(widget,touch):
            if menu.game.view=='hub' and widget.x<=touch.x<=widget.right and abs(touch.y-widget.center_y)<=dp(24):
                menu.action('coach_trust');return True
            return False
        trust.bind(on_touch_down=open_trust);self.season.add_widget(trust)
        self.hero.add_widget(self.season)
        if menu.hub_header_actions is not None:
            group=menu.hub_header_actions
            def align_header(*_):group.width=self.season.width
            self.season.bind(width=align_header);align_header()
        self.add_widget(self.hero)
        self.actions = GridLayout(cols=5, spacing=dp(6), size_hint_y=None, height=dp(52))
        for title, action in [('STANDINGS', 'standings'),
                              ('TOP SCORERS', 'scorers'), ('LEADERBOARD', 'leaderboard'), ('FIXTURES', 'calendar'), ('AGENT', 'agent')]:
            button = MenuTile(title, lambda name=action: menu.action(name))
            if action=='agent':button.disabled=not c.transfer_window_open
            self.actions.add_widget(button)
            if action == 'scorers':
                self.markers = button
        self.markers.bind(pos=self._align_play, size=self._align_play)
        self.footer.bind(pos=self._align_play, size=self._align_play)
        self.add_widget(self.actions)
        self.status = BoundedLabel(text=c.display_text(c.message) if c.message.startswith(MENU_ERROR_PREFIXES) else '',
                                   color=(1,.65,.45,1),font_size=sp(14),size_hint_y=None,height=dp(36))
        if self.status.text:self.add_widget(self.status)
        self.bind(size=self._arrange)
        self._arrange()

    def _arrange(self, *_):
        tiny = self.height < dp(215)
        portrait = self.width < dp(480) and self.height > dp(400)
        self.identity.height = dp(52)
        self.actions.cols = 2 if portrait else len(self.actions.children)
        rows = (len(self.actions.children) + self.actions.cols - 1) // self.actions.cols
        self.actions.height = rows * dp(52) + (rows - 1) * dp(6)
        self.hero.orientation = 'vertical' if portrait else 'horizontal'
        self.match.size_hint = (1, 0.60) if portrait else (0.66, 1)
        self.season.size_hint = (1, 0.40) if portrait else (0.34, 1)
        self._align_play()

    def _align_play(self, *_):
        if self.play.parent is not self.footer:
            return
        for button, side in ((self.training, 'x'), (self.play, 'right')):
            button.size_hint = (None, None)
            button.width=max(1,(self.footer.width-dp(8))/2)
            button.pos_hint = {side: 0 if side == 'x' else 1, 'y': 0}


class PlayerScreen(FloatLayout):
    def __init__(self, menu):
        super().__init__()
        self.menu = menu
        self.game = menu.game
        self.panel = EdgePanel(orientation='vertical', size_hint=(None, None), padding=dp(14), spacing=dp(8))
        self.panel.canvas.before.remove(self.panel.edge)
        self.title_label=BoundedLabel(text='YOUR PLAYER', bold=True, font_size=sp(18),size_hint_y=None,height=dp(28))
        self.panel.add_widget(self.title_label)
        existing = menu.game._profile_return == 'hub'
        self.world_creation = edition.is_world() and not existing
        if self.world_creation and self.game._player_draft is None:
            self.game._player_draft = {'name':'','nationality':self.game.career.nationality,
                                       'country':self.game.career.current_league.country}
        self.draft = self.game._player_draft if self.world_creation else None
        self.name = TextInput(text=(menu.game.career.player_name if getattr(menu.game,'_profile_name_draft',None) is None else menu.game._profile_name_draft) if existing else self.draft['name'] if self.draft else '',
                              hint_text='Player name', multiline=False, write_tab=False,
                              font_size=sp(17), padding=[dp(12), dp(12)],
                              size_hint_y=None, height=dp(52), background_normal='', background_active='',
                              background_color=(0, 0, 0, 0), foreground_color=INK, hint_text_color=MUTED, cursor_color=GREEN)
        with self.name.canvas.before:
            Color(0.08, 0.17, 0.20, 1)
            self._name_background = RoundedRectangle(radius=[dp(8)])
            self._name_border_color = Color(0.25, 0.42, 0.44, 0.7)
            self._name_border = Line(rounded_rectangle=(0, 0, 1, 1, dp(8)), width=1)
            Color(1, 1, 1, 1)
        self.name.bind(pos=self._field_rect, size=self._field_rect, focus=self._field_rect, line_height=self._field_rect)
        self._field_rect()
        self.panel.add_widget(self.name)
        if self.world_creation:
            self.name.bind(text=lambda _,text:self.draft.update(name=text))
            choices = self.choices = BoxLayout(size_hint_y=None,height=dp(52),spacing=dp(8))
            self.country_buttons={}
            for field in ('nationality','country'):
                button=CreationTile('',lambda key=field:self.choose_country(key),localize=False)
                self.country_buttons[field]=button;choices.add_widget(button)
            self.panel.add_widget(choices);self._country_labels()
            favourite=self.draft.get('favourite','');team=next((t for l in self.game.career.domestic_leagues() for t in l.clubs if t.uid==favourite),None) if favourite else None
            label=self.game.career.display_club(team) if team else 'FAVOURITE CLUB'
            self.favourite=CreationTile(label,self.choose_favourite,localize=not bool(team));choices.add_widget(self.favourite)
        message = menu.game.career.message
        error = message if message.startswith(MENU_ERROR_PREFIXES) else ''
        self.helper = BoundedLabel(text=error,color=(1,.65,.45,1),font_size=sp(14),size_hint_y=None,height=dp(40))
        if error and not self.world_creation:self.title_label.text=error
        if self.world_creation and error:
            self.title_label.text=error;self.title_label.font_size=sp(11)
        self.trophy_scroll = None
        self.objectives = None
        if existing:
            from development_ui import ObjectivesSummary
            self.objective_scroll=None
            self.panel.remove_widget(self.name)
            self.objectives=ObjectivesSummary(menu,self.name)
            self.contract_info=self.objectives.contract_info
            if not error:self.title_label.text='PLAYER STATS'
            self.panel.add_widget(self.objectives)
        actions = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8))
        actions.add_widget(CreationTile('HELP', lambda: menu.action('help')))
        actions.add_widget(CreationTile('CANCEL', lambda: menu.action('cancel_profile')))
        self.actions=actions
        actions.add_widget(CreationTile('SAVE' if existing else 'CONTINUE',
                                    lambda: self.submit(), accent=True))
        self.panel.add_widget(actions)
        self.add_widget(self.panel)
        self.name.bind(on_text_validate=lambda *_: self.submit())
        self.bind(pos=self._fit, size=self._fit)
        self.panel.bind(minimum_height=self._fit)
        self._fit()

    def choose_favourite(self):
        from lifestyle_ui import FavouritePicker
        FavouritePicker(self).open()

    def _field_rect(self, *_):
        self._name_background.pos, self._name_background.size = self.name.pos, self.name.size
        self._name_border.rounded_rectangle = (self.name.x, self.name.y, self.name.width, self.name.height, dp(8))
        self._name_border_color.rgba = GREEN if self.name.focus else (0.25, 0.42, 0.44, 0.7)
        vertical = max(dp(8), (self.name.height - self.name.line_height) / 2)
        self.name.padding = (dp(12), vertical, dp(12), vertical)

    def submit(self):
        self.name.focus = False
        self.menu.action('save_profile', dict(self.draft, name=self.name.text) if self.world_creation else self.name.text)

    @localized_call
    def _country_labels(self):
        for field,button in self.country_buttons.items():
            button.text=self.game.i18n.tr('Nationality: {country}' if field=='nationality' else 'Starting country: {country}',
                                         country=self.game.i18n.country(self.draft[field])).replace(': ', ':\n', 1)

    @localized_call
    def choose_country(self,field):
        if not self.world_creation:return
        self.name.focus=False
        popup=PlayerCountryPicker(self,field)
        self.game._country_popup=popup
        popup.bind(on_dismiss=lambda *_:setattr(self.game,'_country_popup',None))
        popup.open()

    def _fit(self, *_):
        compact = self.height < dp(310) if self.world_creation else self.height < dp(360)
        if self.world_creation:
            self.title_label.height=dp(24 if compact else 28)
            row_height=dp(48 if compact else 52)
            stacked=self.width<dp(480) and self.height>dp(360)
            self.choices.orientation='vertical' if stacked else 'horizontal'
            self.name.height=self.actions.height=row_height
            self.choices.height=row_height*3+dp(16) if stacked else row_height
            for button in self.choices.children:button.height=row_height
            self.helper.height=0 if compact else dp(36)
            self.helper.opacity=0 if compact else 1
        if self.objectives is not None:
            self.objectives.height=max(dp(130),min(dp(330),self.height-dp(128)))
            self.name.height=self.actions.height=dp(48)
            self.title_label.height=dp(24)
        self.panel.padding = dp(8 if compact and self.world_creation else 10 if compact else 14)
        self.panel.spacing = dp(4 if compact and self.world_creation else 6 if compact else 8)
        if self.objectives is not None:
            self.panel.padding=dp(10);self.panel.spacing=dp(6)
        self.panel.size = (min(self.width - dp(24), dp(720 if self.world_creation else 650 if self.objectives is not None else 420)), min(self.height - dp(16), self.panel.minimum_height))
        self.panel.center = self.center



class PlayerCountryPicker(LocalizedPopup):
    """Offline country search with bounded pages and canonical callback values."""
    def __init__(self,screen,field):
        self.screen=screen;self.game=screen.game;self.field=field;self.page=0
        body=BoxLayout(orientation='vertical',spacing=dp(4),padding=dp(4))
        self.search=TextInput(hint_text='Search countries',multiline=False,write_tab=False,
                              size_hint_y=None,height=dp(48),font_size=sp(14))
        body.add_widget(self.search)
        self.grid=GridLayout(cols=2,spacing=dp(4));body.add_widget(self.grid)
        nav=BoxLayout(size_hint_y=None,height=dp(48),spacing=dp(4))
        self.previous=MenuTile('PREVIOUS',lambda:self.move(-1));nav.add_widget(self.previous)
        self.counter=BoundedLabel(halign='center',size_hint_x=.4);nav.add_widget(self.counter)
        self.next=MenuTile('NEXT',lambda:self.move(1));nav.add_widget(self.next)
        nav.add_widget(MenuTile('CANCEL',lambda:self.dismiss()));body.add_widget(nav)
        super().__init__(title='NATIONALITY' if field=='nationality' else 'STARTING COUNTRY',
                         content=body,size_hint=(.96,.96),auto_dismiss=False)
        self.search.bind(text=self.filter);self.bind(size=self._render)
        self._render()

    def filter(self,*_):
        if len(self.search.text)>64:self.search.text=self.search.text[:64]
        self.page=0;self._render()

    def move(self,step):
        self.page+=step;self._render()

    @localized_call
    def _render(self,*_):
        query=self.search.text.strip().casefold()
        rows=sorted((self.game.i18n.country(c),c) for c in WORLD_COUNTRIES
                    if not query or query in c.casefold() or query in self.game.i18n.country(c).casefold())
        count=2 if self.height<dp(330) else 6
        pages=max(1,math.ceil(len(rows)/count));self.page=max(0,min(self.page,pages-1))
        self.counter.text=f'{self.page+1}/{pages}';self.previous.disabled=self.page==0;self.next.disabled=self.page==pages-1
        self.grid.clear_widgets()
        for label,country in rows[self.page*count:(self.page+1)*count]:
            self.grid.add_widget(MenuTile(label,lambda key=country:self.select(key),localize=False,
                                          accent=self.screen.draft[self.field]==country))
        if not rows:self.grid.add_widget(BoundedLabel(text='No countries found.'))

    def select(self,country):
        if country not in WORLD_COUNTRIES:return
        self.screen.draft[self.field]=country;self.screen._country_labels();self.dismiss()


class StandingsRulesDialog(ModalView):
    """Full key for the current game rules; action stays reachable on short screens."""
    def __init__(self,zones,localizer):
        super().__init__(size_hint=(None,None),auto_dismiss=False,background='',
                         background_color=(0,0,0,0),overlay_color=(0,0,0,.68))
        self.panel=EdgePanel(orientation='vertical',padding=dp(14),spacing=dp(6),background_alpha=1)
        self.heading=FlowLabel(text='Current game format',bold=True,color=GREEN,font_size=sp(17))
        self.panel.add_widget(self.heading)
        self.scroller=ScrollView(do_scroll_x=False,size_hint_y=None)
        self.body=BoxLayout(orientation='vertical',size_hint_y=None,spacing=dp(6))
        self.body.bind(minimum_height=self.body.setter('height'))
        self.scroller.add_widget(self.body);self.panel.add_widget(self.scroller)
        if zones.archived:
            self.body.add_widget(FlowLabel(text='Archived tier: moves to Division 2 next season.',font_size=sp(14)))
        else:
            for field,source,empty in (
                ('promotion','P: Promotion {places}','P: No promotion'),
                ('playoff','PO: Playoff {places}','PO: No playoffs'),
                ('relegation','R: Relegation {places}','R: No relegation')):
                places=getattr(zones,field)
                text=localizer.tr(source,places=', '.join(map(str,places))) if places else localizer.tr(empty)
                self.body.add_widget(FlowLabel(text=text,font_size=sp(14),color=ZONE_COLOURS[field] if places else MUTED))
            if zones.playoff:
                self.body.add_widget(FlowLabel(text='Playoff results decide promotion or relegation.',font_size=sp(13)))
            if zones.provisional:
                self.body.add_widget(FlowLabel(text='Country-specific regulations are still being implemented.',font_size=sp(13),color=MUTED))
        self.back=MenuTile('BACK',self.dismiss);self.panel.add_widget(self.back)
        self.add_widget(self.panel);self.body.bind(minimum_height=self._fit);self.heading.bind(height=self._fit)
        self.bind(on_open=self._opened,on_dismiss=self._closed);self._fit()

    def _fit(self,*_):
        self.width=min(Window.width-dp(24),dp(520))
        compact=Window.height<dp(280)
        self.panel.padding=dp(8 if compact else 14);self.panel.spacing=dp(4 if compact else 6)
        self.back.height=dp(48 if compact else 52)
        overhead=sum(self.panel.padding[1::2])+self.panel.spacing*2+self.heading.height+self.back.height
        self.scroller.height=max(dp(24),min(self.body.minimum_height,Window.height-dp(24)-overhead))
        self.height=min(Window.height-dp(16),max(dp(150),overhead+self.scroller.height))
    def _opened(self,*_):Window.bind(size=self._fit);self._fit()
    def _closed(self,*_):Window.unbind(size=self._fit)


class CompactTable(EdgePanel):
    """All rows remain accessible through pages; no horizontal or vertical scroll."""
    def __init__(self, title, headings, rows, focus=None, summary=None, detail=None, title_localize=True, zones=None, standings=False, opening_row=None, caption_actions=()):
        self._localizer=current()
        super().__init__(orientation='vertical', padding=dp(6), spacing=dp(3))
        self.headings, self.rows, self.focus = tuple(headings), list(rows), focus
        self.summary, self.detail = summary, detail
        self.standings = standings
        self.opening_row = opening_row
        self.page_anchor = opening_row
        self.zones=zones;self.rules_popup=None
        self.show_detail = False
        self.page = 0
        self.page_size = 1
        self.title = BoundedLabel(text=title, localize=title_localize, display=standings, bold=True, color=GREEN, font_size=sp(14 if standings else 12),
                                  size_hint_y=None, height=dp(24 if standings else 20))
        self.caption = self.title
        if zones is not None:
            marker=lambda places:f'{places[0]}-{places[-1]}' if places else '-'
            legend=self._localizer.tr('Rules: P {up} / PO {playoff} / R {down}',
                       up=marker(zones.promotion),playoff=marker(zones.playoff),down=marker(zones.relegation))
            self.zone_legend=MenuTile(legend,self.show_rules)
            self.zone_legend.font_size=sp(12);self.zone_legend.height=dp(48);self.zone_legend.shorten=False
            self.caption = self.zone_legend
            if standings:
                self.zone_legend.size_hint_x = 1.25
                caption_actions = (self.zone_legend,)
        if caption_actions:
            self.caption = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(5))
            self.title.size_hint_y = 1
            self.caption.add_widget(self.title)
            for button in caption_actions:
                button.size_hint_y = 1
                self.caption.add_widget(button)
        self.add_widget(self.caption)
        self.head = BoxLayout(size_hint_y=None, height=dp(22), spacing=dp(3))
        self.add_widget(self.head)
        self.lines = BoxLayout(orientation='vertical')
        self.add_widget(self.lines)
        self.controls = GridLayout(cols=5,size_hint_y=None, height=dp(52), spacing=dp(6))
        self.previous = MenuTile('PREVIOUS', lambda: self.move(-1))
        self.next = MenuTile('NEXT', lambda: self.move(1))
        self.controls.add_widget(self.previous)
        self.counter = BoundedLabel(halign='center', font_size=sp(11), size_hint_x=None, width=dp(46))
        self.controls.add_widget(self.counter)
        self.controls.add_widget(self.next)
        if focus:
            self.controls.add_widget(MenuTile('MY POSITION', self.jump_to_focus))
        if detail:
            self.controls.add_widget(MenuTile('STATS', self.toggle_detail))
        self.add_widget(self.controls)
        self.bind(size=self._render)
        self._render()

    @localized_call
    def show_rules(self):
        if self.zones is None or self.rules_popup is not None:return
        popup=StandingsRulesDialog(self.zones,self._localizer)
        self.rules_popup=popup
        popup.bind(on_dismiss=lambda *_:setattr(self,'rules_popup',None))
        popup.open()

    def move(self, amount):
        self.page = max(0, min(self.pages - 1, self.page + amount))
        self.page_anchor = self.page * self.page_size
        self._render()

    @property
    def pages(self):
        return max(1, math.ceil(len(self.rows) / self.page_size))

    def jump_to_focus(self):
        index = next((i for i, row in enumerate(self.rows) if str(row[1]) == self.focus), 0)
        self.page_anchor = index
        self.page = index // self.page_size
        self._render()

    def toggle_detail(self):
        if not self.detail:
            return
        self.show_detail = not self.show_detail
        self._render()

    def _cells(self, row, values, indices, heading=False, highlighted=False, zone=''):
        count = len(indices)
        for index in indices:
            weight = 0.48 if index == 1 else 0.52 / max(1, count - 1)
            larger = self.standings and (index == 1 or index == len(self.headings) - 1)
            wrap = larger and index == 1 and not heading and row.height >= dp(30)
            label = BoundedLabel(text=str(values[index]), localize=heading, display=heading and self.standings,
                                  font_size=sp(14 if larger else 12),
                                  bold=heading or highlighted or larger, max_lines=2 if wrap else 1,
                                  color=ZONE_COLOURS[zone] if zone and index==0 else GREEN if heading or (highlighted and self.zones is None) else INK,
                                  size_hint_x=weight,
                                  halign='left' if index == 1 else 'center')
            if wrap:
                label.shorten = False
            row.add_widget(label)

    @localized_call
    def _render(self, *_):
        if not hasattr(self, 'controls'):
            return
        line_height = max(dp(36), sp(14) * 2.2) if self.standings else max(dp(24), sp(12) * 1.35)
        if self.zones is not None:
            self.zone_legend.font_size=sp(10.5 if self.width<dp(280) else 12)
            short=self.height<dp(220)
            narrow=self.width<dp(280) and len(self.controls.children)>3
            self.padding=dp(4 if short else 6);self.spacing=dp(2 if short else 3)
            self.head.height=dp(18 if short else 22)
            self.controls.cols=3 if narrow else len(self.controls.children)
            self.controls.cols_minimum={i:dp(48) for i in range(self.controls.cols)}
            self.controls.height=dp(110 if narrow else 48 if short else 52)
            for control in self.controls.children:
                if isinstance(control,MenuTile):
                    control.height=dp(52 if narrow or not short else 48)
                    control.font_size=sp(11 if narrow else 13);control.shorten=not narrow
            if short or not self.standings:
                line_height=max(dp(22 if short else 24),sp(12)*1.35)
        else:
            self.controls.cols = len(self.controls.children)
        overhead = (sum(self.padding[1::2]) + self.spacing * (len(self.children) - 1)
                    + self.caption.height + self.head.height + self.controls.height)
        available = max(line_height, self.height - overhead)
        self.page_size = max(1, int(available // line_height))
        if self.page_anchor is not None:
            self.page = self.page_anchor // self.page_size
        self.page = max(0, min(self.page, self.pages - 1))
        indices = (self.detail if self.show_detail else self.summary) if self.summary else tuple(range(len(self.headings)))
        if self.summary and self.width >= dp(720) and not self.show_detail:
            indices = tuple(range(len(self.headings)))
        self.head.clear_widgets()
        self._cells(self.head, self.headings, indices, heading=True)
        self.lines.clear_widgets()
        start = self.page * self.page_size
        self.visible_rows = self.rows[start:start + self.page_size]
        for offset, values in enumerate(self.visible_rows):
            row = BoxLayout(size_hint_y=None, height=line_height, spacing=dp(3))
            highlighted = (start + offset == self.opening_row
                           or self.focus is not None and str(values[1]) == self.focus)
            zone=self.zones.at(start+offset+1) if self.zones else ''
            row.standing_zone=zone
            with row.canvas.before:
                if zone:
                    colour=ZONE_COLOURS[zone];Color(*colour[:3],.28 if highlighted else .14)
                elif highlighted and self.zones is not None:Color(.12,.20,.28,.92)
                else:Color(0.10, 0.35, 0.28, 0.75 if highlighted else 0.18 if offset % 2 == 0 else 0.02)
                background = Rectangle(pos=row.pos, size=row.size)
            row.bind(pos=lambda w, v, bg=background: setattr(bg, 'pos', v),
                     size=lambda w, v, bg=background: setattr(bg, 'size', v))
            if self.standings and highlighted and self.zones is not None:
                with row.canvas.before:
                    Color(*GREEN)
                    stripe = Rectangle(pos=row.pos, size=(dp(2), row.height))
                row.bind(pos=lambda _, pos, stripe=stripe: setattr(stripe, 'pos', pos))
            self._cells(row, values, indices, highlighted=highlighted,zone=zone)
            self.lines.add_widget(row)
        self.counter.text = f'{self.page + 1}/{self.pages}'
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page == self.pages - 1


class BrandMark(BoxLayout):
    """Licensed sports display face with a subordinate author credit."""
    def __init__(self, centered=False, word='SCORER', with_icon=False, **kwargs):
        super().__init__(orientation='vertical', spacing=0, **kwargs)
        alignment = 'center' if centered else 'left'
        self.wordmark = BoundedLabel(text=word, localize=False, font_name='assets/fonts/ScorerRetro.ttf',
                                     font_size=sp(32), halign=alignment, size_hint_y=0.70)
        self.credit = BoundedLabel(text='by clemir', localize=False, font_name='assets/fonts/ScorerRetro.ttf',
                                   font_size=sp(11), halign=alignment, color=MUTED, size_hint_y=0.30)
        if with_icon:
            # Give the S and remaining letters the same line, independent of
            # the credit below. The icon's inset and font cap height then align.
            row = BoxLayout(size_hint_y=0.70, spacing=dp(2))
            self.icon = Image(source='assets/icon.png', size_hint_x=None)
            self.wordmark.size_hint_y = 1
            row.add_widget(self.icon)
            row.add_widget(self.wordmark)
            credit_row = BoxLayout(size_hint_y=0.30)
            self.credit.size_hint_y = 1
            credit_row.add_widget(self.credit)
            def align_icon(*_):
                self.icon.width = row.height
                credit_row.padding = (row.height + dp(2), 0, 0, 0)
            row.bind(height=align_icon)
            align_icon()
            self.add_widget(row)
            self.add_widget(credit_row)
        else:
            self.add_widget(self.wordmark)
            self.add_widget(self.credit)


class SeasonRecordsScreen(BoxLayout):
    """Read-only global division tables; publishing belongs to season review."""
    def __init__(self,menu):
        super().__init__(orientation='vertical',spacing=dp(6))
        g=menu.game;b=g.leaderboard
        tabs=BoxLayout(size_hint_y=None,height=dp(48),spacing=dp(8));self.category_buttons=[]
        for division in (1,2):
            button=MenuTile(g.i18n.tr('Division {tier}',tier=division),lambda d=division:menu.action('leaderboard_division',d),accent=b.division==division)
            tabs.add_widget(button);self.category_buttons.append(button)
        self.add_widget(tabs);self.tabs=tabs
        self.status=BoundedLabel(text=b.status,color=MUTED,font_size=sp(12),size_hint_y=None,height=dp(24));self.add_widget(self.status)
        self.table=SeasonRecordTable('LEADERBOARD',('PLAYER','GOALS'),[(e['player'],e['goals'])for e in b.entries],summary=(0,1),focus='')
        self.add_widget(self.table)
        self.bind(height=self._fit_board);self._fit_board()

    def _fit_board(self,*_):
        self.spacing=dp(2 if self.height<dp(190) else 6)
        self.status.height=0 if self.height<dp(170) and not self.status.text else dp(24)

class SeasonRecordTable(CompactTable):
    def _render(self,*_):
        if not hasattr(self,'controls'):return
        self.title.height=0;self.title.opacity=0
        self.padding=dp(4);self.spacing=dp(2);self.controls.height=dp(48);self.head.height=dp(20)
        super()._render(*_)
        self.lines.add_widget(Widget())  # Flexible space belongs below the records.


class ClubButton(MenuTile):
    def __init__(self,menu,**kwargs):
        self.club_kit=menu.game.career.kit_for_club(menu.game.career.club) if menu.game.career.club else ((.1,.2,.25,1),)*4
        super().__init__(menu.game.career.display_club(menu.game.career.club) if menu.game.career.club else menu.game.i18n.tr('NO CLUB'),lambda:menu.action('club'),localize=False,**kwargs)
        self.disabled=menu.game.career.club is None
        with self.canvas.before:
            self._club_stripe_color=Color(*self.club_kit[3])
            self._club_stripe=RoundedRectangle(radius=[dp(3)])
        self._club_recolour();self._relief()
    def _fit(self,*_):
        self.text_size=(max(1,self.width-dp(32)),max(1,self.height-dp(12)))
    def _relief(self,*_):
        super()._relief(*_)
        self._club_recolour()
    def _club_recolour(self):
        primary,_,_,secondary=self.club_kit
        factor=.78 if self.state=='down' else 1.
        self._face_color.rgba=tuple(c*factor for c in primary[:3])+(1,)
        self._light_color.rgba=secondary
        if hasattr(self,'_club_stripe'):
            self._club_stripe.pos=(self.x+dp(4),self.y+dp(5));self._club_stripe.size=(dp(7),max(1,self.height-dp(10)))
            self._club_stripe_color.rgba=secondary
        self.color=(.025,.035,.04,1) if sum(primary[i]*v for i,v in enumerate((.2126,.7152,.0722)))>.48 else (.98,.98,.95,1)
