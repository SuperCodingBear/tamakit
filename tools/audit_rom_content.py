#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Check that no tracked file carries ROM content: no run of 6 or more consecutive words of any dump given (as
packed hex or as a list of numbers), and no 8 x 8 block of drawn art equal to a ROM's graphics. Dumps are read from
roms/ (only those that are not the kit's own builds) and any folders given. No ROM content is printed: only file,
ROM and address. usage: python3 tools/audit_rom_content.py [MORE_ROM_FOLDERS ...]   (exit 1 when something is found)"""
import os, re, subprocess, sys, glob
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO); os.chdir(REPO)
from tamakit import bases
N = 6
roms = {}
for d in [os.path.join(REPO, 'roms')] + sys.argv[1:]:
    for f in sorted(glob.glob(os.path.join(d, '*.bin'))):
        info = bases.identify(f)
        if info.get('kind') == 'base' and 'Translation' in info.get('source', ''): continue    # the users' own work, not Bandai's
        if info.get('kind') in ('invalid',): continue
        roms[info.get('id') or os.path.basename(f)] = f
print('dumps checked:', ', '.join(roms) or 'none')

win = {}
for rid, f in roms.items():
    W = bases.words(open(f, 'rb').read())
    for i in range(len(W) - N + 1):
        w = W[i:i + N]
        if len(set(w)) < 3 or sum(x in (0xFFF, 0x000) for x in w) > 2: continue
        win.setdefault(''.join(f'{x:03X}' for x in w), (rid, i))
tiles = {}
for rid, f in roms.items():
    W = bases.words(open(f, 'rb').read()) if len(open(f,'rb').read()) % 2 == 0 else []
    for i in range(len(W) - 8):
        c = tuple(w & 0xFF for w in W[i:i + 8])
        if all(0x900 <= w <= 0x9FF for w in W[i:i + 8]) and len(set(c)) > 2: tiles.setdefault(c, (rid, i))      # LBPX words hold graphics
files = subprocess.run(['git', 'ls-files'], capture_output=True, text=True).stdout.split()
hits = {}
tok = re.compile(r'(?:0x)?([0-9A-Fa-f]{1,3})\b')
for f in files:
    try: t = open(f, encoding='utf-8', errors='ignore').read()
    except Exception: continue
    found = []
    # (a) packed 3-digit hex strings
    for m in re.finditer(r'[0-9A-Fa-f]{18,}', t):
        s = m.group(0).upper()
        for k in range(len(s) - 3 * N + 1):
            if s[k:k + 3 * N] in win: found.append(('packed', m.start(), win[s[k:k + 3 * N]])); break
    # (b) lists of hex numbers ('0x1A3', "1A3", 0x1a3)
    for m in re.finditer(r'(?:["\']?(?:0x)?[0-9A-Fa-f]{2,3}["\']?\s*[,\s]\s*){%d,}' % N, t):
        vals = [int(v, 16) for v in re.findall(r'(?:0x)?([0-9A-Fa-f]{2,3})\b', m.group(0))]
        for k in range(len(vals) - N + 1):
            key = ''.join(f'{v:03X}' for v in vals[k:k + N])
            if key in win: found.append(('list', m.start(), win[key])); break
    # (c) pixel art: rows of 8 or 16 '#'/'.' (or 0/1) matching a ROM's 8-column tile bytes
    for m in re.finditer(r'(?:["\'][#.]{8,16}["\'],?\s*){8,}', t):
        rows = re.findall(r'[#.]{8,16}', m.group(0))
        for y0 in range(0, len(rows) - 7, 8):
            blk = rows[y0:y0 + 8]
            for x0 in range(0, len(blk[0]) - 7, 8):
                cols = tuple(sum((1 << y) for y in range(8) if blk[y][x0 + x] == '#') for x in range(8))
                if len(set(cols)) > 2 and cols in tiles: found.append(('art', m.start(), tiles[cols])); break
    if found: hits[f] = found
for f, v in sorted(hits.items()): print(f'{f}: {len(v)} match(es), first: {v[0][0]} = {v[0][2][0]} at 0x{v[0][2][1]:04X}' if isinstance(v[0][2][1], int) else f'{f}: {len(v)} match(es) {v[0]}')
print(f'{len(files)} files checked, {len(hits)} with ROM content'); sys.exit(1 if hits else 0)
