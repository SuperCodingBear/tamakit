#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Each egg its own look (eggs module + scenes "backgrounds" with "egg": "A".."D"), in the emulator on P1J and P2J:
the egg screen draws the chosen egg's own picture (pixel for pixel as designed, with the arrows and number still
there) and changes with each A; after B the main screen shows the same egg's picture while it incubates; an egg with
no picture of its own falls back to the stock egg; after hatching the baby is drawn as usual."""
import os, sys
from concurrent.futures import ProcessPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
from tamakit.compiler import Compiler
from tamakit import emu, validate, checks
from tamakit import scenes as SC
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)

def egg(pattern):           # a 16 x 16 egg outline filled with a pattern, placed at columns 8-23 (where the stock egg sits)
    rows = []
    for y in range(16):
        w = [4, 6, 8, 10, 10, 12, 12, 12, 12, 12, 12, 10, 10, 8, 6, 0][y]
        row = ['.'] * 32
        for x in range(16 - w // 2, 16 + w // 2):
            edge = x in (16 - w // 2, 16 + w // 2 - 1) or y in (0, 14)
            row[x] = '#' if edge or pattern(x, y) else '.'
        rows.append(''.join(row))
    return rows
LOOKS = {'spots': egg(lambda x, y: (x + y) % 4 == 0 and 3 < y < 12),
         'stripes': egg(lambda x, y: y % 3 == 0),
         'plain': egg(lambda x, y: False)}
EGGS = [{'baby': 1, 'name': 'spots'}, {'baby': 1, 'name': 'stripes'}, {'baby': 2, 'name': 'stock'}]


def build(base):
    import json
    p = json.load(open(os.path.join(REPO, 'projects/games_pack/P1J_jump_dice_quick_stop.json')))
    p['inputs']['base'] = base
    p['modules'] = [m for m in p['modules'] if m['use'] not in ('minigame', 'game_menu', 'rules')]
    p['modules'] += [{'use': 'game_menu', 'params': {'games': ['MG_jump'], 'names': ['JUMP']}}, {'use': 'minigame', 'params': {'program': '../../games/pack/jump.json'}},
                     {'use': 'eggs', 'params': {'eggs': EGGS}},
                     {'use': 'scenes', 'params': {'scenes': [{'name': n, 'frames': 1, 'layers': [{'rows': r}]} for n, r in LOOKS.items() if n != 'plain'],
                                                  'backgrounds': [{'scene': 'spots', 'egg': 'A'}, {'scene': 'stripes', 'egg': 'B'}]}},
                     {'use': 'rules', 'params': {'vars': {}, 'rules': []}}]
    c = Compiler(p, ROMS, os.path.join(REPO, 'projects/games_pack')).build(); f = os.path.join(OUT, f'egglooks_{base}.bin'); open(f, 'wb').write(c.rom_bytes())
    return f, [x['message'][:90] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']


pre = lambda k: ''.join(f'{0.5 + 0.4 * i:.1f}:L,' for i in range(k))
egg_part = lambda scr: [scr[y * 32 + 9:y * 32 + 23] for y in range(16)]          # columns 9-22 (the eggs; the arrows reach column 8 and 23)


def runs(base):
    f, e = build(base)
    screens = []
    for k in range(3):        # the egg screen at 2.5 s with egg A / B / C chosen
        screens.append(emu.run(f, 3, prefix=pre(k), frames=True, shotstep=16384)['ram'][5])
    stock = emu.run(os.path.join(ROMS, {'P1J': 'P1J.orig.bin', 'P2J': 'P2J.orig.bin'}[base]), 62, ['20:M'], frames=True, shotstep=32768)['ram'][30:61]   # the stock egg wobbles: every frame of 30 s
    inc = []                  # after B: the main screen while it incubates (B from the clock screen at 20 s), then after hatching
    for k in range(3):
        F = emu.run(f, 360, ['20:M'], prefix=pre(k), frames=True, shotstep=32768)['ram']
        inc.append((F[40], F[345]))
    return e, screens, stock, inc


def bare():
    """eggs + scenes alone, no game menu (as the app's tree page sets it up): builds, passes the checks, the egg screen shows the picture"""
    p = {'format': 'tamakit-project/1', 'name': 'bare', 'target': 'emulator16', 'inputs': {'base': 'P1J'},
         'modules': [{'use': 'overlay_repack'}, {'use': 'bank1_tables'}, {'use': 'helpers'}, {'use': 'eggs', 'params': {'eggs': EGGS[:2]}},
                     {'use': 'scenes', 'params': {'scenes': [{'name': 'stripes', 'frames': 1, 'layers': [{'rows': LOOKS['stripes']}]}], 'backgrounds': [{'scene': 'stripes', 'egg': 'B'}]}},
                     {'use': 'rules', 'params': {'vars': {}, 'rules': []}}]}
    c = Compiler(p, ROMS, REPO).build(); f = os.path.join(OUT, 'egglooks_bare.bin'); open(f, 'wb').write(c.rom_bytes())
    e = [x['message'][:90] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
    return e, emu.run(f, 3, prefix=pre(1), frames=True, shotstep=16384)['ram'][5], emu.run(f, 3, prefix=pre(0), frames=True, shotstep=16384)['ram'][5]


def two_editions(fam):
    """the two-edition modules (two_eggs on P1-EN, p2_two_eggs on P2-A) with egg pictures "A" and "B": both on their own egg screen"""
    if fam == 'P1':
        inputs = {'base': 'P1-EN', 'egg_b': 'P1-JPtoEN'}; mods = [{'use': 'overlay_repack'}, {'use': 'bank1_tables'}, {'use': 'two_eggs'}, {'use': 'helpers'}]
    else:
        inputs = {'base': 'P2-A-JPtoEN', 'egg_b': 'P2-B-JPtoEN'}; mods = [{'use': 'overlay_repack'}, {'use': 'p2_two_eggs'}, {'use': 'helpers'}]
    mods += [{'use': 'scenes', 'params': {'scenes': [{'name': 'spots', 'frames': 1, 'layers': [{'rows': LOOKS['spots']}]}, {'name': 'stripes', 'frames': 1, 'layers': [{'rows': LOOKS['stripes']}]}],
                                          'backgrounds': [{'scene': 'spots', 'egg': 'A'}, {'scene': 'stripes', 'egg': 'B'}]}},
             {'use': 'rules', 'params': {'vars': {}, 'rules': []}}]
    p = {'format': 'tamakit-project/1', 'name': 'two', 'target': 'emulator16', 'inputs': inputs, 'modules': mods}
    try: c = Compiler(p, ROMS, REPO).build()
    except Exception as ex: return [str(ex)[:200]], None, None, None
    f = os.path.join(OUT, f'egglooks_two_{fam}.bin'); open(f, 'wb').write(c.rom_bytes())
    e = [x['message'][:90] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
    sa = emu.run(f, 3, prefix=pre(0), frames=True, shotstep=16384)['ram'][5]; sb = emu.run(f, 3, prefix=pre(1), frames=True, shotstep=16384)['ram'][5]
    F = emu.run(f, 60, ['20:M'], prefix=pre(1), frames=True, shotstep=32768)['ram'][40]
    return e, sa, sb, F


if __name__ == '__main__':
    res = []
    check = lambda n, ok, why='': res.append((n, bool(ok), why))
    with ProcessPoolExecutor(2) as ex: R = dict(zip(('P1J', 'P2J'), ex.map(runs, ('P1J', 'P2J'))))
    want = {n: egg_part(''.join(r)) for n, r in LOOKS.items()}
    for base, (e, screens, stock, inc) in R.items():
        check(f'{base}: three eggs, two with pictures of their own: builds, validator and play checks pass', not e, e)
        a, b_, c_ = (egg_part(s) for s in screens)
        check(f'{base} egg screen: egg A shows its own picture (spots) exactly as designed', a == want['spots'], a)
        check(f'{base} egg screen: A once: egg B shows its picture (stripes)', b_ == want['stripes'], b_)
        st = [egg_part(x) for x in stock]
        check(f'{base} egg screen: egg C has no picture of its own: the stock egg, as on the stock ROM\'s egg screen', c_ != a and c_ != b_ and any('#' in r for r in c_), c_)
        check(f'{base} egg screen: the arrows are still drawn beside the picture', all(any('#' in s[y * 32:y * 32 + 8] for y in range(16)) and any('#' in s[y * 32 + 24:y * 32 + 32] for y in range(8, 16)) for s in screens))
        for k, n in ((0, 'spots'), (1, 'stripes')):
            m = egg_part(inc[k][0])
            check(f'{base}: after picking egg {"AB"[k]}, the main screen shows its picture ({n}) while it incubates', m == want[n], m)
        m = egg_part(inc[2][0])
        check(f'{base}: egg C incubates as the stock egg (one of the stock ROM\'s egg frames)', m in st, m)
        h = [inc[k][1] for k in range(3)]
        check(f'{base}: after hatching the baby is drawn as usual: no egg picture any more', all(egg_part(x) not in (want['spots'], want['stripes']) and any('#' in r for r in egg_part(x)) for x in h))
    if not H.PUBLIC:                   # the two-edition models need two translation ROMs
      with ProcessPoolExecutor(2) as ex: TWO = dict(zip(('P1', 'P2'), ex.map(two_editions, ('P1', 'P2'))))
      e2, sa2, sb2, inc2 = TWO['P1']
      check('two_eggs (both English P1 releases) with egg pictures: builds, passes the checks; its own egg screen shows egg A\'s and egg B\'s pictures; egg B\'s while it incubates',
          not e2 and egg_part(sa2) == want['spots'] and egg_part(sb2) == want['stripes'] and egg_part(inc2) == want['stripes'], (e2, sa2 and egg_part(sa2)[4:8]))
      e3 = TWO['P2'][0]
      check('p2_two_eggs (P2-A and P2-B) with egg pictures: refused in words (the two P2 editions fill the second half)', e3 and 'fill the second half' in e3[0], e3)
    e, sb, sa = bare()
    check('no game menu (eggs + scenes alone, as the tree page sets it up): builds, passes the validator and play checks; egg B shows its picture, egg A the stock egg',
          not e and egg_part(sb) == want['stripes'] and egg_part(sa) != want['stripes'], (e, egg_part(sb)))
    for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
    k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} egg look checks pass'); sys.exit(0 if k == len(res) else 1)
