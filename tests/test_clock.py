#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""24-hour clock (modules/clock.py) on P1J, P1-EN, P2J and P2-EN in the emulator: for every hour 0-23 the clock face shows the
24-hour digits (the ones digit and the minutes drawn exactly as the stock 12-hour face draws the same digit; tens
blank / "1" / "2"), no AM / PM mark, nothing moved; builds on 12 KB and passes the play checks."""
import os, sys
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit.compiler import Compiler
from tamakit import emu, validate, checks
ROMS = os.path.join(REPO, 'roms'); OUT = os.path.join(REPO, 'build', 'tmp'); os.makedirs(OUT, exist_ok=True)
res = []
def check(n, ok, why=''): res.append((n, bool(ok), why))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import bases_here as H
FILES = H.files('P1J', 'P1-EN', 'P2J', 'P2-EN')
for base, fn in FILES.items():
    p = {'format': 'tamakit-project/1', 'name': 't', 'target': 'real12', 'inputs': {'base': base}, 'modules': [{'use': 'no_lcd_test'}, {'use': 'clock', 'params': {'hours': 24}}]}
    c = Compiler(p, ROMS, REPO).build(); f = os.path.join(OUT, f'clock24_{base}.bin'); open(f, 'wb').write(c.rom_bytes())
    e = [x['message'][:90] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
    check(f'{base}: 24-hour clock builds on 12 KB and passes the validator and play checks', not e and c.report()['size']['fits_real_hardware'], e)
    def face(rom, hh):
        F = emu.run(rom, 52, [], pokes=[f'40:015={hh >> 4:X}', f'40:014={hh & 15:X}', '40:013=3', '40:012=7'], frames=True, shotstep=32768)['ram']
        s = F[50][:512]; return [s[i * 32:(i + 1) * 32] for i in range(16)]
    stock = {h: face(os.path.join(ROMS, fn), h) for h in (5, 10) + tuple(range(1, 10))}
    bad = []
    for hh in range(24):
        got = face(f, hh); ones = hh % 10; ref = stock[ones if ones else 10]
        if [r[7:] for r in got[:7]] != [r[7:] for r in ref[:7]]: bad.append((hh, 'ones/minutes'))
        tens = [r[:7] for r in got[:7]]
        if hh < 10 and tens != [r[:7] for r in stock[5][:7]]: bad.append((hh, 'tens should be blank'))
        if 10 <= hh < 20 and tens != [r[:7] for r in stock[10][:7]]: bad.append((hh, 'tens should be 1'))
        if hh >= 20 and (not any('#' in r for r in tens) or tens == [r[:7] for r in stock[10][:7]]): bad.append((hh, 'tens should be 2'))
        if got[8:] != face(f, 5)[8:]: bad.append((hh, 'the bottom (AM / PM) changes'))
    check(f'{base}: every hour 0-23 shows its 24-hour digits, minutes unmoved, no AM / PM mark', not bad, bad[:5])
    check(f'{base}: the stock face does show an AM / PM mark (that the 24-hour face leaves out)', stock[5][8:] != face(os.path.join(ROMS, fn), 17)[8:])
# a scene behind the clock face (scenes "clock"): it shows where the face leaves the screen empty; the time is unchanged
import json
stars = [('#.......' * 4 if y % 4 == 0 else '.' * 32) for y in range(16)]
p = json.load(open(os.path.join(REPO, 'projects/games_pack/P1J_jump_dice_quick_stop.json')))
p['modules'] = [m for m in p['modules'] if m['use'] not in ('minigame', 'game_menu')]
p['modules'] += [{'use': 'game_menu', 'params': {'games': ['MG_jump'], 'names': ['JUMP']}}, {'use': 'minigame', 'params': {'program': '../../games/pack/jump.json'}},
                 {'use': 'scenes', 'params': {'scenes': [{'name': 'stars', 'frames': 1, 'layers': [{'rows': stars}]}], 'clock': 'stars'}}]
c = Compiler(p, ROMS, os.path.join(REPO, 'projects/games_pack')).build(); f = os.path.join(OUT, 'clock_scene.bin'); open(f, 'wb').write(c.rom_bytes())
e = [x['message'][:90] for x in validate.static(c) + checks.run_all(c, f) if x['severity'] == 'error']
check('a scene behind the clock face: builds and passes the validator and play checks', not e, e)
def screen(rom):
    s = emu.run(rom, 52, [], frames=True, shotstep=32768)['ram'][50][:512]; return [s[i * 32:(i + 1) * 32] for i in range(16)]
got, ref = screen(f), screen(os.path.join(ROMS, 'P1J.orig.bin'))
extra = [(y, x) for y in range(16) for x in range(32) if got[y][x] == '#' and ref[y][x] == '.']
lost = [(y, x) for y in range(16) for x in range(32) if got[y][x] == '.' and ref[y][x] == '#']
check(f'the clock face is drawn as before and the scene shows where it is empty ({len(extra)} scene dots, all on the scene\'s own dots)', not lost and extra and all(stars[y][x] == '#' for y, x in extra), (lost[:5], extra[:8]))
# moving the time: shift +2 columns (12-hour) -> the same face, 2 columns to the right
p2 = {'format': 'tamakit-project/1', 'name': 't', 'target': 'real12', 'inputs': {'base': 'P1J'}, 'modules': [{'use': 'clock', 'params': {'hours': 12, 'shift': 2}}]}
c2 = Compiler(p2, ROMS, REPO).build(); f2 = os.path.join(OUT, 'clock_shift.bin'); open(f2, 'wb').write(c2.rom_bytes())
g2, r2 = screen(f2), screen(os.path.join(ROMS, 'P1J.orig.bin'))
check('shift +2: the time and the AM / PM mark are drawn 2 columns to the right (12 KB, no other change)', all(g2[y][x + 2] == r2[y][x] for y in range(7) for x in range(3, 22)) and c2.report()['size']['fits_real_hardware'], [g2[0], r2[0]])
# P1-EN too (its first position site is 0x0298, not 0x02A1)
def build(base, prm, tag):
    q = {'format': 'tamakit-project/1', 'name': 't', 'target': 'real12', 'inputs': {'base': base}, 'modules': [{'use': 'clock', 'params': prm}]}
    cc = Compiler(q, ROMS, REPO).build(); ff = os.path.join(OUT, f'clock_{tag}.bin'); open(ff, 'wb').write(cc.rom_bytes())
    return ff, [x['message'][:90] for x in validate.static(cc) + checks.run_all(cc, ff) if x['severity'] == 'error'], cc
ALL = FILES; EN = H.b('P1-EN')
f3, e3, _ = build(EN, {'hours': 12, 'shift': 2}, 'shift_en'); g3, r3 = screen(f3), screen(os.path.join(ROMS, ALL[EN]))
check(f'{EN} shift +2: the time 2 columns to the right (the three position sites are found by pattern)', not e3 and all(g3[y][x + 2] == r3[y][x] for y in range(7) for x in range(3, 22)), [g3[0], r3[0]])
# the time in the bottom half: rows 8-14 = the stock rows 0-6; AM / PM above it; the seconds bar in the top half
for base in FILES:
    fb, eb, cb = build(base, {'row': 'bottom'}, 'bottom_' + base); g, r = screen(fb), screen(os.path.join(ROMS, ALL[base]))
    ok = (not eb and cb.report()['size']['fits_real_hardware'] and [x[:24] for x in g[8:15]] == [x[:24] for x in r[0:7]]
          and [x[:16] for x in g[0:8]] == [x[:16] for x in r[8:16]] and [x[16:] for x in g[1:7]] == [x[16:] for x in r[9:15]])
    check(f'{base} "row": "bottom": the time drawn in the lower half exactly as above it before, AM / PM in the upper half, the seconds bar beside it (12 KB, checks pass)', ok, (eb, g[8], r[0], g[2], r[10]))
# the seconds bar hidden, or drawn with pictures of one's own
fh, eh, _ = build('P2J', {'bar': 'hidden'}, 'nobar'); g, r = screen(fh), screen(os.path.join(ROMS, ALL['P2J']))
check('P2J "bar": "hidden": no seconds marks; the rest of the clock screen as before', not eh and all(x[16:] == '.' * 16 for x in g[8:]) and g[:8] == r[:8] and any('#' in x[16:] for x in r[8:]), g[10])
empty = ['...', '...', '#.#', '...', '...', '...', '#.#', '...']; full = ['...', '...', '###', '###', '###', '###', '###', '...']
fc, ec, _ = build('P1J', {'bar': [empty, full]}, 'ownbar')
F = emu.run(fc, 60, [], frames=True, shotstep=32768)['ram']
marks = set()
for t in range(40, 60):
    rows = [F[t][y * 32:(y + 1) * 32] for y in range(8, 16)]
    for k in range(5): marks.add(tuple(rows[y][17 + 3 * k:20 + 3 * k] for y in range(8)))
check('P1J own seconds marks: every one of the five places shows the empty or the filled picture, and both appear', not ec and marks == {tuple(empty), tuple(full)}, sorted(marks)[:3])
for n, ok, why in res: print(('PASS ' if ok else 'FAIL ') + n + ('' if ok else f'  - {why}'))
k = sum(ok for _, ok, _ in res); print(f'{k}/{len(res)} clock checks pass'); sys.exit(0 if k == len(res) else 1)
