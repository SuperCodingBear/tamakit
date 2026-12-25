#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Mod files (tamakit/mod.py): no ROM content in a .tkmod, poses as changed dots, opened back whole, refusals;
and the sprite placer reusing an already-placed picture (an edited pose of a character whose other poses keep a shared half)."""
import copy, json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit import isa, mod as MD, sprites as S
from tamakit.compiler import Compiler
ok = []; check = lambda n, c, d='': (ok.append(bool(c)), print(('PASS ' if c else 'FAIL ') + n, d))
W = isa.load(os.path.join(REPO, 'roms/P1J.orig.bin'))
ps = S.poses(W); fr = [S.frame(W, t, b) for t, b in ps[2]]; fr[0] = list(fr[0]); fr[0][0] = '#' * 16; fr[0][15] = '#' + '.' * 14 + '#'
p = json.load(open(os.path.join(REPO, 'projects/try_these/P1J_eggs_with_pictures.json')))
p['modules'].insert(0, {'use': 'sprites', 'params': {'characters': {'2': {'frames': fr}}}})
try: Compiler(copy.deepcopy(p), os.path.join(REPO, 'roms'), '/tmp').build(); b = True
except Exception as e: b = str(e)[:150]
check('an edited pose whose other poses keep a shared stock half builds (placer reuses the placed tile)', b is True, b)
m = MD.make(copy.deepcopy(p), W, 'Spotty', 'me', 'x', kit='test'); txt = json.dumps(m)
f2 = m['project']['modules'][0]['params']['characters']['2']['frames']
check('the mod keeps the edited pose as its changed dots and the rest as None', isinstance(f2[0], dict) and f2[0]['toggle'] and all(x is None for x in f2[1:]), str(f2[0])[:80])
check('the mod has no ROM picture or word run in it', not MD.art_hits(m['project'], W) and not MD.word_hits(txt, W))
q, pv = MD.open_mod(json.loads(txt), W)
check('opened again it is the same project, with a preview of the changed pose', q == p and len(pv) >= 1)
bad = copy.deepcopy(p); rows = bad['modules'][5]['params']['scenes'][0]['layers'][0]['rows']; c3 = S.frame(W, *ps[3][1])
for y in range(16): rows[y] = rows[y][:8] + c3[y] + rows[y][24:]       # a stock character pose pasted into an egg picture
try: MD.make(bad, W, 't', '', ''); r = 'made'
except MD.ModError as e: r = str(e)
check('an egg picture with a stock character pose pasted in is refused (pictures that are not stored as changes)', r != 'made', r[:100])
try: MD.open_mod({'format': 'something'}, W); r = 'opened'
except MD.ModError as e: r = str(e)
check('a file that is not a mod is refused', r != 'opened', r[:80])
print(f'{sum(ok)}/{len(ok)} mod checks pass'); sys.exit(0 if all(ok) else 1)
