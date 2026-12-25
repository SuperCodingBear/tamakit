#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Care meters of your own (modules/care_meters.py), in the emulator on P1J: a meter starts full at hatching, falls
while awake (every minute by 3 here), rises with a snack (+5, from a real snack), a secret reads it, and the
status screen from the game menu shows its name and value."""
import json, os, re, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler
from tamakit import emu, validate, checks
from tamakit.emu import nib, menu
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
res = []
def check(n, ok, why=''): res.append((n, bool(ok), why))
METER = {'use': 'care_meters', 'params': {'meters': [{'name': 'energy', 'start': 15, 'falls': {'every': 1, 'by': 3}, 'rises': {'snack': 5}}]}}
def build(extra, name):
    p = json.load(open(os.path.join(REPO, 'projects/games_pack/P1J_jump_dice_quick_stop.json')))
    p['modules'] = [m for m in p['modules'] if m['use'] not in ('minigame', 'game_menu')]
    p['modules'] += [{'use': 'game_menu', 'params': {'games': ['MG_meters', 'MG_jump'], 'names': ['METER', 'JUMP']}},
                     {'use': 'minigame', 'params': {'program': '../../games/pack/jump.json'}}, METER] + extra + [{'use': 'rules', 'params': {'vars': {}, 'rules': []}}]
    c = Compiler(p, ROMS, os.path.join(REPO, 'projects/games_pack')).build(); f = os.path.join(OUT, f'cm_{name}.bin'); open(f, 'wb').write(c.rom_bytes())
    e = [x['message'][:90] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
    a = int(re.search(r'energy 0x([0-9A-F]{3})', ' '.join(n for n in c.report()['notes'] if 'care_meters: energy' in n)).group(1), 16)
    return f, e, a
f, e, A = build([], 'a')
check('a meter with its status screen and JUMP: builds, passes the validator and play checks', not e, e)
R = emu.run(f, 520, [])['ram']
v = [nib(R[t], A) for t in range(300, 515)]
hatch = next(i for i, x in enumerate(v) if x == 15); steps = sorted({v[i] - v[i + 1] for i in range(hatch, len(v) - 1) if v[i] != v[i + 1]})
check(f'it is 15 when the egg hatches, then falls by 3 at each minute while awake ({v[hatch]} -> {v[-1]}, steps {steps})', v[hatch] == 15 and steps == [3] and v[-1] < 15, (v[hatch], steps, v[-1]))
SNACK = menu(470, 1, ('L', 1.5), ('M', 1), ('R', 3), ('R', 1))
R2 = emu.run(f, 500, SNACK)['ram']
before = nib(R2[469], A); after = max(nib(R2[t], A) for t in range(470, 485))
check(f'a real snack raises it by 5 ({before} -> {after})', after == min(15, before + 5), (before, after))
sec = {'use': 'secrets', 'params': {'secrets': [{'character': 11, 'from': [2], 'conditions': [{'type': 'meter', 'name': 'energy', 'op': '>=', 'value': 12}]}]}}
f2, e2, A2 = build([sec], 's')
EVO = lambda t: [f'{t}:210=0', f'{t}:211=0', f'{t}:212=0']
hi = nib(emu.run(f2, 470, [], pokes=EVO(350) + [f'440:{A2:03X}=F'] + EVO(441))['ram'][465], 0x5D)
lo = nib(emu.run(f2, 470, [], pokes=EVO(350) + [f'440:{A2:03X}=3'] + EVO(441))['ram'][465], 0x5D)
check('a secret on "energy >= 12": full energy -> the secret, low energy -> stock', hi == 11 and lo != 11 and not e2, (hi, lo, e2))
F = emu.run(f, 365, ['350:L', '351:L', '352:L', '353:M', '357.5:M'], frames=True, shotstep=32768)['ram']
scr = F[362][:512]
check('the status screen from the game menu shows the name (top) and a value (bottom)', '#' in scr[:256] and '#' in scr[256:], scr[:64])
for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} care meter checks pass'); sys.exit(0 if k == len(res) else 1)
