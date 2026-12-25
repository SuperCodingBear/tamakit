#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Game builder shapes (tamakit/game_builder.py), on P1J from the game menu, in the emulator:
DUO: two rocks in flight in each round ("together": 2); without pressing every rock hits (2 a round), and the two
are on the screen at once; pressing B often clears rocks and wins.
DROPS ("shape": "fall", catch): A and B move the player between the three lanes; staying put catches exactly the
drops that land in the middle lane; each drop is drawn at its lane and height exactly as designed.
HAIL ("shape": "fall", dodge, two in flight): staying put is hit by exactly the hail in the middle lane and scores the rest.
All build and pass the validator and play checks."""
import json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler
from tamakit import emu, minigame as MG, game_builder as GB, validate, checks
from tamakit.emu import nib
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
res = []
def check(n, ok, why=''): res.append((n, bool(ok), why))
rock = ['........', '........', '...##...', '..####..', '.######.', '.######.', '########', '########']
drop = ['...##...', '...##...', '..####..', '.######.', '.######.', '.######.', '..####..', '........']
G = {'duo': {'name': 'duo', 'pieces': [{'rows': rock, 'role': 'jump'}], 'together': 2, 'gap': 3, 'rounds': 4, 'win': 4, 'hits': 15, 'speed': 2},
     'drops': {'name': 'drops', 'shape': 'fall', 'pieces': [{'rows': drop, 'role': 'catch'}], 'rounds': 8, 'win': 3, 'hits': 15, 'speed': 8},
     'hail': {'name': 'hail', 'shape': 'fall', 'pieces': [{'rows': rock, 'role': 'dodge'}], 'together': 2, 'gap': 2, 'rounds': 5, 'win': 6, 'hits': 15, 'speed': 8}}
for g in G.values(): check(f'{g["name"]}: the minigame checker finds nothing wrong', not MG.check(GB.program(g)), MG.check(GB.program(g)))
for bad, word in (({'name': 'x', 'shape': 'fall', 'pieces': [{'rows': rock, 'role': 'jump'}]}, 'role is one of catch, dodge'),
                  ({'name': 'x', 'pieces': [{'rows': rock, 'role': 'jump'}], 'together': 3}, '"together": 1 or 2')):
    try: GB.program(bad); check(f'refused: {word}', False)
    except GB.BuildError as e: check(f'refused in words: {word}', word in str(e), str(e))

def build(names, tag):
    p = json.load(open(os.path.join(REPO, 'projects/games_pack/P1J_jump_dice_quick_stop.json')))
    p['modules'] = [m for m in p['modules'] if m['use'] not in ('minigame', 'game_menu')]
    p['modules'] += [{'use': 'game_menu', 'params': {'games': [f'MG_{n}' for n in names], 'names': [n.upper()[:5] for n in names]}}] + \
                    [{'use': 'minigame', 'params': {'program': GB.program(G[n])}} for n in names]
    c = Compiler(p, ROMS, os.path.join(REPO, 'projects/games_pack')).build(); f = os.path.join(OUT, f'shapes_{tag}.bin'); open(f, 'wb').write(c.rom_bytes())
    e = [x['message'][:90] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
    return f, c, e

PICK = ['350:L', '351:L', '352:L', '353:M']          # one game in the menu: it opens straight away
def run(f, c, presses, secs=470):
    r = emu.run(f, secs, PICK + presses, pclog=c.labels['MGEnd'], pokes=['345:041=0'])
    t = [float(l.split('t=')[1].split()[0]) for l in r['pclog']]
    R = emu.run(f, secs, PICK + presses, pokes=['345:041=0'], shotstep=8192)['ram']             # RAM, 4 a second
    F = emu.run(f, secs, PICK + presses, pokes=['345:041=0'], frames=True, shotstep=8192)['ram'] # the screens at the same moments
    return (t[0] if t else None), R, F

# DUO
f, c, e = build(['duo'], 'duo'); check('DUO builds; validator and play checks pass', not e, e)
t, R, _ = run(f, c, [])
# vars: score 80, hits 81, left 82, jump 83, p0 84, k0 85, p1 86, k1 87; the RAM rows come 4 a second (shotstep 8192)
both = [i for i, x in enumerate(R) if 1400 < i < (t or 0) * 4 and nib(x, 0x84) < 8 and nib(x, 0x86) < 8]
end = R[int(t * 4) - 8] if t else None
check(f'DUO without pressing: every rock hits, two a round (hits {nib(end, 0x81) if end else "?"} of 4 rounds), no points', t and nib(end, 0x81) == 8 and nib(end, 0x80) == 0, (t, end and [nib(end, a) for a in range(0x80, 0x88)]))
check(f'DUO: two rocks are on the way at the same time ({len(both)} samples with both places on the screen)', len(both) >= 4)
t1, R1, _ = run(f, c, [f'{356 + 0.35 * i:.2f}:M' for i in range(200)])
e1 = R1[int(t1 * 4) - 8] if t1 else None
check(f'DUO pressing B often: rocks jumped over (score {nib(e1, 0x80) if e1 else "?"})', t1 and nib(e1, 0x80) >= 4, (t1, e1 and [nib(e1, a) for a in range(0x80, 0x88)]))

# DROPS: vars score 80, hits 81, left 82, lane 83, ix 84, p0 85, k0 86, l0 87
f, c, e = build(['drops'], 'drops'); check('DROPS builds; validator and play checks pass', not e, e)
_, R, _ = run(f, c, ['358:L', '361:M', '362:M'], secs=380)
lanes = [nib(R[int(s * 4)], 0x83) for s in (357.5, 360, 364)]
check(f'DROPS: the player starts in the middle lane, A moves left, B twice moves right (lanes {lanes})', lanes == [1, 0, 2], lanes)
t, R, F = run(f, c, [])
rounds = {}
for x in R[1400:int((t or 0) * 4)]:
    if nib(x, 0x85) <= 2 and nib(x, 0x82): rounds[nib(x, 0x82)] = nib(x, 0x87)     # each round's lane, while its drop is on the screen
mid = sum(1 for v in rounds.values() if v == 1)
endr = R[int(t * 4) - 8] if t else None
check(f'DROPS staying in the middle: exactly the drops in the middle lane are caught ({mid} of {len(rounds)}; score {nib(endr, 0x80) if endr else "?"})', t and len(rounds) == 8 and nib(endr, 0x80) == mid, (t, rounds, endr and nib(endr, 0x80)))
# the screen: a drop at place 2 / 1 / 0 is drawn at rows 0 / 4 / 8, at its lane's column
ok_frames, seen = 0, set()
for i in range(1430, min(len(F), int((t or 0) * 4))):
    x = R[i]; p, l = nib(x, 0x85), nib(x, 0x87)
    if p > 2: continue
    rows = [F[i][y * 32:(y + 1) * 32] for y in range(16)]
    y0, x0 = (0, 4, 8)[2 - p], GB.LANES[l]
    got = [rows[y0 + yy][x0:x0 + 8] for yy in range(8)]
    if p > 0 and got == drop: ok_frames += 1; seen.add(2 - p)
check(f'DROPS on the screen: the drop drawn exactly as designed at its lane and height ({ok_frames} frames, heights {sorted(seen)})', ok_frames >= 6 and seen == {0, 1}, (ok_frames, seen))

# HAIL: two in flight; vars as DROPS plus p1 88, k1 89, l1 8A
f, c, e = build(['hail'], 'hail'); check('HAIL builds; validator and play checks pass', not e, e)
t, R, _ = run(f, c, [])
lanes = {}
for x in R[1400:int((t or 0) * 4)]:
    if nib(x, 0x82) == 0: continue
    if nib(x, 0x85) <= 2: lanes[(nib(x, 0x82), 0)] = nib(x, 0x87)
    if nib(x, 0x88) <= 2: lanes[(nib(x, 0x82), 1)] = nib(x, 0x8A)
mid = sum(1 for v in lanes.values() if v == 1); endh = R[int(t * 4) - 8] if t else None
check(f'HAIL staying in the middle: hit by exactly the hail in the middle lane ({mid}), the rest score ({len(lanes) - mid}); two a round',
      t and len(lanes) == 10 and nib(endh, 0x81) == mid and nib(endh, 0x80) == 10 - mid, (t, lanes, endh and [nib(endh, a) for a in (0x80, 0x81)]))
for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} game shape checks pass'); sys.exit(0 if k == len(res) else 1)
