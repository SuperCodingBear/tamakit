"""Room and plain-English problems, for the app (and anyone): before a build, how much room each part of the ROM
has left and who uses it; after a failed build, what went wrong in plain words and what to do about it.

report(project, roms, project_dir) runs a dry build (no emulator, about 0.1 s) and returns:
  ok, problem (explain() of the failure, or None), areas (free / used words per part of the ROM, per module),
  evolution (the table's room: rules used / room, moved or not, problems per branch), characters (per character:
  does anything lead to it, and any problem that names it).
explain(error, project) turns a build error into {title, what, todo: [{text, action?}], raw}; action is something
the app can do with one click: {"add": module} or {"target": "emulator16"}."""
import copy, re

from . import tables as T

AREA = {'bank0': 'Main code area (first 8 KB, "bank 0")', 'bank1': 'Second area (8-12 KB, "bank 1")', 'high': 'Emulator-only area (12-16 KB)'}

# what frees room, with roughly how much, and what it costs the player (nothing, for these)
ROOM_MAKERS = [
    ('no_lcd_test', 'bank0', 65, 'removes the hidden factory LCD test mode (players never see it)', ('real12', 'emulator16')),
    ('bank1_tables', 'bank0', 600, 'moves the game\'s data tables out of the main code area', ('emulator16',)),
    ('overlays_bank1', 'bank0', 77, 'moves the small-graphics animation table out of the main code area', ('emulator16',)),
]
BIG = {'cards_hilo': 'the CARDS / HI-LO game', 'cards_p2': 'the CARDS game', 'slots': 'the SLOTS game', 'minigame': 'the added minigames',
       'behind_pet': 'drawing small graphics behind the pet (about 50 main-area words; on 16 KB builds the rest goes in the second bank)', 'secrets': 'the secret characters',
       'rules': 'the rules (secret conditions)', 'game_menu': 'the game menu', 'roster': 'the new characters (12 through 15)'}


def _title(mid):
    from . import modules as M
    try: return M.get(mid).title
    except Exception: return mid


def _block_words(key):
    """a block's key ('module/Block') in words a player would use"""
    mid, _, blk = key.partition('/')
    m = re.fullmatch(r'Evo(\d+)', blk)
    if mid == 'tables' and m: return f'evolution branch {m.group(1)}'
    return f'{_title(mid)} ({blk})' if blk else _title(mid)


def explain(err, project=None):
    """a build error (exception or text) -> {title, what, todo, raw}"""
    raw = str(err); info = getattr(err, 'info', None) or {}
    mods = [e['use'] for e in (project or {}).get('modules', [])]
    target = (project or {}).get('target', 'real12')
    todo = []
    def makers(area):
        for mid, where, n, why, targets in ROOM_MAKERS:
            if where == area and mid not in mods and target in targets:
                todo.append(dict(text=f'Add "{_title(mid)}": {why}. Frees about {n} words.', action={'add': mid}))
        big = list(dict.fromkeys(m for m in mods if m in BIG))          # each thing once (several minigames are one line)
        if big: todo.append(dict(text='Or leave something out: ' + '; '.join(BIG[m] for m in big) + '.'))
        if target == 'real12':
            todo.append(dict(text='Or build the 16 KB size (emulators that go by file size may take it for a 16 KB model such as Angel): it has a whole extra area and can move '
                                  'the data tables out of the main code area.', action={'target': 'emulator16'}))
    if info.get('kind') == 'placement':
        area = 'bank0' if info['hi'] < 0x1000 else 'any'
        where = 'the main code area (bank 0)' if area == 'bank0' else ('the second area (bank 1)' if info['lo'] >= 0x1000 else 'the ROM')
        need, big = info['need'], info['largest']
        if 'total' in info:                    # the whole area is over: say by how much
            what = (f'{where[0].upper() + where[1:]} is full: what has to go there needs {info["total"]} words, and it has {info["free"]} free, '
                    f'{info["total"] - info["free"]} too many. Leave something out (a game, a scene, a screen in the game menu), or use fewer pictures.')
            if area == 'bank0': makers('bank0')
            return dict(title='Not enough room', what=what, todo=todo, raw=raw)
        what = (f'{_block_words(info["key"])} needs {need} words in one piece. {where[0].upper() + where[1:]} has {info["free"]} free words '
                f'left, in {info["runs"]} pieces; the biggest is {big} words.' + (f' It is {need - big} words short.' if need > big else
                ' The pieces are big enough one at a time, but not all together with everything else that has to go there.'))
        makers('bank0')
        return dict(title='Not enough room', what=what, todo=todo, raw=raw)
    m = re.match(r'(\w+): (.*)', raw, re.S)
    mid, msg = (m.group(1), m.group(2)) if m and m.group(1) in mods + ['tables'] else (None, raw)
    if 'is not what this module expects' in raw or 'already changed by' in raw or 'claims' in raw and 'owned by' in raw:
        return dict(title='Two parts of the project change the same place', what=msg + ' Usually one of them has to go, or they have to '
                    'be in a different order (the one that moves things first).', todo=[], raw=raw)
    if 'rules need' in raw and 'evolution' in raw:
        makers('bank0')
        return dict(title='The evolution table is too big for the room left', what=msg, todo=todo, raw=raw)
    if mid == 'tables' and msg.startswith('evolution'):
        return dict(title='The evolution table has a problem', what=msg.replace('evolution: ', '', 1), todo=[dict(text='Open Tables → Evolution: the rows marked ✗ say what to change.')], raw=raw)
    if re.search(r'needs (more than|\d+ words)|holds \d+|room for \d+|does not fit', raw):
        makers('bank0')
        return dict(title='A table is full', what=msg, todo=todo, raw=raw)
    return dict(title='The build stopped' + (f' in "{_title(mid)}"' if mid else ''), what=msg, todo=todo, raw=raw)


def _evolution_data(project, W):
    t = next((e for e in project.get('modules', []) if e['use'] == 'tables'), None)
    d = (t or {}).get('params', {}).get('evolution')
    return copy.deepcopy(d) if d else T.CODECS['evolution'].decode(W)


def report(project, roms, project_dir='.', check_static=False):
    from .compiler import Compiler, BuildError
    out = dict(ok=False, problem=None, areas=[], evolution=None, characters=[])
    try: c = Compiler(project, roms, project_dir)
    except BuildError as e: out['problem'] = explain(e, project); return out
    W = c.inputs['base']
    names = {i: f'character {i}' for i in range(16)}
    try:
        from .gui.server import names_for
        nm = names_for(c.base_info['id'], c.base_info['family']) or []
        names.update({i: n for i, n in enumerate(nm)})
    except Exception: pass
    ros = next((e.get('params', {}) for e in project.get('modules', []) if e['use'] == 'roster'), {})
    for k, v in (ros.get('characters') or {}).items(): names[int(k, 16)] = v.get('name') or f'new {k}'
    # evolution room (independent of the rest of the build)
    try:
        evo = _evolution_data(project, W); L = T.CODECS['evolution'].layout(evo, W, names)
        from .reachability import analyze
        modules = {m['use']: m.get('params') or {} for m in project['modules']}
        L['routes'] = analyze(evo, modules, T.CODECS['evolution'].decode(W))
        out['evolution'] = dict(L, rules=sum(len(b.get('entries', [])) for b in evo['branches']))
    except Exception as e: evo = None; out['evolution'] = dict(error=str(e))
    # characters: what leads to each, problems naming it
    sec = next((e.get('params', {}) for e in project.get('modules', []) if e['use'] == 'secrets'), {})
    lead = {0: ['the egg'], 1: ['hatching']}
    if evo:
        from .reachability import egg_starts, entries
        egg_letters = egg_starts(evo, modules).keys()
        for i, egg in enumerate(modules.get('eggs', {}).get('eggs', [])):
            if egg.get('baby', 1) != 1:
                lead.setdefault(egg['baby'], []).append(f'egg {chr(65+i)} hatchling')
        resolved = entries(evo)
        for b in evo['branches']:
            for k, e in enumerate(resolved[b['branch']]):
                rule = f'evolution branch {b["branch"]}, rule {k + 1}'
                blocked = {egg for issue in L['routes'] if issue['branch'] == b['branch']
                           and issue['rule'] in (None, k + 1) for egg in issue['eggs']}
                if blocked and blocked.issuperset(egg_letters):
                    continue
                ch = e['character']
                swaps = ros.get('per_egg') or {}
                if swaps:
                    for egg in egg_letters:
                        if egg in blocked: continue
                        dst = swaps.get(egg, {}).get(f'{ch:X}', f'{ch:X}')
                        try: target = int(dst, 16)
                        except (TypeError, ValueError): continue
                        lead.setdefault(target, []).append(f'egg {egg}, {rule}')
                else:
                    lead.setdefault(ch, []).append(rule)
    for s in sec.get('secrets', []) or []: lead.setdefault(s.get('character'), []).append(f'secret "{s.get("name", "")}"')
    present = list(range(12)) + sorted(int(k, 16) for k in (ros.get('characters') or {}))
    probs = (out['evolution'] or {}).get('problems', [])
    for ch in present:
        mine = [p for p in probs if names.get(ch, '') and names[ch] in p]
        if ch >= 12 and not lead.get(ch): mine.append('nothing leads to it yet: add a rule in Tables → Evolution, or make it a secret')
        out['characters'].append(dict(character=ch, name=names.get(ch), reached_by=lead.get(ch, []), problems=mine, ok=not mine))
    # character tiles: the redrawn characters' frames against the base, worked out on their own (sharing identical,
    # mirrored and linked halves), so the number is there even when something else stops the build
    sp = next((e.get('params', {}) for e in project.get('modules', []) if e['use'] == 'sprites'), None)
    if sp and sp.get('characters'):
        try:
            from . import sprites as SP
            new = {int(k, 16): v['frames'] for k, v in sp['characters'].items() if isinstance(v, dict) and v.get('frames')}
            if new: _, _, r = SP.plan(W, new); out['tiles'] = dict(used=r['used'], pool=r['pool'], left=r['left'])
        except Exception as e: out['tiles'] = dict(error=str(e))
    # the dry build
    try:
        c.build()
        if check_static:
            from . import validate
            from .compiler import ValidationError
            findings = validate.static(c)
            if validate.summary(findings)['error']:
                raise ValidationError(findings)
            out['roster_notes'] = [note for mid,note in c.notes if mid=='roster']
            out['packing'] = c.packing
        from . import sprites
        out['art'] = sprites.allocation(c)
        out['ok'] = True
    except BuildError as e:
        out['problem'] = explain(e, project)
    except Exception as e:
        out['problem'] = dict(title='The build stopped', what=f'{type(e).__name__}: {e}', todo=[], raw=str(e))
    for m, n in c.notes:                          # character tiles (sprites): slots used / left after sharing identical halves
        t = re.match(r'tile slots: (\d+) used of (\d+) available, (\d+) left', n)
        if m == 'sprites' and t and 'tiles' not in out: out['tiles'] = dict(used=int(t.group(1)), pool=int(t.group(2)), left=int(t.group(3)))
    led = c.ledger; size = c.size
    spans = [('bank0', 0, 0x0FFF), ('bank1', 0x1000, min(size, 0x1800) - 1)] + ([('high', 0x1800, size - 1)] if size > 0x1800 else [])
    for key, lo, hi in spans:
        free = sum(e - s + 1 for s, e in led.free_runs(lo, hi, False))
        pieces = list(led.free_runs(lo, hi, True))
        used = {}
        for a in range(lo, hi + 1):
            if led.state[a] == 'owned' and led.owner[a]: used[led.owner[a]] = used.get(led.owner[a], 0) + 1
        out['areas'].append(dict(area=key, title=AREA[key], free=free, size=hi - lo + 1, pieces=len(pieces),
                                 largest=max((e - s + 1 for s, e in pieces), default=0),
                                 used_by=[dict(module=m, title=_title(m), words=n) for m, n in sorted(used.items(), key=lambda x: -x[1])]))
    return out
