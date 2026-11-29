"""Paged standings for every current-season competition involving the player."""
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.modalview import ModalView
from menu_ui import MenuTile,CompactTable,BoundedLabel,EdgePanel
from competition_views import involved_competitions

class StandingsScreen(BoxLayout):
    def __init__(self,menu):
        super().__init__(orientation='vertical',spacing=dp(4))
        self.menu=menu;self.game=menu.game;self.c=self.game.career
        self.entries=involved_competitions(self.c)
        key=getattr(self.game,'standings_key','')
        if key not in dict(self.entries):key=self.entries[0][0]
        self.game.standings_key=key
        self.key=key;self.competition=dict(self.entries)[key]
        cup=self.competition
        if key.startswith('league:'):
            league=cup
            rows=[(menu._standing_position(league,i+1),self.c.display_club(club),club.played,club.won,club.drawn,club.lost,club.goals_for,club.goals_against,club.goal_difference,club.points) for i,club in enumerate(league.table())]
            self.table=CompactTable(self.title(key,cup),('POS','CLUB','P','W','D','L','GF','GA','GD','PTS'),rows,focus=self.c.display_club(self.c.club) if self.c.club and self.c.club in league.clubs else None,summary=(0,1,2,8,9),detail=(0,1,3,4,5,6,7),title_localize=False,zones=menu._table_zones(league),standings=True)
        else:
            group=getattr(self.game,'standings_group',0)%max(1,len(cup.groups))
            self.game.standings_group=group
            tab=getattr(self.game,'standings_tab','auto')
            show_table=bool(cup.groups) and tab != 'fixtures'
            actions = ()
            if cup.groups:
                actions = (
                    MenuTile(self.game.i18n.tr('Group {number}', number=group+1),
                             lambda: self.group(1), localize=False),
                    MenuTile('FIXTURES' if show_table else 'STANDINGS',
                             lambda: self.tab('fixtures' if show_table else 'table')),
                )
            if show_table:
                actor = 'nation:' + self.c.nationality if cup.national else self.c.club.uid if self.c.club else ''
                focus = menu._competition_team_name(cup.teams[actor]) if actor in cup.groups[group] else None
                rows=[]
                for i,r in enumerate(cup.table(group)):
                    rows.append((i+1,menu._competition_team_name(cup.teams[r['uid']]),r['p'],r['w'],r['d'],r['l'],r['gf'],r['ga'],r['gf']-r['ga'],r['pts']))
                self.table=CompactTable(self.title(key,cup),('POS','CLUB','P','W','D','L','GF','GA','GD','PTS'),rows,focus=focus,summary=(0,1,2,8,9),detail=(0,1,3,4,5,6,7),title_localize=False,standings=True,caption_actions=actions)
            else:
                from international_calendar import match_date
                rows=[]
                for _,f in sorted(enumerate(cup.fixtures),key=lambda item:(item[1]['week'],item[1].get('date',''),item[0])):
                    score='–' if f['score'] is None else '{}–{}'.format(*f['score'])
                    if f.get('penalties'):score+=' ({}–{})'.format(*f['penalties'])
                    d=match_date(self.c.season,cup,f)
                    stage=f['stage'] if f['group'] is None else self.game.i18n.tr('Group {number}',number=f['group']+1)
                    rows.append((d.strftime('%d/%m'),menu._competition_team_name(cup.teams[f['home']])+' vs '+menu._competition_team_name(cup.teams[f['away']]),self.game.i18n.tr(stage),score))
                self.table=CompactTable(self.title(key,cup),('DATE','MATCH','COMPETITION','STATUS'),rows,summary=(0,1,2,3),title_localize=False,standings=True,caption_actions=actions)
        self.add_widget(self.table)

    def title(self,key,cup):
        return self.game.i18n.league(self.c,cup) if key.startswith('league:') else self.game.i18n.tr(cup.title)
    def select(self,key):
        cup=dict(self.entries)[key];group=0
        if not key.startswith('league:'):
            actor='nation:'+self.c.nationality if cup.national else self.c.club.uid if self.c.club else ''
            group=next((i for i,ids in enumerate(cup.groups) if actor in ids),0)
        self.game.standings_key=key;self.game.standings_group=group;self.game.standings_tab='auto';self.menu._signature=None;self.game.draw()
    def move(self,step):
        keys=[k for k,_ in self.entries];self.select(keys[(keys.index(self.key)+step)%len(keys)])
    def group(self,step):
        self.game.standings_group=(self.game.standings_group+step)%len(self.competition.groups);self.game.standings_tab='table';self.menu._signature=None;self.game.draw()
    def tab(self,tab):
        self.game.standings_tab=tab;self.menu._signature=None;self.game.draw()
    def choose(self):
        if getattr(self.game, '_standings_picker', None) is not None:
            return
        popup = ModalView(size_hint=(.94, .92), auto_dismiss=False)
        panel = EdgePanel(orientation='vertical', background_alpha=1)
        panel.add_widget(BoundedLabel(text='COMPETITIONS', display=True, localizer=self.game.i18n,
                                      halign='center', size_hint_y=None, height=dp(30),
                                      bold=True, font_size=sp(17)))
        scroll = ScrollView(do_scroll_x=False, bar_width=dp(4))
        choices = GridLayout(cols=1, size_hint_y=None, spacing=dp(5), padding=(0, 0, dp(6), 0))
        choices.bind(minimum_height=choices.setter('height'))
        for key, cup in self.entries:
            def select(key=key):
                popup.dismiss()
                self.select(key)
            choices.add_widget(MenuTile(self.title(key, cup), select, localize=False,
                                        localizer=self.game.i18n, accent=key == self.key))
        scroll.add_widget(choices)
        panel.add_widget(scroll)
        panel.add_widget(MenuTile('BACK', popup.dismiss, localizer=self.game.i18n))
        popup.add_widget(panel)
        self.game._standings_picker = popup
        popup.bind(on_dismiss=lambda *_: setattr(self.game, '_standings_picker', None))
        popup.open()
