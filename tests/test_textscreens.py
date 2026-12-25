#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Text screens (tamakit/textscreens.py, the Translate tab): the emulator tour finds each base's text screens and the
tiles their words are made of; a redrawn tile shows in the emulator on every screen that uses it; an unchanged glyph
table builds the ROM byte for byte."""
import json, os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
from tamakit import textscreens as TS, tables as T, emu, validate, checks
from tamakit.compiler import Compiler, _scan_roms
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
res = []; check = lambda n, ok, why='': res.append((n, bool(ok), why))
F = _scan_roms(ROMS)
SC = {}
for b in H.bases('P1J', 'P1-EN', 'P2J'):
    W = F[b][0]; s = TS.screens(W); SC[b] = s
    names = [x['name'] for x in s]; food = next((x for x in s if x['name'] == 'Food'), None)
    check(f'{b}: the tour finds Food, Lights, Game and four Status screens', {'Food', 'Lights', 'Game', 'Status', 'Status 2', 'Status 3', 'Status 4'} <= set(names), names)
    check(f'{b}: Food has its seven word tiles on the 8-dot grid (two rows of words)', food and len(food['cells']) == 7 and all(c['x'] % 8 == 0 and c['y'] in (0, 8) for c in food['cells']), food and food['cells'])
    G = T.CODECS['glyphs'].decode(W)['glyphs']
    check(f'{b}: every listed tile is drawn on its screen exactly as the ROM has it', all(all(x['rows'][c['y'] + k][c['x']:c['x'] + 8] == G[c['g']][k] for k in range(8)) for x in s for c in x['cells']))

def build(base, glyphs, tag):
    p = {'format': 'tamakit-project/1', 'name': tag, 'target': 'real12', 'inputs': {'base': base}, 'modules': [{'use': 'tables', 'params': {'glyphs': glyphs}}]}
    c = Compiler(p, ROMS, REPO).build(); f = os.path.join(OUT, f'tr_{tag}.bin'); open(f, 'wb').write(c.rom_bytes())
    return c, f, [x['message'][:90] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']

b = 'P1J'; W = F[b][0]; G = T.CODECS['glyphs'].decode(W)
c0, f0, e0 = build(b, G, 'same')
check('an unchanged glyph table builds the ROM byte for byte', bytes(c0.rom_bytes()) == open(F[b][1]['file'], 'rb').read() and not e0, e0)
food = next(x for x in SC[b] if x['name'] == 'Food'); lights = next(x for x in SC[b] if x['name'] == 'Lights')
shared = next(c['g'] for c in food['cells'] if any(d['g'] == c['g'] for d in lights['cells']))
NEW = ['########', '#......#', '#.####.#', '#.#..#.#', '#.#..#.#', '#.####.#', '#......#', '########']
G2 = json.loads(json.dumps(G)); G2['glyphs'][shared] = NEW
c1, f1, e1 = build(b, G2, 'tile')
check(f'tile {shared} redrawn: builds at 12 KB, validator and play checks pass', not e1 and c1.report()['size']['fits_real_hardware'], e1)
def shows(path, icon, x, y):
    R = emu.run(path, 349, emu.menu(345, icon), frames=True)['ram'][-1]
    return [R[(y + k) * 32 + x:(y + k) * 32 + x + 8] for k in range(8)] == NEW
for scr, icon in ((food, 1), (lights, 2)):
    cc = next(c for c in scr['cells'] if c['g'] == shared)
    check(f'the new tile shows on the {scr["name"]} screen in the emulator (it shares tile {shared})', shows(f1, icon, cc['x'], cc['y']) and not shows(f0, icon, cc['x'], cc['y']))
# cells that point at other tiles (the text strings): a fresh tile in a blank cell, the blank tile, another tile
free = TS.free_tiles(W)
check(f'free tiles: the blank tiles the game never draws (checked in the emulator): {free}', free and all(all(r == '.' * 8 for r in G['glyphs'][k]) for k in free) and not set(free) & set(T.reserved_glyphs(W)), free)
X = T.CODECS['texts'].decode(W); addr, sl = food['string'], food['slots']
check(f'Food is drawn from the text string at {addr}; both cells of the arrow\'s column are covered (checked in the emulator); the other six can point at any tile',
      addr and [x['i'] for x in sl if x['covered']] == [0, 4], sl)
lt = next(x for x in SC[b] if x['name'] == 'Lights'); ls_ = [x['i'] for x in lt['slots'] if x['g'] == 'FF' and not x['covered']]
check(f'Lights has blank cells a longer word can use (string {lt["string"]}, cells {ls_})', ls_, lt['slots'])
def build2(glyphs, texts, tag):
    p = {'format': 'tamakit-project/1', 'name': tag, 'target': 'real12', 'inputs': {'base': b}, 'modules': [{'use': 'tables', 'params': {'glyphs': glyphs, 'texts': texts}}]}
    c = Compiler(p, ROMS, REPO).build(); f = os.path.join(OUT, f'tr_{tag}.bin'); open(f, 'wb').write(c.rom_bytes())
    return c, f, [x['message'][:90] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
def cell(path, x, y, icon=1):
    R = emu.run(path, 349, emu.menu(345, icon), frames=True)['ram'][-1]
    return [R[(y + k) * 32 + x:(y + k) * 32 + x + 8] for k in range(8)]
G3 = json.loads(json.dumps(G)); X3 = json.loads(json.dumps(X)); G3['glyphs'][free[0]] = NEW
LA = lt['string']; cl = next(x for x in lt['slots'] if x['g'] == 'FF' and not x['covered'])
X3['strings'][LA][cl['i']] = free[0]; X3['strings'][addr][1] = 'FF'; X3['strings'][addr][2] = X['strings'][addr][5]
c3, f3, e3 = build2(G3, X3, 'slots')
check('builds at 12 KB with a fresh tile, a blanked cell and a swapped cell; validator and play checks pass', not e3 and c3.report()['size']['fits_real_hardware'], e3)
check(f'a blank cell of Lights now shows fresh tile {free[0]}: one more letter (in the emulator)', cell(f3, cl['x'], cl['y'], 2) == NEW and cell(f0, cl['x'], cl['y'], 2) == ['.' * 8] * 8)
check('a cell pointed at the blank tile shows nothing', cell(f3, 8, 0) == ['.' * 8] * 8 and cell(f0, 8, 0) != ['.' * 8] * 8)
check(f'a cell pointed at another tile ({X["strings"][addr][5]}) shows that tile', cell(f3, 16, 0) == G['glyphs'][X['strings'][addr][5]])
check('the rest of the Food screen is as before', cell(f3, 24, 0) == cell(f0, 24, 0) and cell(f3, 8, 8) == cell(f0, 8, 8))
for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} text screen checks pass'); sys.exit(0 if k == len(res) else 1)
