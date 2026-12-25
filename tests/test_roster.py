#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Roster (characters 12 and 13): checks in the emulator, on P1 and P2, with and without the full game menu.
  - refusals in plain words (12 KB, no bank1_tables, two eggs, a character other than C / D, evolution into a
    character that is not defined, more new tiles than there is room for);
  - the full game set plus C and D builds on every base; validator and play checks pass;
  - the pet grows into C or D (evolution table), and every screen then shows the new art, never the art it was copied from;
  - settings: two builds that differ only in C's settings differ in RAM first exactly where the settings load
    (weight and the hunger / happy timers), with the values given;
  - the stock characters still draw as before (each second shows a pose of the current character, as often as without);
  - a new character's frames can come from an image laid out like `sprites export`;
  - the app: a new character added, named, drawn, set up and reached through the evolution editor, built with the checks.
usage: python3 tests/test_roster.py [--quick]   (--quick: P1J and P2J only, no app)"""
import copy, json, os, shutil, subprocess, sys, tempfile, threading, urllib.request
from concurrent.futures import ProcessPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
from tamakit.compiler import Compiler, _scan_roms
from tamakit import emu, sprites as S, tables as T, validate, checks, isa
from tamakit.checks import PLAY

QUICK = '--quick' in sys.argv
ROMS = os.path.join(REPO, 'roms'); TMP = tempfile.mkdtemp(prefix='tkroster_')
R0 = _scan_roms(ROMS)
res = []
def rec(name, ok, detail=''): res.append((name, bool(ok), detail)); print(('PASS' if ok else 'FAIL'), name, '' if ok else f'- {detail}', flush=True)

GAMES = {'P1': 'projects/P1J_games.json', 'P2': 'projects/p2games/P2_games_{}.json'}
def games_project(base, chars, grow=None):
    fam = R0[base][1]['family']
    if fam == 'P1': g = json.load(open(os.path.join(REPO, GAMES['P1']))); g['inputs'] = {'base': base}
    else:
        f = os.path.join(REPO, GAMES['P2'].format(base))
        g = json.load(open(f if os.path.exists(f) else os.path.join(REPO, GAMES['P2'].format('P2J')))); g['inputs'] = dict(g['inputs'], base=base)
    g['name'] = f'{base} games + roster'
    mods = [m for m in g['modules']]
    if grow is not None:
        ev = T.CODECS['evolution'].decode(R0[base][0]); ev['branches'][0]['entries'][0]['character'] = grow
        mods.insert(0, {'use': 'tables', 'params': {'evolution': ev}})
    g['modules'] = mods + [{'use': 'roster', 'params': {'characters': chars}}]
    return g

def flipped(W, c): return [S.frame(W, t, b)[::-1] for t, b in S.poses(W)[c]]
def two(W): return {'C': {'name': 'FLIP7', 'copy_of': 7, 'frames': flipped(W, 7)}, 'D': {'name': 'FLIP3', 'copy_of': 3, 'frames': flipped(W, 3)}}

def build(p, name):
    c = Compiler(p, ROMS, REPO).build(); path = os.path.join(TMP, name + '.bin'); open(path, 'wb').write(c.rom_bytes()); return c, path

def errors(c, path): return [x['message'][:150] for x in validate.static(c) + checks.run_all(c, path) if x['severity'] == 'error']

def trim(x):
    ys = [i for i, r in enumerate(x) if '#' in r]; return x[ys[0]:ys[-1] + 1] if ys else None
def shows(rows, f):
    tf = trim(f)
    return tf and len(''.join(tf).replace('.', '')) > 12 and any(all(rows[y0 + y][x0:x0 + 16] == tf[y] for y in range(len(tf))) for y0 in range(17 - len(tf)) for x0 in range(17))

def art_seen(path, new, old, secs=1300, pre=''):
    """seconds after growing up that show a new pose / the copied stock pose (where they differ)"""
    both = lambda fs: fs + [[r[::-1] for r in f] for f in fs]
    N, O = both(new), both(old); diff = [i for i in range(len(N)) if N[i] != O[i]]
    F = emu.run(path, secs, PLAY, pokes=['345:05C=5'], frames=True, prefix=pre)['ram']; n = o = 0
    for t in range(356, secs):
        rows = [F[t][y * 32:(y + 1) * 32] for y in range(16)]
        n += any(shows(rows, N[i]) for i in diff); o += any(shows(rows, O[i]) for i in diff)
    return n, o

def grows_into(path, pre=''):
    R = emu.run(path, 400, [], pokes=['345:05C=5'], prefix=pre)['ram']; return sorted({emu.nib(R[t], 0x5D) for t in range(356, 400)})

def stock_rate(path, W, pre=''):
    P = {c: [S.frame(W, t, b) for t, b in ps] for c, ps in S.poses(W).items()}
    P = {c: f + [[r[::-1] for r in x] for x in f] for c, f in P.items()}
    pk = ['345:05C=5', '1300:05C=5']
    F = emu.run(path, 2200, PLAY, pokes=pk, frames=True, prefix=pre)['ram']; R = emu.run(path, 2200, PLAY, pokes=pk, prefix=pre)['ram']
    hit = tot = 0
    for t in range(300, 2200):
        c = emu.nib(R[t], 0x5D)
        if c not in P: continue
        rows = [F[t][y * 32:(y + 1) * 32] for y in range(16)]; tot += 1; hit += any(shows(rows, x) for x in P[c])
    return hit / max(tot, 1)

# ---- refusals
W = R0['P1J'][0]
def refused(p, words):
    try: Compiler(p, ROMS, REPO).build(); return False, 'built'
    except Exception as e: return all(w in str(e) for w in words), str(e)[:160]
base_p = {'format': 'tamakit-project/1', 'name': 'r', 'target': 'emulator16', 'inputs': {'base': 'P1J'},
          'modules': [{'use': 'bank1_tables'}, {'use': 'roster', 'params': {'characters': {'C': {'copy_of': 7}}}}]}
p = copy.deepcopy(base_p); p['target'] = 'real12'; rec('refused: 12 KB (says it needs the 16 KB target)', *refused(p, ['16']))
p = copy.deepcopy(base_p); p['modules'] = p['modules'][1:]; rec('refused: without bank1_tables', *refused(p, ['bank1_tables']))
p = copy.deepcopy(base_p); p['modules'][1]['params']['characters'] = {'E': {'copy_of': 7}}; rec('refused: a character other than C / D', *refused(p, ['C and D']))
ev = T.CODECS['evolution'].decode(W); ev['branches'][0]['entries'][0]['character'] = 13
p = copy.deepcopy(base_p); p['modules'].insert(0, {'use': 'tables', 'params': {'evolution': ev}}); rec('refused: evolution into D when only C is defined', *refused(p, ['13', 'roster']))
p = {'format': 'tamakit-project/1', 'name': 'r', 'target': 'emulator16', 'inputs': {'base': 'P1J'}, 'modules': [{'use': 'tables', 'params': {'evolution': ev}}]}
rec('refused: evolution into 13 without the roster module', *refused(p, ['roster module']))
import random; rnd = random.Random(5)
noise = [[''.join(rnd.choice('#.') for _ in range(16)) for _ in range(16)] for _ in range(16)]
noise2 = [[''.join(rnd.choice('#.') for _ in range(16)) for _ in range(16)] for _ in range(16)]
p = games_project('P1J', {'C': {'copy_of': 7, 'frames': noise}, 'D': {'copy_of': 3, 'frames': noise2}})
rec('refused: more new tiles than there is room for (all games + 64 noise tiles), with the counts', *refused(p, ['new tiles', 'room for', 'words are free']))
p = copy.deepcopy(base_p); p['modules'][1]['params']['characters'] = {'C': {'copy_of': 7, 'frames': [['#' * 16] * 15]}}
rec('refused: a frame that is not 16 x 16', *refused(p, ['16 rows of 16']))

# ---- per base: the games + C + D
def base_checks(base):
    out = []; Wb = R0[base][0]
    c, path = build(games_project(base, two(Wb)), f'{base}_games_CD')
    note = next((n[1] for n in c.notes if n[0] == 'roster'), '')
    free2 = sum(1 for a in range(0x1800, c.size) if c.ledger.state[a] == 'free')
    e = errors(c, path); out.append((f'{base}: all games + C + D build; validator and play checks pass ({free2} words left in the second half)', not e, '; '.join(e)))
    if base in ('P1J', 'P2J') or not QUICK and base in (H.b('P1-EN'), 'P2-EN'):
        for ch, grow, src in (('C', 12, 7), ('D', 13, 3)):
            c2, p2 = build(games_project(base, two(Wb), grow=grow), f'{base}_grow_{ch}')
            g = grows_into(p2); n, o = art_seen(p2, two(Wb)[ch]['frames'], [S.frame(Wb, t, b) for t, b in S.poses(Wb)[src]])
            out.append((f'{base}: the pet grows into {ch} ({grow}); {n} screens show its new art, none the art it was copied from', g == [grow] and n > 300 and o == 0, f'characters {g}, new {n}, copied {o}'))
        p = games_project(base, two(Wb)); r_new = stock_rate(path, Wb)
        p['modules'] = [m for m in p['modules'] if m['use'] != 'roster']; r_old = stock_rate(build(p, f'{base}_noroster')[1], Wb)
        out.append((f'{base}: the stock characters still draw as before ({r_new:.0%} of seconds show a pose of the current character; {r_old:.0%} without the roster)', r_new >= r_old - 0.03, f'{r_new:.3f} vs {r_old:.3f}'))
    return out

bases = ['P1J', 'P2J'] + ([] if QUICK else H.bases('P1-EN', 'P1-JPtoEN', 'P2-EN', 'P2-A-JPtoEN', 'P2-B-JPtoEN'))
with ProcessPoolExecutor(2) as ex:      # processes: the legacy generators patch module globals while building
    for lst in ex.map(base_checks, bases):
        for r in lst: rec(*r)

# ---- settings take effect (P1J; the same code and layout in both builds)
s7 = T.CODECS['settings'].decode(W)['characters'][7]
pa = games_project('P1J', {'C': {'copy_of': 7, 'settings': dict(s7)}}, grow=12)
pb = games_project('P1J', {'C': {'copy_of': 7, 'settings': dict(s7, weight_min=55, hunger_interval_min=1, happy_interval_min=2)}}, grow=12)
A = emu.run(build(pa, 'setA')[1], 500, PLAY, pokes=['345:05C=5'])['ram']; B = emu.run(build(pb, 'setB')[1], 500, PLAY, pokes=['345:05C=5'])['ram']
t = next((t for t in range(500) if A[t] != B[t]), None)
d = {i: (A[t][i], B[t][i]) for i in range(len(A[t])) if A[t][i] != B[t][i]} if t else {}
want = {0x46: '5', 0x47: '5', 0x234: '1', 0x235: '0', 0x236: '2', 0x237: '0'}
rec('settings: the first RAM difference is where C\'s settings load: weight 55, hunger timer 1, happy timer 2 (after it grows up)',
    t and t > 345 and all(d.get(a, (None, None))[1] == v for a, v in want.items()), f'second {t}: {d}')

# ---- the demo projects (projects/roster): STAR on the secret's branch, PUFF as an alternate adult, the stock secret kept
DEMO = [('STAR (1 discipline mistake on the secret\'s branch)', ['344:05D=7', '344:050=6', '344:051=1', '344:042=0', '345:05C=5'], 12, 'C'),
        ('the stock secret (no discipline mistakes)', ['344:05D=7', '344:050=6', '344:051=0', '344:042=0', '345:05C=5'], 11, None),
        ('PUFF (branch 5, 6 discipline mistakes)', ['344:05D=4', '344:050=5', '344:051=6', '344:042=3', '345:05C=5'], 13, 'D')]
for b in ('P1J', 'P2J'):
    p = json.load(open(os.path.join(REPO, 'projects', 'roster', f'{b}_roster_demo.json')))
    c, path = build(p, f'{b}_demo'); e = errors(c, path)
    rec(f'demo {b}: builds; validator and play checks pass', not e, '; '.join(e))
    spec = next(m for m in p['modules'] if m['use'] == 'roster')['params']['characters']
    for name, pk, want, k in DEMO:
        R = emu.run(path, 420, [], pokes=pk)['ram']; got = sorted({emu.nib(R[t], 0x5D) for t in range(360, 420)})
        seen = 0
        if k:
            F = emu.run(path, 420, [], pokes=pk, frames=True)['ram']; fr = spec[k]['frames']; fr = fr + [[r[::-1] for r in f] for f in fr]
            seen = sum(any(shows([F[t][y * 32:(y + 1) * 32] for y in range(16)], f) for f in fr) for t in range(360, 420))
        rec(f'demo {b}: grows into {name}' + (f'; {seen} of 60 s show its art' if k else ''), got == [want] and (not k or seen > 40), f'characters {got}, art seconds {seen}')

for f in [x for x in ('P1_two_eggs_STAR', 'P2_two_eggs_STAR') if os.path.exists(os.path.join(REPO, 'projects', 'roster', x + '.json'))]:   # two translation ROMs each
    p = json.load(open(os.path.join(REPO, 'projects', 'roster', f + '.json')))
    c, path = build(p, f); e = errors(c, path)
    rec(f'demo {f}: builds; validator and play checks (both eggs) pass', not e, '; '.join(e))
    fr = next(m for m in p['modules'] if m['use'] == 'roster')['params']['characters']['C']['frames']; fr = fr + [[r[::-1] for r in x] for x in fr]
    for name, pk, want, k in DEMO[:2]:
        for pre, egg in (('', 'egg A'), (emu.EGG_B, 'egg B')):
            R = emu.run(path, 420, [], pokes=pk, prefix=pre)['ram']; got = sorted({emu.nib(R[t], 0x5D) for t in range(360, 420)})
            seen = 0
            if k:
                F = emu.run(path, 420, [], pokes=pk, frames=True, prefix=pre)['ram']
                seen = sum(any(shows([F[t][y * 32:(y + 1) * 32] for y in range(16)], x) for x in fr) for t in range(360, 420))
            rec(f'demo {f}, {egg}: grows into {name}' + (f'; {seen} of 60 s show its art' if k else ''), got == [want] and (not k or seen > 40), f'characters {got}, art seconds {seen}')

# the per-egg demo: two eggs, one game (SLOTS), STAR in egg A, NOVA in egg B
if os.path.exists(os.path.join(REPO, 'projects', 'roster', 'P1_two_eggs_SLOTS_STAR_NOVA.json')):   # two translation ROMs
    p = json.load(open(os.path.join(REPO, 'projects', 'roster', 'P1_two_eggs_SLOTS_STAR_NOVA.json')))
    c, path = build(p, 'per_egg_demo'); e = errors(c, path)
    rec('demo P1_two_eggs_SLOTS_STAR_NOVA: builds; validator and play checks (both eggs, SLOTS from the game icon) pass', not e, '; '.join(e))
    spec = next(m for m in p['modules'] if m['use'] == 'roster')['params']['characters']
    for pre, egg, want, k in (('', 'egg A', 12, 'C'), (emu.EGG_B, 'egg B', 13, 'D')):
        pk = DEMO[0][1]; R = emu.run(path, 420, [], pokes=pk, prefix=pre)['ram']; got = sorted({emu.nib(R[t], 0x5D) for t in range(360, 420)})
        F = emu.run(path, 420, [], pokes=pk, frames=True, prefix=pre)['ram']
        mine = spec[k]['frames']; other = spec['D' if k == 'C' else 'C']['frames']
        fm = lambda fs: fs + [[r[::-1] for r in x] for x in fs]
        diff = [i for i in range(len(mine)) if mine[i] != other[i]]
        n = sum(any(shows([F[t][y * 32:(y + 1) * 32] for y in range(16)], x) for x in fm([mine[i] for i in diff])) for t in range(360, 420))
        o = sum(any(shows([F[t][y * 32:(y + 1) * 32] for y in range(16)], x) for x in fm([other[i] for i in diff])) for t in range(360, 420))
        rec(f'demo per egg, {egg}: the secret\'s branch gives {spec[k]["name"]} ({want:X}); {n} of 60 s show its art, none the other egg\'s', got == [want] and n > 30 and o == 0, f'chars {got} own {n} other {o}')

# ---- fewer games: the game menu holds the games whose modules are in the project (or a list of 1-4); one game = no menu
for base, mods, games_, want in (('P1J', ['slots'], None, ['GUESS', 'SLOTS']), ('P1J', ['cards_hilo'], None, ['GUESS', 'HI-LO', 'CARDS']),
                                 ('P1J', ['slots'], ['SLOTS'], ['SLOTS']), ('P2J', ['slots'], None, ['HI-LO', 'SLOTS']),
                                 ('P2J', ['slots', 'cards_p2'], None, ['HI-LO', 'CARDS', 'SLOTS']), ('P2J', ['slots'], ['SLOTS'], ['SLOTS'])):
    p = {'format': 'tamakit-project/1', 'name': 'fewer games', 'target': 'emulator16', 'inputs': {'base': base},
         'modules': [{'use': 'overlay_repack'}, {'use': 'bank1_tables'}, {'use': 'helpers'}, {'use': 'game_menu', 'params': {'games': games_} if games_ else {}}] + [{'use': m} for m in mods]}
    c, path = build(p, f'fewer_{base}_{len(want)}'); e = errors(c, path); got = [n for n, t in c.shared.get('game_menu', [])]
    rec(f'game menu on {base} with {" + ".join(mods)}{" (list " + ",".join(games_) + ")" if games_ else ""}: {" / ".join(got) or "?"}; menu names, every game played to its end, SLOTS payouts', not e and got == want, f'{got} {e}')
p = {'format': 'tamakit-project/1', 'name': 'x', 'target': 'emulator16', 'inputs': {'base': 'P1J'}, 'modules': [{'use': 'overlay_repack'}, {'use': 'bank1_tables'}, {'use': 'helpers'}, {'use': 'game_menu', 'params': {'games': ['stock']}}]}
rec('refused: a game menu with only the base\'s own game (nothing to choose)', *refused(p, ['nothing to choose']))

# ---- after sprites (bank1_tables moves the edited pose lists; copy_of reads the art as edited)
up1 = [S.frame(W, t, b) for t, b in S.poses(W)[1]]; fl1 = [f[::-1] for f in up1]
ev = T.CODECS['evolution'].decode(W); ev['branches'][0]['entries'][0]['character'] = 12
p = {'format': 'tamakit-project/1', 'name': 'sprites + roster', 'target': 'emulator16', 'inputs': {'base': 'P1J'},
     'modules': [{'use': 'sprites', 'params': {'characters': {'1': {'frames': fl1}}}}, {'use': 'tables', 'params': {'evolution': ev}},
                 {'use': 'bank1_tables'}, {'use': 'roster', 'params': {'characters': {'C': {'copy_of': 1}}}}]}
try:
    c, path = build(p, 'sprites_roster'); e = errors(c, path); g = grows_into(path); n, o = art_seen(path, fl1, up1, 900)
    rec(f'with sprites before it: builds and passes; C copies the baby as edited (upside down): {n} screens, none of the stock baby', not e and g == [12] and n > 200 and o == 0, f'{e} chars {g} new {n} stock {o}')
except Exception as ex: rec('with sprites before it', False, str(ex)[:200])

# ---- two eggs: the P1 all-in-one (two eggs, all games) and P2 two eggs (P2-A + P2-B, no games: with them a P2 two-egg
# ROM has 17 words left), each with character C (character 7 upside down: new tiles); both eggs checked
def two_egg_project(kind, grow, chars):
    if kind == 'P1':
        p = json.load(open(os.path.join(REPO, 'projects', 'P1_AllInOne.json'))); p.pop('placement', None)
    else:
        p = {'format': 'tamakit-project/1', 'name': 'P2 two eggs', 'target': 'emulator16', 'inputs': {'base': 'P2-A-JPtoEN', 'egg_b': 'P2-B-JPtoEN'},
             'modules': [{'use': 'overlay_repack'}, {'use': 'p2_two_eggs'}, {'use': 'sleepz_fix'}, {'use': 'helpers'}]}
    Wb = R0[p['inputs']['base']][0]
    if grow is not None:
        ev = T.CODECS['evolution'].decode(Wb); ev['branches'][0]['entries'][0]['character'] = grow
        p['modules'].insert(0, {'use': 'tables', 'params': {'evolution': ev}})
    if chars: p['modules'].append({'use': 'roster', 'params': {'characters': chars}})
    return p, Wb
EGGS = (('', 'egg A'), (emu.EGG_B, 'egg B'))
TWO_EGGS = ('P1', 'P2') if not H.PUBLIC else ()     # the two-edition models need two translation ROMs
for kind in TWO_EGGS:
    _, Wb = two_egg_project(kind, None, None); WB = R0[_['inputs']['egg_b']][0]
    s7 = T.CODECS['settings'].decode(Wb)['characters'][7]
    C = {'C': {'name': 'FLIP7', 'copy_of': 7, 'frames': flipped(Wb, 7), 'settings': dict(s7, weight_min=55)}}
    c, path = build(two_egg_project(kind, 12, C)[0], f'{kind}_eggs_grow'); e = errors(c, path)
    rec(f'two eggs {kind}: builds with C; validator and play checks (both eggs) pass', not e, '; '.join(e))
    for pre, egg in EGGS:
        g = grows_into(path, pre); n, o = art_seen(path, flipped(Wb, 7), [S.frame(Wb, t, b) for t, b in S.poses(Wb)[7]], 1000, pre)
        R = emu.run(path, 400, [], pokes=['345:05C=5'], prefix=pre)['ram']; wt = R[399][0x46:0x48]
        rec(f'two eggs {kind}, {egg}: grows into C with its new art ({n} s, none copied) and its settings (weight 55)', g == [12] and n > 200 and o == 0 and wt == '55', f'chars {g} new {n} copied {o} weight {wt}')
    pS, _ = two_egg_project(kind, None, C); pN, _ = two_egg_project(kind, None, None)
    fS = build(pS, f'{kind}_eggs_roster')[1]; fN = build(pN, f'{kind}_eggs_none')[1]
    for pre, egg in EGGS:
        W_ = Wb if not pre else WB; a_, b_ = stock_rate(fS, W_, pre), stock_rate(fN, W_, pre)
        rec(f'two eggs {kind}, {egg}: stock characters draw as before ({a_:.0%} vs {b_:.0%} without the roster)', a_ >= b_ - 0.03, f'{a_} vs {b_}')
    if kind == 'P2':          # egg B keeps its own settings (P2-B differs): character 10 loads the same with and without the roster
        pk = ['344:05D=3', '344:050=2', '344:042=3', '344:051=4', '345:05C=5']
        a_ = emu.run(fS, 420, [], pokes=pk, prefix=emu.EGG_B)['ram'][400]; b_ = emu.run(fN, 420, [], pokes=pk, prefix=emu.EGG_B)['ram'][400]
        rec('two eggs P2, egg B: its own settings for character 10 are untouched', emu.nib(a_, 0x5D) == 10 and a_[0x40:0x50] + a_[0x230:0x240] == b_[0x40:0x50] + b_[0x230:0x240], f'{a_[0x40:0x50]} {a_[0x230:0x240]} vs {b_[0x40:0x50]} {b_[0x230:0x240]}')
# one secret per egg: the evolution table names C; egg B gets D instead (per_egg). P1 two eggs without the games, P2 two eggs
for kind in TWO_EGGS:
    p, Wb = two_egg_project(kind, 12, None)
    if kind == 'P1': p['modules'] = [m for m in p['modules'] if m['use'] not in ('game_menu', 'cards_hilo', 'slots')]
    s11 = T.CODECS['settings'].decode(Wb)['characters']; s11 = s11[s11[11].get('same_as', 11)]
    s11 = {k: v for k, v in s11.items() if k not in ('character', 'same_as')}
    sys.path.insert(0, os.path.join(REPO, 'tools')); import make_roster_demo as MD
    star = MD.frames(Wb, 11, MD.STAR, MD.FACES['star'])         # 10 new tiles; D is its mirror image (no more tiles)
    p['modules'].append({'use': 'roster', 'params': {'characters': {'C': {'copy_of': 11, 'frames': star, 'settings': dict(s11, weight_min=55)},
                         'D': {'copy_of': 11, 'frames': [[r[::-1] for r in f] for f in star], 'settings': dict(s11, weight_min=44)}}, 'per_egg': {'B': {'C': 'D'}}}})
    c, path = build(p, f'{kind}_per_egg'); e = errors(c, path)
    rec(f'one secret per egg, {kind}: builds; validator and play checks (both eggs) pass', not e, '; '.join(e))
    for pre, egg, want, wt in (('', 'egg A', 12, '55'), (emu.EGG_B, 'egg B', 13, '44')):
        R = emu.run(path, 420, [], pokes=['345:05C=5'], prefix=pre)['ram']; g = sorted({emu.nib(R[t], 0x5D) for t in range(360, 420)})
        rec(f'one secret per egg, {kind}, {egg}: the same evolution entry gives character {want:X} with its own settings', g == [want] and R[400][0x46:0x48] == wt, f'chars {g} weight {R[400][0x46:0x48]}')
p = copy.deepcopy(base_p); p['modules'][1]['params']['per_egg'] = {'B': {'C': 'D'}}
rec('refused: per_egg without two eggs', *refused(p, ['per_egg', 'two-egg']))
if TWO_EGGS:
    p = json.load(open(os.path.join(REPO, 'projects', 'P2_AllInOne.json'))); p.pop('placement', None)
    p['modules'].append({'use': 'roster', 'params': {'characters': {'C': {'copy_of': 7, 'frames': flipped(R0['P2-A-JPtoEN'][0], 7)}}}})
    rec('two eggs P2 with all games (17 words left): a new character is refused, with what is missing', *refused(p, ['roster', 'free']))

# ---- frames from an image
sheet = os.path.join(TMP, 'c7.png'); S.export_png(W, [7], sheet)
try:
    p = copy.deepcopy(base_p); p['modules'][1]['params']['characters'] = {'C': {'copy_of': 7, 'image': sheet}}
    c, path = build(p, 'image')
    rec('frames from an image laid out like `sprites export` (character 7\'s row): no new tiles needed (all shared)', '0 new tiles' in next(n[1] for n in c.notes if n[0] == 'roster'), next(n[1] for n in c.notes if n[0] == 'roster'))
except Exception as e: rec('frames from an image laid out like `sprites export`', False, str(e)[:200])

# ---- the app
if not QUICK:
    from http.server import ThreadingHTTPServer
    from tamakit.gui.server import App, handler
    ws = tempfile.mkdtemp(prefix='tkws_'); app = App(ws, ROMS)
    srv = ThreadingHTTPServer(('127.0.0.1', 0), handler(app)); threading.Thread(target=srv.serve_forever, daemon=True).start()
    URL = f'http://127.0.0.1:{srv.server_address[1]}/'
    node, chrome = shutil.which('node'), os.environ.get('CHROME') or shutil.which('google-chrome') or shutil.which('chromium')
    npath = next((d for d in (os.environ.get('NODE_PATH', ''), os.path.expanduser('~/uitest/node_modules'), '/home/claude/uitest/node_modules') if d and os.path.isdir(os.path.join(d, 'puppeteer-core'))), '')
    if node and chrome and npath:
        out = tempfile.mkdtemp(prefix='tkui_')
        r = subprocess.run([node, os.path.join(REPO, 'tests', 'ui', 'roster_flow.js'), URL, out], env=dict(os.environ, NODE_PATH=npath, CHROME=chrome), capture_output=True, text=True, timeout=1800)
        ui = json.load(open(os.path.join(out, 'roster.json'))) if os.path.exists(os.path.join(out, 'roster.json')) else {'steps': [{'name': 'the roster flow ran', 'ok': False, 'detail': r.stderr[-300:]}]}
        for s_ in ui['steps']: rec('page: ' + s_['name'], s_['ok'], s_['detail'])
        if ui.get('rom'):
            romp = os.path.join(out, 'built.bin'); open(romp, 'wb').write(urllib.request.urlopen(ui['rom']).read())
            same = Compiler(ui['project'], ROMS, REPO).build().rom_bytes() == open(romp, 'rb').read()
            R = emu.run(romp, 400, [], pokes=['345:05C=5'])['ram']
            g = sorted({emu.nib(R[t], 0x5D) for t in range(356, 400)}); hun = (R[399][0x234], R[399][0x235])
            rec('the app\'s ROM is the project built, and in the emulator the baby grows into STAR (12) with its hunger timer 3', same and g == [12] and hun == ('3', '0'), f'same {same}, characters {g}, timer {hun}')
        print('screenshots:', out)
    else: rec('page: headless Chrome with puppeteer-core available', False, 'install puppeteer-core in ~/uitest, and Chrome')
    srv.shutdown()

# the egg (user, 21 Dec: "garbled egg"): its top pose list starts at 0C, the same number as character 12's index; the
# new characters' pose tables must never be read while the pet is the egg (boot, waiting, hatching)
for pj in ('roster/P1J_roster_demo', 'roster/P2J_roster_demo', 'roster/P2_two_eggs_STAR', 'showcase/P1J_secret_code_games'):
    pp = os.path.join(REPO, 'projects', pj + '.json')
    if not os.path.exists(pp): continue
    c, path = build(json.load(open(pp)), 'egg_' + pj.replace('/', '_'))
    ws = [a for a in range(len(c.ledger.owner)) if c.ledger.owner[a] == 'roster' and 'pose lists (' in str(c.ledger.why[a])]
    r = emu.run(path, 345, [], pchist=True)
    n = sum(r['pc'].get(a, 0) for a in ws)
    rec(f'{pj}: the egg never reads the new characters\' pose tables (boot to hatching)', n == 0 and ws, f'{n} reads')
k = sum(1 for r in res if r[1]); print(f'{k}/{len(res)} roster checks pass')
sys.exit(0 if k == len(res) else 1)
