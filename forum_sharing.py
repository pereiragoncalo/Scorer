"""Publish an explicitly selected career snapshot using the forum's member API."""
import json
from http.client import HTTPException, HTTPSConnection
from http.cookies import SimpleCookie
from threading import Thread

HOST = 'scorer.clemir.com'
CATEGORY = 'career-stories'


def choices(game):
    career = game.career
    result = {}
    report = career.press_state.get('report') or {}
    goals = report.get('goals', 0)
    if goals:
        home, away = report['score']
        scoreline = f"{report['home']} {home}–{away} {report['away']}"
        result['Goals'] = (scoreline, f"{scoreline}\nMy goals: {goals}\n{report['date']}", 'goals')
        if goals >= 3:
            result['Hat-trick'] = ('Hat-trick · ' + scoreline, f"I scored {goals} goals.\n{scoreline}\n{report['date']}", 'achievement')
    if career.club:
        league = career.current_league
        title = game.i18n.league(career, league) + f' · {career.season}'
        rows = [f'{rank}. {career.display_club(team)} — {team.points} pts ({team.played} played)'
                for rank, team in enumerate(league.table(), 1)]
        if rows:
            result['Standings'] = (title, title + '\n' + '\n'.join(rows), 'standings')
    for trophy in reversed(career.honours.get('trophies', [])):
        if trophy['competition'].startswith('scorer:'):
            result['Golden Boot'] = (trophy['title'], f"{trophy['title']} · {trophy['team']} · {trophy['season']}", 'achievement')
            break
    return result


class ForumError(Exception):
    pass


def publish(credentials, snapshot):
    from network_tls import verified_context
    connection = HTTPSConnection(HOST, timeout=12, context=verified_context())
    headers = {'Content-Type': 'application/json', 'Origin': 'https://' + HOST}
    def post(path, data):
        connection.request('POST', '/api/v1' + path, json.dumps(data).encode(), headers)
        response = connection.getresponse()
        payload = response.read()
        if not 200 <= response.status < 300:
            messages = {401:'Check your verified forum account, password and authentication code.',
                        403:'Your account cannot publish this topic.', 429:'Too many requests. Try again later.',
                        422:'Check the sign-in fields and try again.'}
            if response.status >= 500 and path == '/forum/topics':
                raise ForumError('Publication unconfirmed. Check Career Stories before trying again.')
            raise ForumError(messages.get(response.status, f'Forum returned HTTP {response.status}.'))
        return response, json.loads(payload)
    try:
        response, _ = post('/auth/login', credentials)
        cookies = SimpleCookie()
        for line in response.headers.get_all('Set-Cookie', []):
            cookies.load(line)
        if not cookies:
            raise ForumError('Forum sign-in did not return a session.')
        headers['Cookie'] = '; '.join(f'{key}={value.coded_value}' for key,value in cookies.items())
        title, body, tag = snapshot
        try:
            _, topic = post('/forum/topics', dict(title=title.strip()[:160],body=body,category=CATEGORY,tags=[tag]))
            return topic['slug']
        except (OSError, ValueError, KeyError, HTTPException) as error:
            raise ForumError('Publication unconfirmed. Check Career Stories before trying again.') from error
    finally:
        if 'Cookie' in headers:
            try:
                connection.request('POST', '/api/v1/auth/logout', b'{}', headers)
                connection.getresponse().read()
            except (OSError, HTTPException):
                pass
        connection.close()


def open_composer(game):
    from kivy.clock import Clock
    from kivy.metrics import dp
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.button import Button
    from kivy.uix.label import Label
    from kivy.uix.popup import Popup
    from kivy.uix.scrollview import ScrollView
    from kivy.uix.spinner import Spinner
    from kivy.uix.textinput import TextInput

    items = choices(game) if game.family.social else {}
    panel = BoxLayout(orientation='vertical', spacing=dp(6))
    scroll = ScrollView(do_scroll_x=False)
    fields = BoxLayout(orientation='vertical', size_hint_y=None, spacing=dp(6))
    fields.bind(minimum_height=fields.setter('height'))
    scroll.add_widget(fields)
    panel.add_widget(scroll)
    popup = Popup(title='Scorer World · Career Stories', content=panel, size_hint=(.96,.94), auto_dismiss=False)
    controls = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(6))
    panel.add_widget(controls)
    close = Button(text='Close')
    close.bind(on_release=popup.dismiss)
    controls.add_widget(close)
    if not items:
        message = ('Enable public features in Family Controls to share.'
                   if not game.family.social else 'No goals, league table or individual awards to share yet.')
        fields.add_widget(Label(text=message, text_size=(game.width*.8,None), size_hint_y=None, height=dp(78)))
        popup.open()
        return

    select = Spinner(text=next(iter(items)), values=list(items), size_hint_y=None, height=dp(44))
    preview = TextInput(readonly=True, size_hint_y=None, height=dp(110))
    def show(*_):
        title, body, _ = items[select.text]
        preview.text = title + '\n\n' + body
    show()
    select.bind(text=show)
    fields.add_widget(select)
    fields.add_widget(preview)
    def field(hint, secret=False):
        widget = TextInput(hint_text=hint, password=secret, multiline=False, size_hint_y=None, height=dp(45))
        fields.add_widget(widget)
        return widget
    email = field('Verified forum email')
    password = field('Forum password', True)
    otp = field('Authenticator code (staff only)', True)
    status = Label(text='Visible publicly under your forum username.', size_hint_y=None, height=dp(58))
    status.text_size = (game.width*.8, None)
    status.bind(width=lambda widget,width:setattr(widget,'text_size',(width,None)))
    fields.add_widget(status)
    send = Button(text='Publish to forum')
    controls.add_widget(send)
    def submit(*_):
        if send.disabled or not game.family.social:
            return
        if not email.text.strip() or not password.text:
            status.text = 'Enter your forum email and password.'
            return
        data = dict(email=email.text.strip(), password=password.text, otp=otp.text.strip())
        snapshot = items[select.text]
        password.text = otp.text = ''
        send.disabled = close.disabled = select.disabled = True
        status.text = 'Publishing…'
        def finish(message, success):
            close.disabled = False
            send.disabled = select.disabled = success
            status.text = message
            if success:
                preview.text = message
        def worker():
            try:
                slug = publish(data, snapshot)
                message, done = 'Published: https://' + HOST + '/forum/' + slug, True
            except ForumError as error:
                message, done = str(error), 'unconfirmed' in str(error)
            except Exception:
                message, done = 'Could not connect to the forum.', False
            finally:
                data.clear()
            Clock.schedule_once(lambda _:finish(message,done))
        Thread(target=worker, daemon=True).start()
    send.bind(on_release=submit)
    popup.open()
