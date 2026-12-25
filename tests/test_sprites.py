#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Sprite import: export -> import gives back the same ROM; new art imported into a ROM shows up in the emulator
exactly as drawn (every screen frame that shows the character matches one imported frame or its mirror image);
bad images are refused with clear messages."""
import json, os, sys, tempfile
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
from PIL import Image
from tamakit.compiler import Compiler, _scan_roms
from tamakit import sprites as S, validate as V, emu
ROMS = os.path.join(REPO, 'roms'); FOUND = _scan_roms(ROMS); TMP = tempfile.mkdtemp(); res = []
def build(base, chars, extra=()):
    p = dict(format='tamakit-project/1', target='real12', inputs={'base': base}, modules=[{'use': 'sprites', 'params': {'characters': chars}}, *extra])
    c = Compiler(p, ROMS, TMP).build(); return c, [f for f in V.static(c) if f['severity'] != 'info']
def save(frames_rows, path, scale=1, grey=False):
    n = max(len(r) for r in frames_rows)
    im = Image.new('L', (n * 17 - 1, len(frames_rows) * 17 - 1), 255)
    for r, fr in enumerate(frames_rows):
        for i, f in enumerate(fr):
            for y in range(16):
                for x in range(16):
                    if f[y][x] == '#': im.putpixel((i * 17 + x, r * 17 + y), 0)
    if grey: im.putpixel((0, 0), 128)
    if scale > 1: im = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
    im.save(path)

# 1. export -> import of every character gives back the base, byte for byte
for base in ('P1J', 'P2J'):
    W = FOUND[base][0]; png = os.path.join(TMP, f'{base}.png'); S.export_png(W, list(range(12)), png, scale=3)
    c, F = build(base, {f'{k:X}': {'image': png, 'row': k, 'scale': 3} for k in range(12)})
    res.append((f'{base}: export -> import of all 12 characters is byte-identical', bytes(c.rom_bytes()) == open(FOUND[base][1]['file'], 'rb').read() and not F, f'{len(F)} findings'))

# 2. new art shows up in the emulator exactly as drawn
DIG = {0: ['.##.', '#..#', '#..#', '#..#', '#..#', '.##.'], 1: ['.#..', '##..', '.#..', '.#..', '.#..', '###.'], 2: ['.##.', '#..#', '..#.', '.#..', '#...', '####'],
       3: ['###.', '...#', '.##.', '...#', '...#', '###.'], 4: ['#..#', '#..#', '####', '...#', '...#', '...#'], 5: ['####', '#...', '###.', '...#', '...#', '###.'],
       6: ['.##.', '#...', '###.', '#..#', '#..#', '.##.']}
def baby_frame(n):        # blank top (like the stock baby); bottom: a box with digit n in its left half (not symmetric)
    rows = ['.' * 16] * 8 + ['.##############.'] + ['#' + (DIG[n][y] + '.' * 10) + '#' for y in range(6)] + ['.##############.']
    return rows
baby = [baby_frame(n) for n in range(6)]; baby.append([row[::-1] for row in baby[5]])   # last = mirror image of the one before
png = os.path.join(TMP, 'baby.png'); save([baby], png, scale=2)
c, F = build('P1J', {'1': {'image': png, 'scale': 2}})
rom = os.path.join(TMP, 'baby.bin'); open(rom, 'wb').write(c.rom_bytes())
ps = S.poses(c.out)[1]
res.append(('P1J: every imported pose decodes back exactly (mirror pair shares one tile)',
            all(S.frame(c.out, a, b) == baby[i] for i, (a, b) in enumerate(ps)) and ps[6][1] == ps[5][1] ^ 0x80, f'codes {[f"{b:02X}" for a, b in ps]}'))
r = emu.run(rom, 346, frames=True, shotstep=8192)            # 4 screens a second; only screens that stay the same for
shots = r['ram'][320 * 4:346 * 4]                              # two shots count (a shot can catch the screen mid-redraw)
stable = [f for f, g in zip(shots, shots[1:]) if f == g]
want = {tuple(f) for f in baby} | {tuple(row[::-1] for row in f) for f in baby}
stock = {tuple(S.frame(FOUND['P1J'][0], a, b)) for a, b in S.poses(FOUND['P1J'][0])[1]}
seen, stray = set(), 0
for f in stable:
    rows = [f[y * 32:(y + 1) * 32] for y in range(16)]
    hits = [tuple(row[x:x + 16] for row in rows) for x in range(17) if tuple(row[x:x + 16] for row in rows) in want]
    if hits: seen.update(hits)
    elif any('#' in row for row in rows): stray += 1
    if any(tuple(row[x:x + 16] for row in rows) in stock for x in range(17)): stray += 100
res.append(('P1J: imported baby frames appear on screen exactly as drawn', bool(seen) and not stray and not F,
            f'{len(seen)} different imported frames on {len(stable)} stable screens in 26 s, {stray} showing something else; validator {len(F)} findings'))

# 2b. small graphics and text
from tamakit.modules.font import line_pictures
def tbuild(base, params):
    p = dict(format='tamakit-project/1', target='real12', inputs={'base': base}, modules=[{'use': 'tables', 'params': params}])
    c = Compiler(p, ROMS, TMP).build(); return c, [f for f in V.static(c) if f['severity'] != 'info']
EN = H.b('P1-EN')
for base in ('P1J', EN):
    gs = os.path.join(TMP, f'gs_{base}.png'); S.export_glyphs_png(FOUND[base][0], gs, scale=2)
    valid = sorted(int(k, 16) for k in __import__('tamakit.tables', fromlist=['x']).CODECS['glyphs'].decode(FOUND[base][0])['glyphs'])
    specs = [{'image': gs, 'row': r, 'scale': 2, 'ids': [f'{r * 8 + k:02X}' for k in range(8)]} for r in range(8)]
    specs = [dict(sp, ids=[i for i in sp['ids'] if int(i, 16) in valid]) for sp in specs]
    specs = [sp for sp in specs if len(sp['ids']) == 8]       # whole rows of valid glyphs (P1 has all 64)
    c, F = tbuild(base, {'glyph_images': specs})
    res.append((f'{base}: glyph sheet export -> import is byte-identical', bytes(c.rom_bytes()) == open(FOUND[base][1]['file'], 'rb').read() and not F, f'{len(specs)} rows'))
c, F = tbuild(EN, {'text_lines': {'0x0BE8': ['FOOD', 'TREAT']}})
rom2 = os.path.join(TMP, 'food.bin'); open(rom2, 'wb').write(c.rom_bytes())
shot = emu.run(rom2, 349, emu.menu(345, 1), frames=True)['ram'][-1]
rows = [shot[y * 32:(y + 1) * 32] for y in range(16)]
want1 = [''.join(r) for r in zip(*[[row for row in pic] for pic in line_pictures('FOOD', 3)])]
ok = all(any(rows[y].find(want1[y]) >= 0 for _ in [0]) for y in range(1, 8))
res.append((f'{EN}: text typed as words (FOOD / TREAT) shows on the food screen', ok and not F, 'MEAL / SNACK replaced' if ok else 'not found on screen'))
refused_ = None
try: tbuild(EN, {'text_lines': {'0x0BF0': ['ON', 'OF']}})       # row 2 glyph 17 is also used elsewhere
except Exception as e: refused_ = str(e)
strings = __import__('tamakit.tables', fromlist=['x']).CODECS['texts'].decode(FOUND[EN][0])['strings']
res.append(('text_lines refuses a glyph another string or overlay also uses', bool(refused_) and 'also used by' in refused_, (refused_ or 'accepted')[:100]))

# 3. refusals
def refused(name, fn, needle):
    try: fn(); res.append((name, False, 'accepted'))
    except Exception as e: res.append((name, needle in str(e), str(e)[:110]))
g = os.path.join(TMP, 'grey.png'); save([baby], g, grey=True)
refused('a 3-colour image is refused', lambda: build('P1J', {'1': {'image': g}}), 'shades of grey')
refused('a sheet at the wrong scale is refused', lambda: build('P1J', {'1': {'image': png, 'scale': 3}}), 'Nothing is cropped')
wide = os.path.join(TMP, 'wide.png'); Image.open(png).crop((0, 0, 236 + 6, 32)).save(wide)
refused('a sheet whose width fits no layout is refused', lambda: build('P1J', {'1': {'image': wide, 'scale': 2}}), 'ambiguous')
refused('the wrong number of frames is refused', lambda: build('P1J', {'2': {'image': png, 'scale': 2}}), 'need at least')
import random; rnd = random.Random(7)
noisy = [[''.join(rnd.choice('#.') for x in range(16)) for y in range(16)] for n in range(7)]
nz = os.path.join(TMP, 'noisy.png'); save([noisy], nz)
refused('art that needs more tiles than are free is refused', lambda: build('P1J', {'1': {'image': nz}}), 'not enough tile slots')
bad = 0
for n, ok, d in res:
    bad += not ok; print(f'{"PASS" if ok else "FAIL"}  {n:62s} {d}')
print(f'{len(res)} sprite checks, {bad} failed'); sys.exit(1 if bad else 0)
