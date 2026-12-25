#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Screens of each game, hand-written (P1 all-in-one) above its minigame-language port, at the same moments of the
same button script. usage: python3 tools/compare_screens.py out.png"""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO); sys.path.insert(0, os.path.join(REPO, 'tools'))
from tamakit import emu
from tamakit.checks import menu
from PIL import Image, ImageDraw
import compare_games as C
B = os.path.join(REPO, 'build', 'projects')
T = (353, 356, 359, 361, 364, 368)
rows = []
for g in ('guess', 'hilo', 'cards', 'slots'):
    for port in (False, True):
        rom = os.path.join(B, (C.PORT[g] if port else 'TamagotchiP1_AllInOne') + '.bin')
        presses = menu(345, 3, *([('L', 1)] * C.IDX[g]), ('M', 1)) + ['354.5:A', '357.2:M', '360.6:M', '362.3:M', '365.1:M']
        F = emu.run(rom, max(T) + 1, presses, frames=True)['ram']
        rows.append((g, port, [F[t] for t in T]))
sc, pad, lab = 4, 6, 80; W, H = 32 * sc, 16 * sc
img = Image.new('RGB', (lab + len(T) * (W + pad), len(rows) * (H + pad) + 20), 'white'); d = ImageDraw.Draw(img)
for c, t in enumerate(T): d.text((lab + c * (W + pad), 4), f'{t - 352} s', fill='black')
for i, (g, port, fr) in enumerate(rows):
    y = 20 + i * (H + pad); d.text((4, y + H // 2 - 6), f'{g.upper()} {"port" if port else "hand"}', fill='black')
    for c, f in enumerate(fr):
        x0 = lab + c * (W + pad); d.rectangle([x0, y, x0 + W - 1, y + H - 1], fill=(200, 210, 190))
        for k, ch in enumerate(f[:512]):
            if ch == '#':
                yy, xx = divmod(k, 32); d.rectangle([x0 + xx * sc, y + yy * sc, x0 + xx * sc + sc - 1, y + yy * sc + sc - 1], fill=(20, 20, 20))
img.save(sys.argv[1] if len(sys.argv) > 1 else os.path.join(B, 'compare_screens.png'))
