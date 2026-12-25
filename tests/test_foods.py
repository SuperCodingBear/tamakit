#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Foods of your own (menus \"foods\"): in a food list in the emulator on P1J, CAKE (a snack with +1 happy heart, +2 weight)
and SOUP (a meal with +2 hunger hearts) add their extras to the stock meal / snack; MEAL and SNACK stay stock."""
import json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO); os.chdir(REPO)
from tamakit.compiler import Compiler
from tamakit import emu
from tamakit.emu import nib, menu
p = json.load(open('projects/games_pack/P1J_jump_dice_quick_stop.json'))
p['modules'] = [m for m in p['modules'] if m['use'] not in ('minigame', 'game_menu')]
p['modules'] += [{'use': 'menus', 'params': {'icons': {'food': 'list:food'}, 'foods': {'cake': {'as': 'snack', 'happy': 1, 'weight': 2}, 'soup': {'as': 'meal', 'hunger': 2}},
                  'lists': {'food': {'entries': [{'text': 'MEAL', 'do': 'meal'}, {'text': 'SNACK', 'do': 'snack'}, {'text': 'CAKE', 'do': 'food:cake'}, {'text': 'SOUP', 'do': 'food:soup'}], 'asleep': 'back'}}}},
                 {'use': 'rules', 'params': {'vars': {}, 'rules': []}}]
c = Compiler(p, 'roms', 'projects/games_pack').build(); f = os.path.join(REPO, 'build', 'tmp', 'foods.bin'); open(f, 'wb').write(c.rom_bytes())
from tamakit import validate, checks
e = [x['message'][:90] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
res = [('a food list with MEAL, SNACK, CAKE, SOUP builds and passes the validator and play checks', not e, e)]
EVO = ['350:210=0', '350:211=0', '350:212=0']
base = EVO + ['380:040=0', '380:041=0', '380:046=0', '380:047=1']        # a child, empty hearts, weight 10
def feed(line):
    pr = menu(390, 1) + [f'{392 + i:.1f}:L' for i in range(line)] + [f'{392 + line + 0.5:.1f}:M', '402:R', '403:R']
    R = emu.run(f, 420, pr, pokes=base)['ram']
    return dict(hunger=nib(R[415], 0x40), happy=nib(R[415], 0x41), weight=nib(R[415], 0x47) * 10 + nib(R[415], 0x46))
want = {'MEAL': (4, 0, 11), 'SNACK': (0, 4, 12), 'CAKE': (0, 8, 14), 'SOUP': (12, 0, 11)}
base8 = list(base)
for line, nm in enumerate(want):
    g = feed(line); got = (g['hunger'], g['happy'], g['weight'])
    res.append((f'{nm}: hunger {want[nm][0]}, happy {want[nm][1]}, weight {want[nm][2]} (from empty hearts, weight 10)', got == want[nm], got))
# from 2 happy hearts (8), CAKE gives exactly 2 more: 15 (4 hearts), not more (the limit is checked before adding)
base[:] = EVO + ['380:040=0', '380:041=8', '380:046=0', '380:047=1']
g = feed(2); res.append(('CAKE from 2 happy hearts: 4 hearts (15), the extra heart counted once', g['happy'] == 15, g))
for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} food checks pass'); sys.exit(0 if k == len(res) else 1)
