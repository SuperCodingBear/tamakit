#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Game builder (tamakit/game_builder.py): two games made from pieces and roles, on P1J from the game menu, in the
emulator: ROCKS (jump over rocks) is lost without pressing (2 hits end it early) and won pressing B often; APPLES
(catch apples, dodge birds) is won without pressing (every round scores); both build and pass the play checks."""
import json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler
from tamakit import emu, minigame as MG, game_builder as GB, validate, checks
from tamakit.emu import nib
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
res = []
def check(n, ok, why=''): res.append((n, bool(ok), why))
rock = ['........', '........', '...##...', '..####..', '.######.', '.######.', '########', '########']
apple = ['....#...', '...#....', '.######.', '########', '########', '########', '.######.', '..####..']
G = {'rocks': {'name': 'rocks', 'pieces': [{'rows': rock, 'role': 'jump'}], 'rounds': 6, 'win': 3, 'hits': 2, 'speed': 2},
     'apples': {'name': 'apples', 'pieces': [{'rows': apple, 'role': 'catch'}, {'rows': rock[::-1], 'role': 'dodge'}], 'rounds': 5, 'win': 4, 'hits': 3, 'speed': 2}}
for g in G.values(): check(f'{g["name"]}: the minigame checker finds nothing wrong', not MG.check(GB.program(g)), MG.check(GB.program(g)))
try: GB.program({'name': 'x', 'pieces': [{'rows': rock, 'role': 'fly'}]}); check('an unknown role is refused', False)
except GB.BuildError as e: check('an unknown role is refused in words', 'role is one of' in str(e))
p = json.load(open(os.path.join(REPO, 'projects/games_pack/P1J_jump_dice_quick_stop.json')))
p['modules'] = [m for m in p['modules'] if m['use'] not in ('minigame', 'game_menu')]
p['modules'] += [{'use': 'game_menu', 'params': {'games': ['MG_rocks', 'MG_apples'], 'names': ['ROCKS', 'APPLE']}}] + [{'use': 'minigame', 'params': {'program': GB.program(g)}} for g in G.values()]
c = Compiler(p, ROMS, os.path.join(REPO, 'projects/games_pack')).build(); f = os.path.join(OUT, 'builder.bin'); open(f, 'wb').write(c.rom_bytes())
e = [x['message'][:90] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
check('both games on P1J: build, validator and play checks (picked from the menu, played to the end)', not e, e)
end = c.labels['MGEnd']
def play(k, presses):
    pick = ['350:L', '351:L', '352:L', '353:M'] + [f'{354.5 + i * 0.9:.1f}:L' for i in range(k)] + ['357.5:M']
    r = emu.run(f, 440, pick + presses, pclog=end, pokes=['345:041=0'])
    t = [float(l.split('t=')[1].split()[0]) for l in r['pclog']]
    R = emu.run(f, 440, pick + presses, pokes=['345:041=0'])['ram']
    return t[0] if t else None, nib(R[int(t[0]) + 3], 0x41) if t else None, nib(R[int(t[0]) - 4], 0x80) if t else None, nib(R[int(t[0]) - 4], 0x81) if t else None
B = [f'{362 + 0.35 * i:.2f}:M' for i in range(200)]
t0, h0, s0, x0 = play(0, []); t1, h1, s1, x1 = play(0, B)
check(f'ROCKS without pressing: 2 hits end it, no reward (score {s0}, hits {x0}, happy {h0})', t0 and x0 == 2 and h0 == 0, (t0, s0, x0, h0))
check(f'ROCKS pressing B often: jumps clear rocks and win a happy heart (score {s1}, hits {x1}, happy {h1})', t1 and s1 >= 3 and h1 > h0, (t1, s1, x1, h1))
t2, h2, s2, x2 = play(1, [])
check(f'APPLES without pressing: every apple caught and bird dodged, won (score {s2}, happy {h2})', t2 and s2 == 5 and h2 > 0, (t2, s2, h2))
# a fixed order (dragged in the app): APPLES with birds in rounds 2 and 4 only; pressing B in those rounds is a hit
try: GB.program({'name': 'x', 'pieces': G['apples']['pieces'], 'rounds': 5, 'sequence': [0, 1]}); check('a sequence of the wrong length is refused', False)
except GB.BuildError as e: check('a sequence of the wrong length is refused in words', 'each of the 5 rounds' in str(e))
seqg = dict(G['apples'], name='seq', sequence=[0, 1, 0, 1, 0])
prog = GB.program(seqg)
check('a fixed order compiles and the checker finds nothing wrong', not MG.check(prog), MG.check(prog))
q = json.loads(json.dumps(p)); q['modules'] = [m for m in q['modules'] if m['use'] != 'minigame' and m['use'] != 'game_menu']
q['modules'] += [{'use': 'game_menu', 'params': {'games': ['MG_seq'], 'names': ['SEQ']}}, {'use': 'minigame', 'params': {'program': prog}}]
cq = Compiler(q, ROMS, os.path.join(REPO, 'projects/games_pack')).build(); fq = os.path.join(OUT, 'builder_seq.bin'); open(fq, 'wb').write(cq.rom_bytes())
R = emu.run(fq, 440, ['350:L', '351:L', '352:L', '353:M'])['ram']
kinds = [nib(R[t], 0x85) for t in range(356, 400)]; order = [k for i, k in enumerate(kinds) if i == 0 or k != kinds[i - 1]]
check(f'the rounds come in the dragged order (kinds seen {order[:6]})', order[:5] == [0, 1, 0, 1, 0], kinds)
for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} game builder checks pass'); sys.exit(0 if k == len(res) else 1)
