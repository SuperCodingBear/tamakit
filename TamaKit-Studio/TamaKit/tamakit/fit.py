"""Make it fit: when a project does not build for want of room, try each way out for real and say which ones build.

Each option is the project with one change: a module that makes room added (no_lcd_test, bank1_tables,
overlays_bank1), the 16 KB size, or one thing left out (a game, the scenes, the secrets, a feature module). Every
option is built (no emulator run: the build's own placement says whether it fits), and its result carries the
words left free in each area, so the person can pick the option that costs the least.
"""
import copy, json
from .compiler import Compiler, BuildError
from . import room as RM

# the module order the app keeps (tamakit/gui/static/app.js ORDER): an added module goes in its place
ORDER = ['no_lcd_test', 'sprites', 'tables', 'sounds', 'overlay_repack', 'bank1_tables', 'two_eggs', 'p2_two_eggs', 'eggs', 'overlays_bank1', 'behind_pet', 'sleepz_fix',
         'helpers', 'game_menu', 'menus', 'cards_hilo', 'cards_p2', 'slots', 'guess_p1', 'minigame', 'fish_stack', 'care_meters', 'calendar', 'daytime', 'clock', 'scenes',
         'secret_path', 'secrets', 'rules', 'roster']
# what can be left out, in words; a game also leaves the game menu
LEAVE = {'cards_hilo': 'the CARDS / HI-LO games', 'cards_p2': 'the CARDS game', 'slots': 'the SLOTS game', 'guess_p1': 'the GUESS game',
         'behind_pet': 'drawing small graphics behind the pet', 'secrets': 'the secret characters', 'secret_path': 'the secret path',
         'roster': 'the new characters (12 through 15)', 'scenes': 'the scenes (backgrounds, egg pictures, the scene behind the clock)',
         'calendar': 'the calendar', 'care_meters': 'the care meters', 'daytime': 'the poses by time of day', 'eggs': 'the eggs to choose from',
         'menus': 'the custom menus', 'clock': 'the clock changes', 'sleepz_fix': 'the sleep Z fix', 'sounds': 'the changed sounds'}
GAME_OF = {'cards_hilo': ('HI-LO', 'CARDS'), 'cards_p2': ('CARDS',), 'slots': ('SLOTS',), 'guess_p1': ('GUESS',)}
AREAS = {'bank0': 'main code area', 'bank1': 'second area', 'high': '16 KB area'}


def _insert(p, mid, params=None):
    mods = p['modules']; k = ORDER.index(mid) if mid in ORDER else len(ORDER)
    at = next((i for i, e in enumerate(mods) if e['use'] in ORDER and ORDER.index(e['use']) > k), len(mods))
    mods.insert(at, {'use': mid, 'params': params or {}})


def _drop_menu_entries(p, labels):
    """take game labels off the game menu; a menu left with one entry or none is taken out (it would refuse to build)"""
    gm = next((e for e in p['modules'] if e['use'] == 'game_menu'), None)
    if not gm or not (gm.get('params') or {}).get('games'): return
    games, names = gm['params']['games'], gm['params'].get('names')
    keep = [i for i, g in enumerate(games) if g not in labels]
    gm['params']['games'] = [games[i] for i in keep]
    if names: gm['params']['names'] = [names[i] for i in keep if i < len(names)]
    if len(keep) == 0 or keep and all(games[i] == 'stock' for i in keep):
        p['modules'] = [e for e in p['modules'] if e is not gm]


def candidates(project):
    """-> [(label, kind, project)]: every one-change way out"""
    out, mods = [], [e['use'] for e in project['modules']]
    target = project.get('target', 'real12')
    for mid, area, n, why, targets in RM.ROOM_MAKERS:
        if mid in mods or target not in targets: continue
        if mid == 'overlays_bank1' and 'bank1_tables' not in mods: continue      # it builds on bank1_tables: offered with it, below
        q = copy.deepcopy(project); _insert(q, mid)
        out.append((f'Add "{RM._title(mid)}": {why} (about {n} words)', 'add', q))
    snd = next((e for e in project['modules'] if e['use'] == 'sounds'), None)
    if target == 'emulator16' and (snd is None or (snd.get('params') or {}).get('page') != 'bank1'):
        q = copy.deepcopy(project); s_ = next((e for e in q['modules'] if e['use'] == 'sounds'), None)
        if s_: s_['params'] = dict(s_.get('params') or {}, page='bank1')
        else: _insert(q, 'sounds', {'page': 'bank1'})
        out.append(('Move the sound table to the second area (about 128 words)', 'add', q))
    if target == 'real12':
        q = copy.deepcopy(project); q['target'] = 'emulator16'
        if 'bank1_tables' not in mods and 'p2_two_eggs' not in mods: _insert(q, 'bank1_tables')
        out.append(('Build the 16 KB size (and move the data tables out of the main code area)', 'size', q))
    for i, e in enumerate(project['modules']):
        q = copy.deepcopy(project)
        if e['use'] == 'minigame':
            prog = e.get('params', {}).get('program')
            name = prog.get('name') if isinstance(prog, dict) else str(prog).rsplit('/', 1)[-1].replace('.json', '')
            title = (prog.get('title') if isinstance(prog, dict) else None) or name.upper()
            del q['modules'][i]; _drop_menu_entries(q, {f'MG_{name}'})
            out.append((f'Leave out the game {title}', 'leave', q))
        elif e['use'] == 'fish_stack':
            games = e.get('params',{}).get('games',['fish','stack'])
            for name in games:
                variant = copy.deepcopy(project)
                if len(games)==1:
                    del variant['modules'][i]
                else:
                    variant['modules'][i].setdefault('params',{})['games'] = [g for g in games if g!=name]
                _drop_menu_entries(variant, {'MG_'+name})
                out.append((f'Leave out the game {name.upper()}', 'leave', variant))
        elif e['use'] in LEAVE:
            del q['modules'][i]
            if e['use'] in GAME_OF: _drop_menu_entries(q, set(GAME_OF[e['use']]))
            if e['use'] == 'scenes': _drop_menu_entries(q, {f'MG_{s_["name"]}' for s_ in e.get('params', {}).get('scenes', [])})
            if e['use'] == 'calendar': _drop_menu_entries(q, {'MG_date'})
            if e['use'] == 'care_meters': _drop_menu_entries(q, {'MG_meters'})
            out.append((f'Leave out {LEAVE[e["use"]]}', 'leave', q))
    return out


def all_makers(project):
    """the project with every room-making module it can take (and the 16 KB size they need), or None if it has them all"""
    q = copy.deepcopy(project); changed = []
    if q.get('target', 'real12') == 'real12': q['target'] = 'emulator16'; changed.append('the 16 KB size')
    mods = [e['use'] for e in q['modules']]
    for mid, area, n, why, targets in RM.ROOM_MAKERS:
        if mid in mods or (mid == 'bank1_tables' and 'p2_two_eggs' in mods): continue
        _insert(q, mid); changed.append(f'"{RM._title(mid)}"'); mods.append(mid)
    s_ = next((e for e in q['modules'] if e['use'] == 'sounds'), None)
    if not s_ or (s_.get('params') or {}).get('page') != 'bank1':
        if s_: s_['params'] = dict(s_.get('params') or {}, page='bank1')
        else: _insert(q, 'sounds', {'page': 'bank1'})
        changed.append('the sound table in the second area')
    return (q, changed) if changed else (None, [])


def _free(c):
    led, size = c.ledger, c.size
    spans = [('bank0', 0, 0x0FFF), ('bank1', 0x1000, min(size, 0x1800) - 1)] + ([('high', 0x1800, size - 1)] if size > 0x1800 else [])
    return {k: sum(e - s + 1 for s, e in led.free_runs(lo, hi, False)) for k, lo, hi in spans}


def options(project, roms, project_dir='.', progress=None):
    """-> dict(fits_now, options=[{label, kind, fits, free, why, project}]): options that build come first (adding
    a room-maker, then the 16 KB size, then the cheapest thing to leave out, by the main code area left free)"""
    project = json.loads(json.dumps(project)); project.pop('placement', None)
    try: Compiler(project, roms, project_dir).build(); return dict(fits_now=True, options=[])
    except BuildError: pass
    out = []
    cands = candidates(project)
    for k, (label, kind, q) in enumerate(cands):
        if progress: progress(k, len(cands), label)
        try:
            c = Compiler(q, roms, project_dir); c.build()
            out.append(dict(label=label, kind=kind, fits=True, free=_free(c), project=q))
        except BuildError as e:
            ex = RM.explain(e, q)
            out.append(dict(label=label, kind=kind, fits=False, why=ex.get('what') or ex.get('title'), project=None))
        except Exception as e:
            out.append(dict(label=label, kind=kind, fits=False, why=f'{type(e).__name__}: {e}', project=None))
    def attempt(label, kind, q):
        try:
            c = Compiler(q, roms, project_dir); c.build()
            out.append(dict(label=label, kind=kind, fits=True, free=_free(c), project=q)); return True
        except BuildError as e:
            ex = RM.explain(e, q); out.append(dict(label=label, kind=kind, fits=False, why=ex.get('what') or ex.get('title'), project=None))
        except Exception as e:
            out.append(dict(label=label, kind=kind, fits=False, why=f'{type(e).__name__}: {e}', project=None))
        return False
    if not any(o['fits'] for o in out):           # no one change is enough: every room-maker at once, then that and one thing left out
        q, changed = all_makers(project)
        if q is not None:
            if progress: progress(len(cands), len(cands), 'all room-makers')
            if not attempt('Add all of: ' + ', '.join(changed), 'makers', q):
                for label, kind, r in candidates(q):
                    if kind == 'leave': attempt('Add all of: ' + ', '.join(changed) + '; and ' + label[0].lower() + label[1:], 'makers+leave', r)
    rank = {'add': 0, 'size': 1, 'makers': 2, 'leave': 3, 'makers+leave': 4}
    out.sort(key=lambda o: (not o['fits'], rank[o['kind']], -(o.get('free') or {}).get('bank0', 0)))
    return dict(fits_now=False, options=out)


def words(o):
    """an option's result in words"""
    if not o['fits']: return 'still does not fit'
    return 'fits; free after: ' + ', '.join(f'{n} words in the {AREAS[a]}' for a, n in o['free'].items())
