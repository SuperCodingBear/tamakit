#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Scenes (tamakit/scenes.py, modules/scenes.py): how layers merge (order, solid layers, wrapping, animation cells,
moves), the tile budget refusal, and a 4-frame ocean scene opened from the game menu on P1J, every frame on the
emulator screen exactly as merged, and a key leaves it."""
import json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler, BuildError
from tamakit import emu, scenes as SC
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
res = []
def check(n, ok, why=''): res.append((n, bool(ok), why))
dot = ['#']
L = lambda rows, **k: dict(rows=rows, **k)
f = SC.frame({'layers': [L(['#' * 32] * 16), L(['....', '....'], x=2, y=2, opaque=True)]}, 0)
check('a solid layer blanks what is under its light dots', f[2][2:6] == '....' and f[2][1] == '#' and f[4][2] == '#')
f = SC.frame({'layers': [L(['....'], x=2, y=2), L(['#'], x=3, y=2)]}, 0)
check('a see-through layer lets the ones below show (and a later layer is in front)', f[2][2:6] == '.#..')
f = SC.frame({'layers': [L(['##'], x=31, y=0, wrap=True)]}, 0)
check('a wrapping layer comes back at the other edge', f[0][31] == '#' and f[0][0] == '#')
f = SC.frame({'layers': [L(['##'], x=31, y=0)]}, 0)
check('without wrapping it is cut off', f[0][31] == '#' and f[0][0] == '.')
s = {'name': 'a', 'frames': 3, 'layers': [dict(frames=[['#.'], ['.#']], x=0, y=0, move=[2, 1])]}
fr = SC.frames(s)
check('animation cells cycle and the move adds up each frame', fr[0][0][:2] == '#.' and fr[1][1][2:4] == '.#' and fr[2][2][4:6] == '#.')
try: SC.check({'name': 'x', 'frames': 20, 'layers': [L(dot)]}); check('more than 16 frames is refused', False)
except SC.SceneError as e: check('more than 16 frames is refused', '1-16' in str(e))
fish = ['.#..##..', '##.####.', '.#..##..']
ocean = {'name': 'ocean', 'frames': 4, 'hold': 10, 'layers': [
    L(['..##....' * 4, '##..##..' * 4], x=0, y=0, move=[1, 0], wrap=True), L(['.#.', '#.#', '.#.', '#..', '.#.', '..#'], x=4, y=8),
    L(['#.#.#.#.#.#.#.#.#.#.#.#.#.#.#.#.', '#' * 32], x=0, y=14), dict(frames=[fish, fish[::-1]], x=10, y=6, move=[3, 0], wrap=True)]}
p = json.load(open(os.path.join(REPO, 'projects/games_pack/P1J_jump_dice_quick_stop.json')))
p['modules'] = [m for m in p['modules'] if m['use'] not in ('minigame', 'game_menu')]
p['modules'] += [{'use': 'game_menu', 'params': {'games': ['MG_ocean', 'MG_jump'], 'names': ['OCEAN', 'JUMP']}},
                 {'use': 'minigame', 'params': {'program': '../../games/pack/jump.json'}}]
q = json.loads(json.dumps(p)); q['modules'].append({'use': 'scenes', 'params': {'scenes': [ocean], 'budget': {'small': 1}}})
try: Compiler(q, ROMS, os.path.join(REPO, 'projects/games_pack')).build(); check('over the tile budget: refused', False)
except BuildError as e: check('over the tile budget: refused in words', 'tile budget' in str(e) and '2 small (budget 1)' in str(e), str(e)[:150])
p['modules'].append({'use': 'scenes', 'params': {'scenes': [ocean], 'budget': {'small': 8, 'medium': 4, 'large': 4}}})
c = Compiler(p, ROMS, os.path.join(REPO, 'projects/games_pack')).build(); fn = os.path.join(OUT, 'scene_ocean.bin'); open(fn, 'wb').write(c.rom_bytes())
from tamakit import validate, checks
e = [x['message'][:100] for x in validate.static(c) + checks.run_all(c, fn) if x['severity'] == 'error']
check('the ocean scene with JUMP on P1J builds and passes the validator and play checks', not e, e)
want = [''.join(x) for x in SC.frames(ocean)]
pick = ['350:L', '351:L', '352:L', '353:M', '357.5:M']
F = emu.run(fn, 380, pick, frames=True, shotstep=8192)['ram']
seen = {want.index(x[:512]) for x in F[4 * 360:4 * 378] if x[:512] in want}
check('from the game menu: all 4 frames on the emulator screen exactly as merged', seen == {0, 1, 2, 3}, sorted(seen))
F2 = emu.run(fn, 395, pick + ['385:M'], frames=True, shotstep=8192)['ram']
check('B leaves the scene', all(x[:512] not in want for x in F2[4 * 390:4 * 394]))
note = next((n for n in c.report()['notes'] if 'scene ocean' in n), '')
check('the build notes the scene\'s cost (engine count)', 'distinct pieces' in note and 'words' in note, note)
# a whole screen of repeated tiles (like the stock night shading), with a fish that swims across it: cheap, and right
tiled = {'name': 'tiled', 'frames': 4, 'hold': 8, 'layers': [dict(rows=['#.#.#.#.' * 4 if y % 2 == 0 else '.#.#.#.#' * 4 for y in range(8)] + ['.' * 32] * 8),
                                                         dict(rows=fish, x=0, y=10, move=[8, 0])]}
cst = SC.cost(tiled)
check(f'a dithered half screen plus a swimming fish costs little ({cst["words"]} words: {cst["pieces"]} pieces, {cst["drawing"]} words drawing)', cst['words'] < 200 and cst['pieces'] <= 12, cst)
q = json.loads(json.dumps(p)); q['modules'][-1] = {'use': 'scenes', 'params': {'scenes': [ocean, tiled]}}
gm = next(m for m in q['modules'] if m['use'] == 'game_menu'); gm['params']['games'] = ['MG_tiled', 'MG_ocean']; gm['params']['names'] = ['TILE', 'OCEAN']
c2 = Compiler(q, ROMS, os.path.join(REPO, 'projects/games_pack')).build(); fn2 = os.path.join(OUT, 'scene_tiled.bin'); open(fn2, 'wb').write(c2.rom_bytes())
want2 = [''.join(x) for x in SC.frames(tiled)]
F = emu.run(fn2, 380, pick, frames=True, shotstep=8192)['ram']
seen2 = {want2.index(x[:512]) for x in F[4 * 360:4 * 378] if x[:512] in want2}
check('the tiled scene from the game menu: all 4 frames on the emulator screen exactly as merged', seen2 == {0, 1, 2, 3}, sorted(seen2))
for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} scene checks pass'); sys.exit(0 if k == len(res) else 1)
