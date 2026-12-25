#!/usr/bin/env python3
# Copyright (C) 2026 Skrunkly. Part of TamaKit, licensed under the GNU GPL version 3 or later (see LICENSE).
"""Menu engine: refuses bad menus; the stock food (MEAL / SNACK) and lights (ON / OFF) menus rebuilt as data behave
like the stock ones key by key (idle time-out, C, meal, snack, lights, remembered choice), draw the same screens and
give the same results in every baseline scenario (including the LCD test mode); the custom demo's lists, games and
actions work in the emulator. Both projects pass the validator and the play checks."""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, REPO)
from tamakit import emu, menus as M
from tamakit.emu import menu, nib
from tamakit.compiler import _scan_roms
res = []
B = os.path.join(REPO, 'build', 'projects')
W = _scan_roms(os.path.join(REPO, 'roms'))['P1J'][0]

# 1. refusals
for what, spec, lists in (('an unknown list', {'entries': [{'text': 'A', 'do': 'list:nope'}]}, {}),
                          ('an unknown stock icon', {'entries': [{'text': 'A', 'do': 'stock:bath'}]}, {}),
                          ('16 lines', {'entries': [{'text': 'A', 'do': 'back'}] * 16}, {}),
                          ('a 6-letter name', {'entries': [{'text': 'TOOLONG', 'do': 'back'}]}, {}),
                          ('a letter the font lacks', {'entries': [{'text': 'A#', 'do': 'back'}]}, {})):
    try: M.list_program('t', spec, W, lists); r = False
    except M.MenuError: r = True
    res.append((f'refuses {what}', r))
res.append(('reads the stock icon table (8 entries)', M.stock_table(W)['food'] == 0x0710 and M.stock_table(W)['discipline'] == 0x0ADA))

# 2. build + validator + play checks
for proj in ('P1J_reference', 'P1J_stock_menus_as_data', 'P1_custom_menus_demo'):
    r = subprocess.run([sys.executable, '-m', 'tamakit', 'check', f'projects/menus/{proj}.json'], cwd=REPO, capture_output=True, text=True)
    res.append((f'{proj}: builds, validator and play checks pass', r.returncode == 0, (r.stdout.strip().splitlines() or [''])[-2:][0]))

# 3. stock menus as data vs stock, key by key
ref, dat = (os.path.join(B, f + '.bin') for f in ('P1J_reference', 'P1J_stock_menus_as_data'))
cases = {'food, C': menu(345, 1, ('R', 1)), 'food, idle': menu(345, 1), 'food, A then idle': menu(345, 1, ('L', 3)),
         'meal': menu(345, 1, ('M', 2)), 'snack': menu(345, 1, ('L', 2), ('M', 1)), 'meal after snack (remembered)': menu(345, 1, ('L', 2), ('M', 1)) + menu(362, 1, ('M', 2)),
         'lights, C': menu(345, 2, ('R', 1)), 'lights, idle': menu(345, 2), 'lights off': menu(345, 2, ('L', 2), ('M', 1)),
         'lights off then on': menu(345, 2, ('L', 2), ('M', 1)) + menu(362, 2, ('L', 2), ('M', 1))}
def trace(job):
    rom, pr = job; R = emu.run(rom, 380, pr)['ram']
    return [(nib(R[t], 0xA0), nib(R[t], 0x57), nib(R[t], 0x40), nib(R[t], 0x41), nib(R[t], 0x4B), nib(R[t], 0x73), nib(R[t], 0x46)) for t in range(344, 380)]
with ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
    out = list(ex.map(trace, [(rom, pr) for pr in cases.values() for rom in (ref, dat)]))
for i, name in enumerate(cases):
    a, b = out[2 * i], out[2 * i + 1]
    diff = next((344 + t for t in range(len(a)) if a[t] != b[t]), None)
    res.append((f'{name}: icon, idle timer, hunger, happy, lights, last food, weight the same every second', diff is None, f'first difference at {diff} s'))
for name, pr, ts in (('food', menu(345, 1, ('L', 1.5)), (347, 348, 349)), ('lights', menu(345, 2, ('L', 1.5)), (348, 350))):
    F = [emu.run(r, 351, pr, frames=True)['ram'] for r in (ref, dat)]
    res.append((f'{name} menu: the same screens ({", ".join(map(str, ts))} s)', all(F[0][t] == F[1][t] for t in ts)))
r = subprocess.run([sys.executable, 'tests/scenarios.py', ref, dat], cwd=REPO, capture_output=True, text=True)
blocks = [{l.split()[1]: (l.split()[0], ' '.join(l.split()[2:])) for l in b.splitlines()[1:] if l.strip().startswith(('PASS', 'FAIL'))} for b in r.stdout.split('== ')[1:]]
same = len(blocks) == 2 and blocks[0] and all(blocks[0][k] == blocks[1].get(k) and blocks[0][k][0] == 'PASS' for k in blocks[0])
res.append((f'baseline: all {len(blocks[0]) if blocks else 0} scenarios pass with the same observations as the stock menus (LCD test mode included)', same,
            '; '.join(k for k in (blocks[0] if blocks else {}) if len(blocks) < 2 or blocks[0][k] != blocks[1].get(k))))

# 4. custom demo
demo = os.path.join(B, 'P1_custom_menus_demo.bin'); S = json.load(open(os.path.join(B, 'P1_custom_menus_demo.report.json')))['symbols']
P = lambda lab: int(S[lab], 16)
def hits(pr, a, secs):
    return [float(l.split()[1][2:]) for l in emu.run(demo, secs, pr, pclog=a)['pclog'] if float(l.split()[1][2:]) > 346]
hl = menu(345, 3, ('L', 1.5), ('M', 1.5)) + [f'{352 + 2 * i:.1f}:M' for i in range(14)]
h = hits(hl, P('MG_hilo'), 400); back = hits(hl, P('MG_menu_play'), 400)
res.append(('demo: game icon opens the PLAY list; its 2nd line starts HI-LO; after the game, back to the list', bool(h) and len(back) >= 2 and back[1] > h[0], f'hilo {h[:1]}, list {back[:3]}'))
g = hits(menu(345, 3, ('M', 1.5)), 0x0624, 352)
res.append(('demo: PLAY line 1 starts the stock GUESS', bool(g)))
rc = hits(menu(345, 3, ('L', 1), ('L', 1), ('M', 1)), P('MG_react'), 356)
res.append(('demo: PLAY line 3 (second page) starts REACT', bool(rc)))
R = emu.run(demo, 362, menu(345, 3, ('L', 1), ('L', 1), ('L', 1), ('M', 1)))['ram']
res.append(('demo: PLAY BACK returns to the icons, game icon kept', nib(R[352], 0xA0) == 3 and nib(R[353], 0x57) > 0))
R = emu.run(demo, 365, menu(345, 6, ('L', 1.5), ('M', 1.5), ('L', 1.5), ('M', 1.5)))['ram']
res.append(('demo: status icon > INFO > LIGHT > OFF (a list opening a list) turns the lights off', nib(R[344], 0x4B) == 0xF and nib(R[-1], 0x4B) == 0))
R = emu.run(demo, 380, menu(345, 2, ('L', 1.5), ('M', 1.5)) + menu(366, 2, ('L', 1.5), ('M', 1.5)))['ram']
res.append(('demo: lights icon > typed OFF, then later ON (the cursor starts on the current state)', nib(R[352], 0x4B) == 0 and nib(R[-1], 0x4B) == 0xF, ''.join(f'{nib(R[t], 0x4B):X}' for t in range(345, 380))))
F = emu.run(demo, 356, menu(345, 6, ('M', 1.5)), frames=True)['ram']
res.append(('demo: INFO > STATS shows the stock status page', F[355].count('#') > 40 and F[355] != F[348]))

for r in res: print(('PASS' if r[1] else 'FAIL'), r[0], ('' if r[1] or len(r) < 3 else '- ' + str(r[2])))
n = sum(1 for r in res if r[1]); print(f'{n}/{len(res)} menu checks pass')
sys.exit(0 if n == len(res) else 1)
