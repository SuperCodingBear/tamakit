#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Table edits verified in the emulator: each edit is built through the `tables` module (validated like any build)
and played next to the unchanged base; the change must show up, and only where expected."""
import copy, json, os, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler, _scan_roms
from tamakit import tables as T, validate as V, emu
from tamakit.emu import menu, nib
ROMS = os.path.join(REPO, 'roms'); W = _scan_roms(ROMS)['P1J'][0]
D = {k: c.decode(W) for k, c in T.CODECS.items()}
TMP = tempfile.mkdtemp()
def rom(edits):
    c = Compiler(dict(format='tamakit-project/1', target='real12', inputs={'base': 'P1J'}, modules=[{'use': 'tables', 'params': edits}] if edits else []), ROMS).build()
    F = [f for f in V.static(c) if f['severity'] != 'info']
    p = os.path.join(TMP, f'r{abs(hash(json.dumps(edits, sort_keys=True)))}.bin'); open(p, 'wb').write(c.rom_bytes())
    return p, F
def edited(name, fn):
    d = copy.deepcopy(D[name]); fn(d); return {name: d}
STOCK = rom({})[0]
def lit(f, rows=range(16)): return sum(1 for y in rows for x in range(32) if f[y * 32 + x] == '#')
def cols(f): return [x for x in range(32) if any(f[y * 32 + x] == '#' for y in range(16))]
cases = []
def case(name, edits, runner, check):
    cases.append((name, edits, runner, check))

# evolution: the baby (branch 0) becomes Tamatchi (3) instead of Marutchi (2)
def e_evo(d): d['branches'][0]['entries'][0]['character'] = 3
case('evolution: baby grows into Tamatchi', edited('evolution', e_evo),
     lambda r: emu.run(r, 380, pokes=['345:05C=5']), lambda s, e: (nib(s['ram'][-1], 0x5D), nib(e['ram'][-1], 0x5D), nib(s['ram'][-1], 0x5D) == 2 and nib(e['ram'][-1], 0x5D) == 3))
# settings: the baby stage lasts 1 minute, so it evolves by itself soon after hatching (on P1 the egg and the baby
# share one settings block: character 1 is "same_as" 0, so the shared block is edited)
def e_set(d):
    assert d['characters'][1].get('same_as') == 0
    d['characters'][0]['evolution_or_lifespan_min'] = 1
case('settings: 1-minute baby stage', edited('settings', e_set),
     lambda r: emu.run(r, 460), lambda s, e: (nib(s['ram'][-1], 0x5D), nib(e['ram'][-1], 0x5D), nib(s['ram'][-1], 0x5D) == 1 and nib(e['ram'][-1], 0x5D) == 2))
# poses: every baby pose blank -> the baby disappears (screen empty after hatching, before any menu)
def e_pose(d):
    for r in d['characters']:
        if r['character'] == 1: r['codes'] = ['7F'] * len(r['codes'])
case('poses: invisible baby', {**edited('poses_top', e_pose), **edited('poses_bottom', e_pose)},
     lambda r: emu.run(r, 345, frames=True), lambda s, e: (lit(s['ram'][340]), lit(e['ram'][340]), lit(s['ram'][340]) > 10 and lit(e['ram'][340]) == 0))
# movement: every step of every script sits at the same absolute x -> the baby stops walking left and right
def e_move(d):
    for st in d['steps']:
        if 'x' in st: st['x'] = '20'
case('movement: baby stays in one place', edited('movement', e_move),
     lambda r: emu.run(r, 345, frames=True), lambda s, e: (len({tuple(cols(f)) for f in s['ram'][325:345]}), len({tuple(cols(f)) for f in e['ram'][325:345]}),
                                                           len({tuple(cols(f)) for f in s['ram'][325:345]}) > 2 and len({tuple(cols(f)) for f in e['ram'][325:345]}) <= 2))
# texts: the MEAL / SNACK text (0x0BE8) blanked -> the food screen shows nothing but the arrow
def e_txt(d): d['strings']['0x0BE8'] = []
food = menu(345, 1)
case('texts: blank MEAL / SNACK', edited('texts', e_txt),
     lambda r: emu.run(r, 349, food, frames=True), lambda s, e: (lit(s['ram'][-1]), lit(e['ram'][-1]), lit(e['ram'][-1]) < lit(s['ram'][-1]) - 20))
# glyphs: the MEAL letters' glyphs (ids in that text) filled solid -> the food screen lights up
mealg = [g for g in D['texts']['strings']['0x0BE8'] if g != 'FF']
def e_gly(d):
    for g in mealg: d['glyphs'][g] = ['#' * 8] * 8
case('glyphs: MEAL letters filled', edited('glyphs', e_gly),
     lambda r: emu.run(r, 349, food, frames=True), lambda s, e: (lit(s['ram'][-1]), lit(e['ram'][-1]), lit(e['ram'][-1]) > lit(s['ram'][-1]) + 40))
# sounds: the key click (Beep, entry 0x00BB) gets another pitch
def e_snd(d):
    st = d['steps'][d['entries']['0x00BB']]; st['tone'] = f"{int(st['tone'], 16) & 0xF8 | (int(st['tone'], 16) + 3) & 7:02X}"
freqs = lambda r: sorted({int(v) for t, k, v in r['sound'] if k == 'F'})
case('sounds: key click at another pitch', edited('sounds', e_snd),
     lambda r: emu.run(r, 20, ['14:L', '15:L', '16:L'], sound=True), lambda s, e: (freqs(s), freqs(e), freqs(s) != freqs(e)))

# a shared record with values of its own is refused, not silently ignored
try:
    d = copy.deepcopy(D['settings']); d['characters'][1]['evolution_or_lifespan_min'] = 1; T.CODECS['settings'].encode(d, W)
    shared_ok, shared_msg = False, 'accepted'
except T.TableError as e: shared_ok, shared_msg = 'same_as' in str(e), str(e)[:90]

def go(c):
    name, edits, runner, check = c
    r, F = rom(edits)
    if F: return name, False, f'validator: {F[0]["message"]}'
    s, e = runner(STOCK), runner(r)
    a, b, ok = check(s, e)
    return name, ok, f'stock {a} -> edited {b}'
with ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as ex: res = list(ex.map(go, cases))
res.append(('shared record with its own values is refused', shared_ok, shared_msg))
# module art as project data: new menu names, slot symbols and card faces on the P1 all-in-one
def aio(params):
    f = os.path.join(REPO, 'projects', 'P1_AllInOne.json')        # on translation ROMs: the public kit uses the P1J games project
    p = json.load(open(f if os.path.exists(f) else os.path.join(REPO, 'projects', 'P1J_games.json'))); p.pop('placement', None)
    for e in p['modules']:
        if e['use'] in params: e['params'] = params[e['use']]
    c = Compiler(p, ROMS).build(); F = [f for f in V.static(c) if f['severity'] != 'info']
    path = os.path.join(TMP, f'aio{len(params)}.bin'); open(path, 'wb').write(c.rom_bytes()); return path, F
star = ['..##..', '..##..', '######', '.####.', '.####.', '##..##', '......', '......']
art = {'game_menu': {'names': ['LEFT', 'HI-LO', 'MATCH', '777']}, 'slots': {'symbols': [star] * 5},
       'cards_hilo': {'shapes': [['#.#.#.'] * 10] * 4}}
(a0, F0), (a1, F1) = aio({}), aio(art)
gm = menu(345, 3, ('M', 1))
s0, s1 = emu.run(a0, 352, gm, frames=True), emu.run(a1, 352, gm, frames=True)
res.append(('module art: names / symbols / cards as data', not F1 and s0['ram'][349] != s1['ram'][349],
            f'validator {len(F1)} findings; game menu screen {"changed" if s0["ram"][349] != s1["ram"][349] else "unchanged"}'))
try: aio({'game_menu': {'names': ['TOOLONG', 'B', 'C', 'D']}}); res.append(('a menu name over 5 letters is refused', False, 'accepted'))
except Exception as e: res.append(('a menu name over 5 letters is refused', 'longer than 5' in str(e), str(e)[:80]))
bad = 0
for n, ok, d in res:
    bad += not ok; print(f'{"PASS" if ok else "FAIL"}  {n:40s} {d}')
print(f'{len(res)} table edits, {bad} failed'); sys.exit(1 if bad else 0)
