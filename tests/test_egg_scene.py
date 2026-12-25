#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""A scene in place of the egg, and an egg screen that changes when a secret becomes possible (modules/scenes.py
"backgrounds" with "egg" / "hint_for"), in the emulator on P1J: the egg screen (B from the clock) shows the sea scene
instead of the egg; after hatching the baby is drawn as usual; with a secret whose code is pressed on the egg, the
egg screen turns to the hint scene once the code is entered, and stays the sea without it."""
import json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler
from tamakit import emu, validate, checks
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
res = []
def check(n, ok, why=''): res.append((n, bool(ok), why))
waves = ['..##....' * 4, '##..##..' * 4] + ['.' * 32] * 12 + ['#.' * 16, '#' * 32]
gold = ['.' * 32] * 4 + ['.......' + '#' * 18 + '.......'] * 2 + ['.' * 32] * 10
def build(bgs, secrets=None, name='e'):
    p = json.load(open(os.path.join(REPO, 'projects/games_pack/P1J_jump_dice_quick_stop.json')))
    p['modules'] = [m for m in p['modules'] if m['use'] not in ('minigame', 'game_menu')]
    p['modules'] += [{'use': 'game_menu', 'params': {'games': ['MG_jump'], 'names': ['JUMP']}}, {'use': 'minigame', 'params': {'program': '../../games/pack/jump.json'}},
                     {'use': 'scenes', 'params': {'scenes': [{'name': 'sea', 'frames': 2, 'layers': [{'rows': waves, 'move': [2, 0], 'wrap': True}]}, {'name': 'gold', 'frames': 1, 'layers': [{'rows': gold}]}], 'backgrounds': bgs}}]
    if secrets: p['modules'].append({'use': 'secrets', 'params': secrets})
    p['modules'].append({'use': 'rules', 'params': {'vars': {}, 'rules': []}})
    c = Compiler(p, ROMS, os.path.join(REPO, 'projects/games_pack')).build(); f = os.path.join(OUT, f'egg_{name}.bin'); open(f, 'wb').write(c.rom_bytes())
    return f, [x['message'][:90] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
look = lambda F, t: 'gold' if F[t][:512][4 * 32:5 * 32] == gold[4] else ('sea' if F[t][:512][15 * 32:16 * 32] == '#' * 32 else 'other')
middle = lambda F, t: sum(ch == '#' for ch in F[t][:512][3 * 32:13 * 32])
f, e = build([{'scene': 'sea', 'egg': True}])
check('an egg scene: builds and passes the validator and play checks', not e, e)
F = emu.run(f, 360, ['20:M'], frames=True, shotstep=32768)['ram']
check('the egg screen shows the sea scene instead of the egg', look(F, 40) == 'sea' and middle(F, 40) == 0, (look(F, 40), middle(F, 40)))
check('after hatching the baby is drawn as usual (no egg background any more)', look(F, 345) == 'other' and middle(F, 345) > 10, (look(F, 345), middle(F, 345)))
F2 = emu.run(f, 360, [], frames=True, shotstep=32768)['ram']
check('the clock screen before it is unchanged (the scene is only on the egg screen)', look(F2, 40) == 'other')
sec = {'secrets': [{'name': 'gold', 'character': 11, 'from': [1], 'conditions': [{'type': 'button_code', 'code': 'ABCA', 'during': 'egg'}]}]}
f, e = build([{'scene': 'gold', 'egg': True, 'hint_for': 'gold'}, {'scene': 'sea', 'egg': True}], sec, 'h')
check('a hint scene for a secret: builds and passes the play checks', not e, e)
code = [f'{60 + 1.5 * i:.1f}:{k}' for i, k in enumerate('LMRL')] + ['70:M']
F0 = emu.run(f, 120, ['20:M'], frames=True, shotstep=32768)['ram']; F1 = emu.run(f, 120, ['20:M'] + code, frames=True, shotstep=32768)['ram']
check('without the code the egg screen stays the sea', (look(F0, 50), look(F0, 100)) == ('sea', 'sea'), (look(F0, 50), look(F0, 100)))
check('A B C A on the egg (the secret\'s code): the egg screen turns to the hint scene', (look(F1, 50), look(F1, 100)) == ('sea', 'gold'), (look(F1, 50), look(F1, 100)))
for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} egg scene checks pass'); sys.exit(0 if k == len(res) else 1)
