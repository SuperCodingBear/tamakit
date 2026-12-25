#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Bank-0 room: overlays_bank1 on every base (builds, play checks; the feeding and toilet overlays still show), the
bank-0 message names what frees room, and P1J with every game + the perfect-baby path + STAR fits once the three
room modules are added (no_lcd_test, overlays_bank1, sounds in bank 1), the path still working. Also: sounds in bank 1
and the P1 game menu share page 18 without a clash (found while measuring)."""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
from tamakit.compiler import Compiler
from tamakit import emu, validate, checks
from tamakit.emu import menu

ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
res = []
def rec(name, ok, detail=''): res.append((name, bool(ok), detail)); print('PASS' if ok else 'FAIL', name, '' if ok else f'- {detail}', flush=True)
def build(p, name, d=REPO):
    c = Compiler(p, ROMS, d).build(); f = os.path.join(OUT, name + '.bin'); open(f, 'wb').write(c.rom_bytes()); return c, f
def errors(c, f): return [x['message'][:120] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']

FEED = menu(345, 1, ('M', 2)) + menu(360, 1, ('L', 1), ('M', 2)) + menu(380, 5, ('M', 2))
def overlay_glyph_seen(f):
    """the small graphics drawn beside the pet while eating and after cleaning (pixels right of column 24)"""
    F = emu.run(f, 400, FEED, frames=True, shotstep=4096)['ram']
    return sum(1 for fr in F[8 * 345:] if any('#' in fr[y * 32 + 24: y * 32 + 32] for y in range(16)))
def one_base(base):
    p = {'format': 'tamakit-project/1', 'name': 'ovl', 'target': 'emulator16', 'inputs': {'base': base},
         'modules': [{'use': 'overlay_repack'}, {'use': 'bank1_tables'}, {'use': 'overlays_bank1'}]}
    c, f = build(p, f'ovl_{base}'); e = errors(c, f); n = overlay_glyph_seen(f)
    p['modules'] = p['modules'][:2]; c0, f0 = build(p, f'ovl0_{base}'); n0 = overlay_glyph_seen(f0)
    freed = sum(1 for a in range(0x1000) if c.ledger.state[a] == 'free') - sum(1 for a in range(0x1000) if c0.ledger.state[a] == 'free')
    return (f'overlays_bank1 on {base}: builds, play checks pass, {freed} more bank-0 words, overlays beside the pet in {n} frames ({n0} without the move)',
            not e and freed >= 70 and n > 0 and abs(n - n0) <= max(4, n0 // 5), f'{e} freed {freed} overlays {n} vs {n0}')
with ProcessPoolExecutor(2) as ex:
    for r in ex.map(one_base, H.bases('P1J', 'P1-EN', 'P1-JPtoEN', 'P2J', 'P2-EN', 'P2-A-JPtoEN', 'P2-B-JPtoEN')): rec(*r)

g = json.load(open(os.path.join(REPO, 'projects', 'P1J_games.json')))
pb = json.load(open(os.path.join(REPO, 'projects', 'roster', 'P1J_perfect_baby_STAR.json')))
full = json.loads(json.dumps(g)); full['modules'] += [m for m in pb['modules'] if m['use'] in ('secret_path', 'rules', 'roster')]
try: Compiler(full, ROMS, os.path.join(REPO, 'projects', 'roster')).build(); rec('P1J all games + path + STAR without help is refused', False, 'built')
except Exception as ex: rec('P1J all games + path + STAR without help: refused, naming what frees bank-0 room', all(w in str(ex) for w in ('no_lcd_test', 'overlays_bank1', 'sounds')), str(ex)[:200])
roomy = json.loads(json.dumps(full)); mods = [m['use'] for m in roomy['modules']]
roomy['modules'].insert(0, {'use': 'no_lcd_test'}); i = [m['use'] for m in roomy['modules']].index('bank1_tables') + 1
roomy['modules'][i:i] = [{'use': 'overlays_bank1'}, {'use': 'sounds', 'params': {'page': 'bank1'}}]
c, f = build(roomy, 'room_all', os.path.join(REPO, 'projects', 'roster')); e = errors(c, f)
R = emu.run(f, 500, [], pokes=['345:05C=5', '380:05C=5', '420:05C=5', '460:05C=5'])['ram']; line = [emu.nib(R[t], 0x5D) for t in (344, 370, 410, 450, 495)]
free0 = sum(1 for a in range(0x1000) if c.ledger.state[a] == 'free')
rec(f'with the three room modules: every game + the path + STAR build and pass ({free0} bank-0 words left), the path still reaches STAR',
    not e and line == [1, 2, 3, 7, 12], f'{e} {line}')
k = sum(1 for r in res if r[1]); print(f'{k}/{len(res)} room checks pass')
sys.exit(0 if k == len(res) else 1)
