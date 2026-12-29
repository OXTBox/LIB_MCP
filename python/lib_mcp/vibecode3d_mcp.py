"""lib_mcp.vibecode3d_mcp - an installed Vibecode3D as tools, for LM Studio or any program that speaks MCP.

    py -3 vibecode3d_mcp.py [--port 8771] [--code]      the tools (stdio); the program that uses them starts it
    py -3 vibecode3d_mcp.py --setup [--port 8771]       the entry for LM Studio's mcp.json, with this file's own place in it
    py -3 vibecode3d_mcp.py --check [--port 8771]       is Vibecode3D there, and what is open

Needs Python 3 and nothing else. The AI port must be on in the Vibecode3D Library. The Library listens on --port,
the game, editor or tool that it opened on the next number.

The tools read any game, and write only in the user's own games folder (Documents/Vibecode3D/Data/Games). A game that
came with Vibecode3D is never changed: it is copied first. A changed script must compile before it is saved, and the
one before it is kept beside it. --code adds a tool that runs any xTalk, with all the rights of the user.

The answers are written for small models: each says what to do next.
"""
import base64, difflib, json, os, re, shutil, sys, time

if __package__ in (None, ''):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lib_mcp import client
from lib_mcp.client import Client, NotRunning, win_to_local
from lib_mcp.mcp_server import call_tool, schema, serve

PORT = 8771                 # the Library's; main() sets it
MOST = 6000                 # letters in one answer: a small model has room for about 8000 tokens in all
GUIDE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vibecode3d_guide.md')
OFF = ('Vibecode3D does not answer on port %d. You cannot fix this. Tell the user: open the Vibecode3D Library, '
       'click "AI port", then "Turn on". After that, try again.')
INSTRUCTIONS = ('Tools for Vibecode3D, a program with small 3D games written in xTalk. Use the tools yourself; do not tell '
                'the user to do these things by hand. Start with list_games. To change a game that came with Vibecode3D: '
                'copy_game, read_game, change_game, open_game, game_errors. For a new game: game_guide, write_game, open_game.')


class Refused(NotRunning):
    """what the model asked for cannot be done; the text says what to do instead"""


# ------------------------------------------------------------------ the two ports

def library(route, body=None, method='POST', timeout=30):
    try:
        ok, text = Client(PORT).request(method, route, body, timeout=timeout)
    except NotRunning:
        raise Refused(OFF % PORT)
    if text.startswith('bad or missing X-Token'):
        raise Refused(OFF % PORT)
    return text


def value(expression):
    return library('/eval', expression).strip()


def opened():
    """what listens on the next port: 'Play Simple Test1', another window's name, or None"""
    try:
        ok, text = Client(PORT + 1).request('GET', '/ping', timeout=6)
    except NotRunning:              # a password file alone does not mean that a game is open
        return None
    m = re.search(r'\| target (.*?) open: ', text)
    return m.group(1) if ok and m else None


PAUSED = (' It is paused: another window is in front, or its pause menu is open. Tell the user to click in the game to play it; '
          'errors that come while it plays are only seen after that, with game_errors.')


def paused():
    """True when the open game waits: Windows gave the front to another program, or the pause menu is open"""
    code = 'global bPaused\nput "paused:" && (bPaused is true)'
    try:
        return 'paused: true' in Client(PORT + 1).request('POST', '/run?in=server', code, timeout=6)[1]
    except NotRunning:
        return False


# ------------------------------------------------------------------ the games

def read_text(path):
    with open(path, 'rb') as f:
        return f.read().decode('utf-8-sig', 'replace').replace('\r\n', '\n').replace('\r', '\n')


def write_text(path, text):
    with open(path, 'wb') as f:
        f.write(text.encode('utf-8'))


def key_values(path):
    out = {}
    try:
        for line in read_text(path).split('\n'):
            k, tab, v = line.partition('\t')
            if tab:
                out[k.strip()] = v.strip()
    except OSError:
        pass
    return out


def mine_folder():
    path = value('VL.MineFolder()')
    if not path or path.startswith('ERROR'):
        raise Refused('Vibecode3D did not say where the user\'s own games are. Tell the user.')
    return win_to_local(path)


def games():
    """[{name, folder, script, mine, base}], the user's own first"""
    out = []
    mine = mine_folder()
    places = [(mine, True)] + [(win_to_local(p) + '/common', False) for p in value('VL.Libraries()').split('\n') if p.strip()]
    for place, own in places:
        if not os.path.isdir(place):
            continue
        for folder in sorted(os.listdir(place), key=str.lower):
            path = os.path.join(place, folder)
            g = key_values(os.path.join(path, 'game.txt'))
            if not g or g.get('kind') == 'redist' or not (g.get('script') or g.get('base')):
                continue
            out.append({'name': g.get('name') or folder, 'folder': path, 'script': g.get('script', ''), 'mine': own,
                        'base': g.get('base', ''), 'data': g.get('data', '')})
    return out


def plain(name):
    return re.sub(r'[^a-z0-9]', '', str(name).lower())


def find(name, only_mine=False):
    """the game a model means: 'simpletest1' is Simple Test1"""
    every = games()
    want = plain(name)
    hits = [g for g in every if plain(g['name']) == want or plain(os.path.basename(g['folder'])) == want]
    if only_mine:
        own = [g for g in hits if g['mine']]
        if hits and not own:
            raise Refused('"%s" came with Vibecode3D and must not be changed. Call copy_game first, then change the copy.'
                          % hits[0]['name'])
        hits = own
    if not hits:
        near = difflib.get_close_matches(want, [plain(g['name']) for g in every], 4, 0.5)
        names = [g['name'] for g in every if plain(g['name']) in near]
        raise Refused('There is no game "%s". %s' % (name, 'Did you mean: ' + ', '.join(names) + '?' if names
                                                   else 'Call list_games for the names.'))
    return hits[0]


def script_file(g):
    if not g['script']:
        raise Refused('"%s" is only a saved look of another game and has no script of its own.' % g['name'])
    path = os.path.join(g['folder'], os.path.basename(g['script']))
    if not os.path.isfile(path):
        raise Refused('The script of "%s" is missing.' % g['name'])
    return path


def compiles(script):
    """None, or what is wrong"""
    said = library('/compile', script)
    return None if said.startswith('COMPILES OK') else said.strip()


# What a small model gets wrong with shapes, and the compiler does not see (Qwen3 4B on the owner's laptop, 29 Dec 2026)
SHAPES = {'Sphere': 'radius, rings, sides', 'Box': 'width, height, depth', 'Pyramid': 'sides, radius, height',
          'Prism': 'sides, radius, height', 'Grid': 'columns, rows, spacing'}
SHAPE_LINE = ('Shapes: ' + ', '.join('Mesh.%s(%s)' % x for x in SHAPES.items()) + '. A round ball: Mesh.Sphere(80, 8, 12). '
              'Sizes: a Box 160 wide is as big as a Sphere with radius 80. There are no other ready-made shapes and no files of them.')
MANY = 40                   # rings, sides, columns: more draws thousands of lines, and the game stands still


def shape_calls(script):
    """[(shape, [its parts], the call as written)], comments left out"""
    script = re.sub(r'(?m)(^|\s)(--|#|//).*$', '', script)
    out = []
    for m in re.finditer(r'(?i)\bMesh\.(%s)\s*\(' % '|'.join(SHAPES), script):
        parts, deep, i = [''], 1, m.end()
        while i < len(script):
            c = script[i]
            deep += (c == '(') - (c == ')')
            if not deep:
                break
            if c == ',' and deep == 1:
                parts.append('')
            else:
                parts[-1] += c
            i += 1
        out.append((m.group(1).capitalize(), [x.strip() for x in parts], script[m.start():i + 1]))
    return out


def bad_shapes(script):
    """what would draw wrong, or so much that the game stands still"""
    known = dict((k.lower(), v) for k, v in re.findall(r'(?mi)^\s*constant\s+(\w+)\s*=\s*([\d.]+)', script))
    wrong = []
    for shape, parts, call in shape_calls(script):
        if len(parts) != 3 or not all(parts):
            wrong.append('%s: Mesh.%s needs three parts: (%s).' % (call, shape, SHAPES[shape]))
            continue
        for what, part in zip(SHAPES[shape].split(', '), parts):
            number = known.get(part.lower(), part)
            if what in ('rings', 'sides', 'columns', 'rows') and re.fullmatch(r'[\d.]+', number) and float(number) > MANY:
                wrong.append('%s: %s %s is far too many, the game would stand still. Take 6 to 16.' % (call, number, what))
    return wrong


def not_drawn(script):
    """a warning: things spawned from a mesh that nothing defines. Names put together while it runs are left alone"""
    code = re.sub(r'(?m)(^|\s)(--|#|//).*$', '', script)
    made = re.findall(r'(?i)Mesh\.Define\s+([^\n]*)', code)
    names = [re.match(r'"([^"]*)"\s*,', x) for x in made]
    if not all(names):
        return ''
    names = [x.group(1).lower() for x in names]
    gone = sorted(set(x for x in re.findall(r'(?i)Entity\.Spawn\s*\(\s*"([^"]*)"\s*,', code) if x.lower() not in names))
    if not gone or not names:
        return ''
    return (' BUT nothing would be seen of %s: Entity.Spawn uses that name, and no Mesh.Define makes it. '
            'The names must be the same. Call change_game again for that.' % ', '.join('"%s"' % x for x in gone))


def new_place(name):
    """(title, key, folder) for a new game; the key is letters and digits"""
    title = re.sub(r'[^A-Za-z0-9 _-]', '', str(name)).strip()[:40]
    key = re.sub(r'[^A-Za-z0-9_-]', '', title)
    if not key:
        raise Refused('A name needs letters or digits, A to Z and 0 to 9.')
    if any(plain(g['name']) == plain(title) for g in games()):
        raise Refused('There is a game called "%s" already. Take another name.' % title)
    folder = os.path.join(mine_folder(), key)
    if os.path.exists(folder):
        raise Refused('The folder %s is there already. Take another name.' % key)
    return title, key, folder


def game_txt(title, script, data=''):
    return 'name\t%s\nscript\t%s\n%s' % (title, script, 'data\t%s\n' % data if data else '')


# ------------------------------------------------------------------ errors

ERRORS = {}                  # file -> how long it was when the game was opened


def error_files():
    out = [os.path.join(client.RUNTIME, 'livecode_errors.txt')]
    local = os.environ.get('LOCALAPPDATA') or value('$LOCALAPPDATA')      # value(): these tools run under WSL
    if local and not local.startswith('ERROR'):
        out.insert(0, win_to_local(local.replace('\\', '/')) + '/Vibecode3D/logs/game_errors.txt')
    return out


def errors_from_here():
    """what is in the files now is old: yesterday's errors would send a model after the wrong game"""
    try:
        for path in error_files():
            ERRORS[path] = os.path.getsize(path) if os.path.isfile(path) else 0
    except NotRunning:
        pass


def in_words(entry):
    """game_errors.txt has the engine's numbers ('573,3,1,nosuchthing / ...'); the Library knows them in words"""
    m = re.search(r'\d+,\d+,\d+,?.*$', entry, re.S)
    if '\t' not in entry or not m:
        return entry
    lines = [x.strip().replace('"', '" & quote & "') for x in m.group(0).replace('\n', ' / ').split(' / ') if x.strip()]
    try:
        said = value('DevServer.ErrorText(%s)' % ' & return & '.join('"%s"' % x for x in lines))
    except NotRunning:
        return entry
    return entry if said.startswith('ERROR') or not said else entry[:m.start()].replace('\t', ' ') + '\n' + said


def new_errors():
    found = []
    for path in error_files():
        try:
            size = os.path.getsize(path)
            with open(path, 'rb') as f:
                f.seek(ERRORS.get(path, max(0, size - 3000)) if ERRORS.get(path, 0) <= size else 0)
                text = f.read().decode('utf-8', 'replace').replace('\r', '')
        except OSError:
            continue
        for entry in re.split(r'\n(?=====? )', text):
            if entry.strip() and 'dev server started' not in entry:
                found.append(in_words(entry.strip()))
    return '\n\n'.join(found)[-MOST // 2:]


# ------------------------------------------------------------------ the tools

def t_status(_):
    text = library('/ping', method='GET', timeout=10)
    now = opened()
    said = 'The Vibecode3D Library is there, on port %d.' % PORT if text.startswith('OK') else text
    if not now:
        return said + ' No game is open that you can reach. open_game opens one.'
    if now.startswith('Play '):
        return said + ' Open now: %s.' % now[5:] + (PAUSED if paused() else ' It plays.')
    return said + ' Open now: %s.' % (now + ' (a tool or editor, not a game)')


def t_list(_):
    every = games()
    own = [g['name'] for g in every if g['mine']]
    rest = [g['name'] for g in every if not g['mine']]
    return "The user's own games: %s\n\nGames that came with Vibecode3D: %s" % (', '.join(own) or 'none yet', ', '.join(rest))


def t_open(a):
    g = find(a['name'])
    now = opened()
    if now:
        raise Refused('%s is open now, and only one at a time can be reached. %s' % (
            now[5:] if now.startswith('Play ') else now,
            'Call close_game, then open_game again.' if now.startswith('Play ') else 'Ask the user to close it.'))
    errors_from_here()
    said = value('VL.PlayNamed("%s")' % (os.path.basename(g['folder']) if g['mine'] else g['name']).replace('"', ''))
    if not said.startswith('Started'):
        return 'It did not start. Vibecode3D says: ' + said
    end = time.time() + 40
    while time.time() < end:
        time.sleep(1)
        if opened():
            time.sleep(2)               # its first second of play, for errors
            wrong = new_errors()
            return '%s is open.%s' % (g['name'], ' But it has errors:\n' + wrong if wrong else PAUSED if paused() else ' It plays, no errors so far. '
                                       'You have not seen it: ask the user if it looks right.')
    return ('Vibecode3D started %s, but it does not answer after 40 seconds: it may draw far too many lines, or repeat something '
            'without an end. Ask the user to close it. %s' % (g['name'], new_errors() or 'No error is written down.'))


def t_close(_):
    now = opened()
    if not now:
        return 'No game is open.'
    if not now.startswith('Play '):
        raise Refused('%s is not a game: it may hold unsaved work. Ask the user to close it.' % now)
    try:
        Client(PORT + 1).request('POST', '/run', 'send "quit" to me in 200 milliseconds', timeout=8)
    except NotRunning:
        pass
    for _i in range(15):
        time.sleep(1)
        if not opened():
            return '%s is closed.' % now[5:]
    return '%s did not close. Ask the user to close it.' % now[5:]


def t_errors(_):
    return new_errors() or 'No errors.' + (PAUSED if opened() and paused() else '')


def t_look(_):
    if not opened():
        raise Refused('No game is open. Call open_game first.')
    path = client.RUNTIME + '/vibecode3d_look.png'
    if os.path.isfile(path):
        os.remove(path)
    ok, text = Client(PORT + 1).request('GET', '/snap?file=C:/LIB_MCP/vibecode3d_look.png', timeout=30)
    if not ok or not os.path.isfile(path):
        return 'No picture: ' + text
    with open(path, 'rb') as f:
        data = f.read()
    return [{'type': 'text', 'text': 'A picture of %s.%s' % (opened(), PAUSED if paused() else '')},
            {'type': 'image', 'data': base64.b64encode(data).decode('ascii'), 'mimeType': 'image/png'}]


def page(text, first, what):
    lines = text.split('\n')
    first = max(1, min(int(first or 1), len(lines)))
    out, n = [], first
    size = 0
    while n <= len(lines) and size + len(lines[n - 1]) < MOST:
        out.append(lines[n - 1])
        size += len(lines[n - 1]) + 1
        n += 1
    if n == first:                      # one line longer than an answer
        out, n = [lines[first - 1][:MOST]], first + 1
    more = '' if n > len(lines) else ' More: call it again with from_line %d.' % n
    return '%s, lines %d to %d of %d.%s\n\n%s' % (what, first, n - 1, len(lines), more, '\n'.join(out))


def t_read(a):
    g = find(a['name'])
    text = page(read_text(script_file(g)), a.get('from_line'), 'The script of ' + g['name'])
    return text + '\n\n' + SHAPE_LINE if g['mine'] else text + '\n\nThis one came with Vibecode3D: copy_game first, then change the copy.'


def t_guide(a):
    return page(read_text(GUIDE), a.get('from_line'), 'How a game is written')


def t_copy(a):
    g = find(a['name'])
    source = script_file(g)
    title, key, folder = new_place(a['new_name'])
    size = sum(os.path.getsize(os.path.join(d, f)) for d, _s, fs in os.walk(g['folder']) for f in fs)
    if size > 60000000:
        raise Refused('"%s" is too big to copy (%d MB).' % (g['name'], size // 1000000))
    script = 'Vibecode3D_Play_%s.livecodescript' % key
    old = os.path.basename(source)
    shutil.copytree(g['folder'], folder, ignore=lambda d, names: [
        n for n in names if n in (old, 'game.txt') or n.endswith('.cmd') or n.startswith('before_')])
    write_text(os.path.join(folder, script), read_text(source))
    write_text(os.path.join(folder, 'game.txt'), game_txt(title, script, g['data']))
    return 'Copied. The copy is called "%s" and is the user\'s own: read_game and change_game work on it.' % title


def save(g, script):
    path = script_file(g)
    old = bad_shapes(read_text(path))
    shapes = [x for x in bad_shapes(script) if x not in old]
    if shapes:
        raise Refused('Not saved. ' + ' '.join(shapes) + ' ' + SHAPE_LINE)
    wrong = compiles(script)
    if wrong:
        raise Refused('Not saved, the script would not compile. Nothing was changed.\n' + wrong)
    shutil.copy2(path, os.path.join(g['folder'], 'before_%s.txt' % time.strftime('%Y%m%d_%H%M%S')))
    write_text(path, script)
    if not_drawn(script):
        return 'Saved, it compiles.' + not_drawn(script)
    now = opened()
    return 'Saved, it compiles. ' + ('Call close_game, then open_game, to see it.' if now and now.startswith('Play ')
                                     else 'Call open_game to see it.')


def t_change(a):
    g = find(a['name'], only_mine=True)
    text = read_text(script_file(g))
    old, new = str(a['old_text']).replace('\r\n', '\n'), str(a['new_text']).replace('\r\n', '\n')
    n = text.count(old) if old else 0
    if n != 1:
        raise Refused('Nothing was changed: old_text is %s. Call read_game and copy old_text from it, letter for letter%s.'
                      % ('empty' if not old else 'not in the script' if n == 0 else '%d times in the script' % n,
                         ', with a line more around it' if n > 1 else ''))
    return save(g, text.replace(old, new))


def t_write(a):
    script = str(a['script']).replace('\r\n', '\n').strip() + '\n'
    if 'on game.onstart' not in script.lower():
        raise Refused('Not saved: a game needs "on Game.OnStart" ... "end Game.OnStart". Call game_guide.')
    name = a['name']
    if any(g['mine'] and plain(g['name']) == plain(name) for g in games()):
        return save(find(name, only_mine=True), script)
    title, key, folder = new_place(name)
    if bad_shapes(script):
        raise Refused('Not saved. ' + ' '.join(bad_shapes(script)) + ' ' + SHAPE_LINE)
    wrong = compiles(script)
    if wrong:
        raise Refused('Not saved, the script does not compile.\n' + wrong)
    os.makedirs(folder)
    file = 'Vibecode3D_Play_%s.livecodescript' % key
    write_text(os.path.join(folder, file), script)
    write_text(os.path.join(folder, 'game.txt'), game_txt(title, file))
    return 'Saved as "%s", it compiles.%s' % (title, not_drawn(script) or ' Call open_game to see it.')


def t_code(a):
    where = PORT + 1 if a.get('in_game') else PORT
    try:
        return Client(where).request('POST', '/run', a['code'])[1][:MOST] or '(done, nothing returned)'
    except NotRunning:
        raise Refused('No game is open. Call open_game first.' if a.get('in_game') else OFF % PORT)


S = {'type': 'string'}
NAME = {'name': dict(S, description='the game')}
LINE = {'from_line': {'type': 'integer', 'description': 'first line, default 1'}}
TOOLS = [
    ('status', t_status, 'Is Vibecode3D there, and which game is open.', schema()),
    ('list_games', t_list, 'The names of all games.', schema()),
    ('open_game', t_open, 'Open (start, play) a game on the screen. Says if it has errors.', schema(NAME, ['name'])),
    ('close_game', t_close, 'Close the open game.', schema()),
    ('game_errors', t_errors, 'The errors since the game was opened.', schema()),
    ('look_at_game', t_look, 'A picture of the open game. Only for models that can see.', schema()),
    ('read_game', t_read, "Read a game's script.", schema(dict(NAME, **LINE), ['name'])),
    ('copy_game', t_copy, "Copy a game under a new name, into the user's own games. Do this before you change a game "
     'that came with Vibecode3D.', schema(dict(NAME, new_name=dict(S, description='name of the copy')), ['name', 'new_name'])),
    ('change_game', t_change, "Change one of the user's own games: old_text is replaced by new_text.",
     schema(dict(NAME, old_text=dict(S, description='text from read_game, letter for letter, once in the script'),
                 new_text=S), ['name', 'old_text', 'new_text'])),
    ('game_guide', t_guide, 'How a game script is written (xTalk), with an example that runs. Always read it before write_game; other games are long, do not read them for this.', schema(LINE)),
    ('write_game', t_write, "Write a whole game script: a new game, or all of one of the user's own.",
     schema(dict(NAME, script=dict(S, description='the whole script')), ['name', 'script'])),
]
CODE = ('run_code', t_code, 'Run xTalk statements in the Library, or in the open game (in_game true).',
        schema({'code': S, 'in_game': {'type': 'boolean'}}, ['code']))


def windows_path(path):
    m = re.match(r'/mnt/([a-z])/(.*)', path)
    return ('%s:/%s' % (m.group(1).upper(), m.group(2)) if m else path).replace('/', '\\')


def setup_entry():
    """the entry for mcp.json, without the braces around it, as LM Studio asks for it"""
    args = ['-3', windows_path(os.path.abspath(__file__)), '--port', str(PORT)]
    return '"vibecode3d": ' + json.dumps({'command': 'py', 'args': args}, indent=2)


def main(argv=None):
    global PORT
    argv = sys.argv[1:] if argv is None else argv
    if any(x in ('-h', '--help') for x in argv):
        print(__doc__)
        return
    if '--port' in argv:
        PORT = int(argv[argv.index('--port') + 1])
    if '--setup' in argv:
        print(setup_entry())
        return
    if '--check' in argv:
        for name in ('status', 'list_games'):
            print(call_tool(TOOLS, name, {})[0][0]['text'])
        return
    errors_from_here()
    serve(TOOLS + ([CODE] if '--code' in argv else []), 'vibecode3d', INSTRUCTIONS)


if __name__ == '__main__':
    main()
