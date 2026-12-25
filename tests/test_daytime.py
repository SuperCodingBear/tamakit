#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Poses and moves by time of day (modules/daytime.py) in the emulator on P1J: a child's walk cells replaced from 13:00 to
17:00. At 10:00 the stock cells are read and it walks about; at 14:00 the set's poses are read (44) and its moves
(script 0) keep it standing in the middle. Builds and passes the validator and play checks."""
import json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO); os.chdir(REPO)
from tamakit.compiler import Compiler
from tamakit import emu, validate, checks, tables as T, bases
from tamakit.emu import nib, menu
W = bases.words(open('roms/P1J.orig.bin', 'rb').read())
stock_pose = T.CODECS['char_state'].decode(W)['grid']['2']['1']; stock_move = T.CODECS['behaviour'].decode(W)['grid']['2']['1']
res = []
p = json.load(open('projects/games_pack/P1J_jump_dice_quick_stop.json'))
p['modules'] = [m for m in p['modules'] if m['use'] not in ('minigame', 'game_menu')]
p['modules'] += [{'use': 'game_menu', 'params': {'games': ['MG_jump'], 'names': ['JUMP']}}, {'use': 'minigame', 'params': {'program': '../../games/pack/jump.json'}},
                 {'use': 'daytime', 'params': {'sets': [{'name': 'night', 'hours': [13, 17], 'poses': {'2': {'1': '44'}}, 'moves': {'2': {'1': '00'}}}]}},
                 {'use': 'rules', 'params': {'vars': {}, 'rules': []}}]
c = Compiler(p, 'roms', 'projects/games_pack').build(); f = os.path.join(REPO, 'build', 'tmp', 'daytime.bin'); open(f, 'wb').write(c.rom_bytes())
e = [x['message'][:90] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
res.append(('builds and passes the validator and play checks', not e, e))
EVO = ['350:210=0', '350:211=0', '350:212=0']
feed = menu(400, 1, ('M', 1.5), ('R', 3), ('R', 1))
cell = lambda R, t: (f'{nib(R[t], 0x6F):X}{nib(R[t], 0x6E):X}', f'{nib(R[t], 0x01):X}{nib(R[t], 0x00):X}')
def xs(F, t0, t1):         # leftmost dark column of the pet area (rows 8-15), each second
    out = []
    for t in range(t0, t1):
        s = F[t][:512]; cols = [x for x in range(32) if any(s[y * 32 + x] == '#' for y in range(8, 16))]; out.append(min(cols) if cols else None)
    return out
for label, pk in (('10:00', ['390:015=0', '390:014=A']), ('14:00', ['390:015=0', '390:014=E'])):
    R = emu.run(f, 460, feed, pokes=EVO + pk + ['389:040=0'])['ram']
    F = emu.run(f, 460, feed, pokes=EVO + pk + ['389:040=0'], frames=True, shotstep=32768)['ram']
    got = (nib(R[425], 0x5D), nib(R[425], 0x5E), cell(R, 425)[0], sorted(set(xs(F, 420, 455))))
    if label == '10:00': res.append((f'10:00: the stock walk cells (poses {stock_pose}) and it walks about', got[:3] == (2, 1, stock_pose) and len(got[3]) > 2, got))
    else: res.append(('14:00: the set\'s poses (44) are read and its moves keep it in one place', got[:3] == (2, 1, '44') and len(got[3]) == 1, got))
for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} time-of-day checks pass'); sys.exit(0 if k == len(res) else 1)
